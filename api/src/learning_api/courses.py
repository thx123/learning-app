"""Courses, lessons and answers. Guests can read; answering needs an account."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectinload

from .accounts import Learner, Visitor
from .db import Db
from .models import Attempt, Course, Exercise, Lesson, User

router = APIRouter(tags=["courses"])


class LessonSummary(BaseModel):
    id: str
    title: str
    summary: str
    exercises: int
    solved: int


class CourseOut(BaseModel):
    id: str
    title: str
    summary: str
    lessons: list[LessonSummary]


class ExerciseOut(BaseModel):
    """Never says which choice is right. The learner finds out by answering."""

    id: str
    prompt: str
    choices: list[str]
    solved: bool


class LessonLink(BaseModel):
    id: str
    title: str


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


class Result(BaseModel):
    correct: bool
    why: str


def solved_exercises(db: Db, user: User | None) -> set[str]:
    if user is None:
        return set()
    solved = select(Attempt.exercise_id).where(Attempt.user_id == user.id, Attempt.score == 1)
    return set(db.scalars(solved.distinct()))


def lessons_of(db: Db, course_id: str) -> tuple[Course, list[Lesson]]:
    course = db.get(Course, course_id)
    if course is None or not course.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such course.")
    lessons = db.scalars(
        select(Lesson)
        .where(Lesson.course_id == course_id, Lesson.active)
        .order_by(Lesson.position)
        .options(selectinload(Lesson.exercises))
    )
    return course, list(lessons)


@router.get("/courses/{course_id}")
def read_course(course_id: str, db: Db, visitor: Visitor) -> CourseOut:
    course, lessons = lessons_of(db, course_id)
    solved = solved_exercises(db, visitor)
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
                solved=sum(exercise.id in solved for exercise in lesson.exercises),
            )
            for lesson in lessons
        ],
    )


@router.get("/courses/{course_id}/lessons/{lesson_id}")
def read_lesson(course_id: str, lesson_id: str, db: Db, visitor: Visitor) -> LessonOut:
    course, lessons = lessons_of(db, course_id)
    index = next((i for i, lesson in enumerate(lessons) if lesson.id == lesson_id), None)
    if index is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such lesson.")
    lesson = lessons[index]
    following = lessons[index + 1] if index + 1 < len(lessons) else None
    solved = solved_exercises(db, visitor)
    return LessonOut(
        id=lesson.id,
        title=lesson.title,
        body=lesson.body,
        course=LessonLink(id=course.id, title=course.title),
        exercises=[
            ExerciseOut(
                id=exercise.id,
                prompt=exercise.prompt,
                choices=[choice["text"] for choice in exercise.spec["choices"]],
                solved=exercise.id in solved,
            )
            for exercise in lesson.exercises
        ],
        next=following and LessonLink(id=following.id, title=following.title),
    )


@router.post("/exercises/{exercise_id}/attempts", status_code=status.HTTP_201_CREATED)
def answer_exercise(exercise_id: str, answer: Answer, db: Db, learner: Learner) -> Result:
    exercise = db.get(Exercise, exercise_id)
    if exercise is None or not exercise.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such exercise.")
    chosen = next((c for c in exercise.spec["choices"] if c["text"] == answer.choice), None)
    if chosen is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This exercise has changed.")
    db.execute(
        insert(Attempt)
        .values(
            id=answer.id,
            user_id=learner.id,
            exercise_id=exercise.id,
            answer={"text": chosen["text"]},
            score=1 if chosen["correct"] else 0,
        )
        .on_conflict_do_nothing(index_elements=[Attempt.id])
    )
    db.commit()
    saved = db.get_one(Attempt, answer.id)
    if (saved.user_id, saved.exercise_id, saved.answer["text"]) != (
        learner.id,
        exercise.id,
        chosen["text"],
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "This id belongs to another answer.")
    return Result(correct=chosen["correct"], why=chosen["why"])
