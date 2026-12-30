"""Courses, lessons and answers. Guests can read; answering needs an account."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectinload

from .accounts import Learner, Visitor
from .db import Db
from .mastery import Memory, mastery, remember
from .models import Attempt, Course, Exercise, Lesson, Outbox, User

router = APIRouter(tags=["courses"])


class LessonSummary(BaseModel):
    id: str
    title: str
    summary: str
    exercises: int
    solved: int
    mastery: float


class LessonLink(BaseModel):
    id: str
    title: str


class NextReview(BaseModel):
    kind: Literal["review"]
    exercises: int


class NextLesson(BaseModel):
    kind: Literal["lesson"]
    lesson: LessonLink


class NextRest(BaseModel):
    """Everything is solved, and nothing is due yet."""

    kind: Literal["rest"]
    review_at: datetime


class NextFinished(BaseModel):
    """Everything is solved, and a demo ends there."""

    kind: Literal["finished"]


class CourseOut(BaseModel):
    id: str
    title: str
    summary: str
    lessons: list[LessonSummary]
    # None for a visitor without an account
    next: NextReview | NextLesson | NextRest | NextFinished | None


class CourseLink(BaseModel):
    id: str
    title: str
    summary: str
    lessons: int


class ExerciseOut(BaseModel):
    """Never says which choice is right. The learner finds out by answering."""

    id: str
    prompt: str
    choices: list[str]
    solved: bool


class ReviewExercise(ExerciseOut):
    lesson: LessonLink


class ReviewOut(BaseModel):
    course: LessonLink
    exercises: list[ReviewExercise]
    next_at: datetime | None  # when the next one is due; None if nothing was answered yet


class LessonOut(BaseModel):
    id: str
    title: str
    body: str
    course: LessonLink
    exercises: list[ExerciseOut]
    next: LessonLink | None


class Answer(BaseModel):
    # Made by the browser for each choice, so that sending the same answer again counts once.
    id: UUID
    # The text and not its position, because the choices may have changed since the page was opened.
    choice: str
    # The email that the page was opened for. Another tab may have signed in as someone else since.
    learner: str


class Result(BaseModel):
    correct: bool
    why: str


def memories_of(db: Db, user: User | None, lessons: list[Lesson]) -> dict[str, Memory]:
    """By exercise. Answers to removed exercises don't count."""
    if user is None:
        return {}
    exercises = [exercise.id for lesson in lessons for exercise in lesson.exercises]
    answers = db.execute(
        select(Attempt.exercise_id, Attempt.score == 1, Attempt.created_at)
        .where(Attempt.user_id == user.id, Attempt.exercise_id.in_(exercises))
        .order_by(Attempt.created_at)
    )
    return remember((exercise, right, at) for exercise, right, at in answers)


def is_solved(memory: Memory | None) -> bool:
    return memory is not None and memory.solved


def choose_next(
    lessons: list[Lesson], memories: dict[str, Memory], now: datetime, visitor: User
) -> NextReview | NextLesson | NextRest | NextFinished | None:
    """Reviews first, because what is due is being forgotten. Then the first unfinished lesson.

    A guest of a demo solves each question once, and gets no reviews."""
    is_guest = visitor.space_id is not None
    due = sum(memory.due <= now for memory in memories.values())
    if due and not is_guest:
        return NextReview(kind="review", exercises=due)
    for lesson in lessons:
        if not all(is_solved(memories.get(exercise.id)) for exercise in lesson.exercises):
            return NextLesson(kind="lesson", lesson=LessonLink(id=lesson.id, title=lesson.title))
    if not memories:  # A course without exercises.
        return None
    if is_guest:
        return NextFinished(kind="finished")
    return NextRest(kind="rest", review_at=min(memory.due for memory in memories.values()))


def show(exercise: Exercise, memories: dict[str, Memory]) -> ExerciseOut:
    return ExerciseOut(
        id=exercise.id,
        prompt=exercise.prompt,
        choices=[choice["text"] for choice in exercise.spec["choices"]],
        solved=is_solved(memories.get(exercise.id)),
    )


def can_see(course: Course, visitor: User | None) -> bool:
    """A guest's own courses are for that guest alone."""
    if course.space_id and (visitor is None or visitor.space_id != course.space_id):
        return False
    return course.active


def lessons_of(db: Db, course_id: str, visitor: User | None) -> tuple[Course, list[Lesson]]:
    course = db.get(Course, course_id)
    if course is None or not can_see(course, visitor):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such course.")
    lessons = db.scalars(
        select(Lesson)
        .where(Lesson.course_id == course_id, Lesson.active)
        .order_by(Lesson.position)
        .options(selectinload(Lesson.exercises))
    )
    return course, list(lessons)


@router.get("/courses")
def list_courses(db: Db, visitor: Visitor) -> list[CourseLink]:
    """The courses from files first, then the ones written in the app."""
    found = db.execute(
        select(Course.id, Course.title, Course.summary, func.count(Lesson.id))
        .join(Lesson, and_(Lesson.course_id == Course.id, Lesson.active))
        .where(
            Course.active,
            or_(Course.space_id.is_(None), Course.space_id == (visitor and visitor.space_id)),
        )
        .group_by(Course.id)
        .order_by(Course.from_files.desc(), Course.title, Course.id)
    )
    return [
        CourseLink(id=id, title=title, summary=summary, lessons=lessons)
        for id, title, summary, lessons in found
    ]


@router.get("/courses/{course_id}")
def read_course(course_id: str, db: Db, visitor: Visitor) -> CourseOut:
    course, lessons = lessons_of(db, course_id, visitor)
    memories = memories_of(db, visitor, lessons)
    return CourseOut(
        id=course.id,
        title=course.title,
        summary=course.summary,
        lessons=[
            LessonSummary(
                id=lesson.id,
                title=lesson.title,
                summary=lesson.summary,
                exercises=len(lesson.exercises),
                solved=sum(is_solved(memories.get(exercise.id)) for exercise in lesson.exercises),
                mastery=mastery([memories.get(exercise.id) for exercise in lesson.exercises]),
            )
            for lesson in lessons
        ],
        next=choose_next(lessons, memories, datetime.now(UTC), visitor) if visitor else None,
    )


@router.get("/courses/{course_id}/review")
def read_review(course_id: str, db: Db, learner: Learner) -> ReviewOut:
    """The exercises that are due, starting with the one that has waited longest."""
    course, lessons = lessons_of(db, course_id, learner)
    memories = memories_of(db, learner, lessons)
    now = datetime.now(UTC)
    due = [
        (lesson, exercise)
        for lesson in lessons
        for exercise in lesson.exercises
        if exercise.id in memories and memories[exercise.id].due <= now
    ]
    due.sort(key=lambda pair: memories[pair[1].id].due)
    return ReviewOut(
        course=LessonLink(id=course.id, title=course.title),
        exercises=[
            ReviewExercise(
                **show(exercise, memories).model_dump(),
                lesson=LessonLink(id=lesson.id, title=lesson.title),
            )
            for lesson, exercise in due
        ],
        next_at=min((memory.due for memory in memories.values() if memory.due > now), default=None),
    )


@router.get("/courses/{course_id}/lessons/{lesson_id}")
def read_lesson(course_id: str, lesson_id: str, db: Db, visitor: Visitor) -> LessonOut:
    course, lessons = lessons_of(db, course_id, visitor)
    index = next((i for i, lesson in enumerate(lessons) if lesson.id == lesson_id), None)
    if index is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such lesson.")
    lesson = lessons[index]
    following = lessons[index + 1] if index + 1 < len(lessons) else None
    memories = memories_of(db, visitor, [lesson])
    return LessonOut(
        id=lesson.id,
        title=lesson.title,
        body=lesson.body,
        course=LessonLink(id=course.id, title=course.title),
        exercises=[show(exercise, memories) for exercise in lesson.exercises],
        next=following and LessonLink(id=following.id, title=following.title),
    )


@router.post("/exercises/{exercise_id}/attempts", status_code=status.HTTP_201_CREATED)
def answer_exercise(exercise_id: str, answer: Answer, db: Db, learner: Learner) -> Result:
    if answer.learner != learner.email:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else is signed in now.")
    exercise = db.get(Exercise, exercise_id)
    course = db.scalar(select(Course).join(Lesson).join(Exercise).where(Exercise.id == exercise_id))
    if exercise is None or not exercise.active or course is None or not can_see(course, learner):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such exercise.")
    chosen = next((c for c in exercise.spec["choices"] if c["text"] == answer.choice), None)
    if chosen is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This exercise has changed.")
    added = db.scalar(
        insert(Attempt)
        .values(
            id=answer.id,
            user_id=learner.id,
            exercise_id=exercise.id,
            answer={"text": chosen["text"]},
            score=1 if chosen["correct"] else 0,
        )
        .on_conflict_do_nothing(index_elements=[Attempt.id])
        .returning(Attempt.id)
    )
    if added and not learner.space_id:  # A guest is gone before a reminder would help.
        # Saved together, so that no answer is ever lost on its way to the workflow.
        db.add(Outbox(attempt_id=added))
    db.commit()
    saved = db.get_one(Attempt, answer.id)
    if (saved.user_id, saved.exercise_id, saved.answer["text"]) != (
        learner.id,
        exercise.id,
        chosen["text"],
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "This id belongs to another answer.")
    return Result(correct=chosen["correct"], why=chosen["why"])
