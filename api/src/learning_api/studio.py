"""Where editors write courses, review them and publish them.

A draft can be unfinished. Sending it for review makes a numbered version that never changes, and
approving that version copies it to the tables that learners read. Nothing in a course is ever run.
"""

import re
import unicodedata
from collections.abc import Iterator
from datetime import UTC, datetime
from difflib import SequenceMatcher
from secrets import token_hex
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Path, status
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)
from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session

from .accounts import Editor
from .db import Db
from .models import Course, Draft, Space, Suggestion, User, Version
from .sync import CourseFile, check_ids_are_free, replace_courses

LONGEST = 500_000  # bytes for a whole course; the web app accepts forms up to 1 MB
# How alike two texts must be to ask the same thing, from 0 to 1. Answers are stricter, because in a
# short one every character counts.
SAME_PROMPT = 0.6
SAME_ANSWER = 0.8

# For each guest, and for each of a guest's courses.
MOST_COURSES = 5
MOST_VERSIONS = 20

Number = Annotated[int, Path(ge=1, le=2**31 - 1)]  # what the column can hold

router = APIRouter(prefix="/studio", tags=["studio"])


def storable(text: str) -> str:
    if "\x00" in text:  # Postgres can't store it.
        raise ValueError("The text has a character that can't be saved")
    return text


Line = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=300), AfterValidator(storable)
]
Paragraph = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=1_000), AfterValidator(storable)
]
Body = Annotated[str, StringConstraints(max_length=20_000), AfterValidator(storable)]


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Choice(Part):
    text: Paragraph
    why: Paragraph
    correct: bool


class Question(Part):
    id: str = ""  # Empty for a new one. The API makes the ids.
    prompt: Paragraph
    choices: list[Choice] = Field(max_length=6)


class LessonDraft(Part):
    id: str = ""
    title: Line
    summary: Line
    body: Body
    exercises: list[Question] = Field(max_length=20)


class Content(Part):
    """The same shape as a CourseFile, but parts of it may still be missing."""

    title: Line
    summary: Line
    lessons: list[LessonDraft] = Field(max_length=30)


State = Literal["waiting", "approved", "returned", "replaced"]


class VersionLink(BaseModel):
    number: int
    state: State
    sent_at: datetime
    note: str


class SuggestionLink(BaseModel):
    """A lesson that AI is drafting, or that waits for the editor. See suggestions.py."""

    id: UUID
    title: str  # Empty until it is written.
    state: Literal["waiting", "working", "ready", "failed"]


class DraftOut(BaseModel):
    id: str
    revision: int
    content: Content
    problems: list[str]  # what to fix before it can be reviewed
    versions: list[VersionLink]  # newest first
    suggestions: list[SuggestionLink]  # oldest first
    published: bool
    unsent: bool  # whether it differs from the version that waits, or else from what learners see


class DraftLink(BaseModel):
    id: str
    title: str
    lessons: int
    updated_at: datetime
    waiting: int | None  # the version that waits for a review
    published: bool


class Difference(BaseModel):
    kind: Literal["same", "added", "removed"]
    text: str


class LessonChange(BaseModel):
    title: str
    kind: Literal["new", "changed", "same", "removed"]
    lines: list[Difference]  # only for a changed lesson


class VersionOut(VersionLink):
    course_id: str
    content: Content
    sent_by: str | None  # None if the account is gone
    decided_by: str | None
    decided_at: datetime | None
    compared_with: int | None  # the approved version before this one
    changes: list[LessonChange]
    restarts: list[str]  # ids of published questions that learners will have to answer again
    workflow_id: str  # in Temporal


class NewCourse(BaseModel):
    title: Annotated[Line, Field(min_length=1)]


class Save(BaseModel):
    revision: int  # the one that the editor started from
    content: Content


class Send(BaseModel):
    revision: int


class Decision(BaseModel):
    approve: bool
    note: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=2_000), AfterValidator(storable)
    ] = ""


def new_id(name: str) -> str:
    """Such as "write-an-email-3f9c21ab04de". The random part keeps it unique in every course."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    words = re.sub(r"[^a-z0-9]+", "-", plain)[:40].strip("-")
    return f"{words}-{token_hex(6)}".lstrip("-")


def set_ids(content: Content, saved: Content) -> None:
    """Keeps the ids that this draft already has, and makes the others. An id from another course
    would let this one take over its lessons, so whatever the browser sent is not trusted."""
    lessons = {lesson.id for lesson in saved.lessons}
    questions = {question.id for lesson in saved.lessons for question in lesson.exercises}
    for lesson in content.lessons:
        if lesson.id in lessons:
            lessons.remove(lesson.id)  # Each can be used once.
        else:
            lesson.id = new_id(lesson.title or "lesson")
        for question in lesson.exercises:
            if question.id in questions:
                questions.remove(question.id)
            else:
                question.id = new_id("question")


def check_size(content: Content) -> None:
    # Only when saving, after the ids are made, so that a saved draft can always be opened again.
    if len(content.model_dump_json().encode()) > LONGEST:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The course is too long.")


def right_answer(question: Question) -> str:
    return next((choice.text for choice in question.choices if choice.correct), "")


def is_same_question(old: Question, new: Question) -> bool:
    """Whether learners' earlier answers still say something about this question."""

    def alike(before: str, after: str) -> float:
        return SequenceMatcher(None, before, after, autojunk=False).ratio()

    if right_answer(old) in [choice.text for choice in new.choices if not choice.correct]:
        return False
    return (
        alike(old.prompt, new.prompt) >= SAME_PROMPT
        and alike(right_answer(old), right_answer(new)) >= SAME_ANSWER
    )


# A question keeps its id for as long as it is in the draft. When it comes to ask something else, it
# gets a new edition, and learners answer it as a new exercise. The edition belongs to the version,
# so a change that is sent back or undone costs nobody their progress.


def questions_of(content: Content) -> dict[str, Question]:
    return {question.id: question for lesson in content.lessons for question in lesson.exercises}


def exercise_id(question: str, edition: int) -> str:
    return question if edition == 1 else f"{question}-{edition}"


def choose_editions(db: Session, course_id: str, content: Content) -> dict[str, int]:
    published = last_approved(db, course_id)
    before = questions_of(Content.model_validate(published.content)) if published else {}
    used: dict[str, int] = {}
    for editions in db.scalars(select(Version.editions).where(Version.course_id == course_id)):
        for id, edition in editions.items():
            used[id] = max(edition, used.get(id, 0))
    return {
        id: published.editions[id]
        if published and id in before and is_same_question(before[id], question)
        else used.get(id, 0) + 1
        for id, question in questions_of(content).items()
    }


def to_course(version: Version) -> CourseFile:
    """What learners get when this version is approved."""
    content = Content.model_validate(version.content)
    for id, question in questions_of(content).items():
        question.id = exercise_id(id, version.editions[id])
    return CourseFile(id=version.course_id, **content.model_dump())


def find_problems(content: Content) -> Iterator[str]:
    if not content.title:
        yield "The course needs a title."
    if not content.summary:
        yield "The course needs a summary."
    if not content.lessons:
        yield "The course needs a lesson."
    for place, lesson in enumerate(content.lessons, 1):
        name = f"Lesson {place}"
        for part, text in (
            ("a title", lesson.title),
            ("a summary", lesson.summary),
            ("text", lesson.body.strip()),
            ("a question", lesson.exercises),
        ):
            if not text:
                yield f"{name} needs {part}."
        for number, question in enumerate(lesson.exercises, 1):
            name = f"Lesson {place}, question {number}"
            texts = [choice.text for choice in question.choices]
            if not question.prompt:
                yield f"{name} is empty."
            if len(texts) < 2:
                yield f"{name} needs at least two choices."
            if not all(texts):
                yield f"{name} has an empty choice."
            elif len(set(texts)) != len(texts):
                yield f"{name} has the same choice twice."
            if sum(choice.correct for choice in question.choices) != 1:
                yield f"{name} needs one right answer."
            if not all(choice.why for choice in question.choices):
                yield f"{name} needs a reason for each choice."


def write_out(lesson: LessonDraft) -> list[str]:
    """A lesson as lines, to compare two versions of it."""
    lines = [lesson.title, lesson.summary, *lesson.body.splitlines()]
    for question in lesson.exercises:
        lines.append(f"Question: {question.prompt}")
        for choice in question.choices:
            lines.append(f"{'Right' if choice.correct else 'Wrong'}: {choice.text} ({choice.why})")
    return lines  # With the empty ones, because they separate paragraphs.


def compare_lines(old: list[str], new: list[str]) -> Iterator[Difference]:
    for _, start, end, new_start, new_end in SequenceMatcher(
        None, old, new, autojunk=False
    ).get_opcodes():
        if old[start:end] == new[new_start:new_end]:
            yield from (Difference(kind="same", text=line) for line in old[start:end])
            continue
        yield from (Difference(kind="removed", text=line) for line in old[start:end])
        yield from (Difference(kind="added", text=line) for line in new[new_start:new_end])


def compare(old: Content, new: Content) -> Iterator[LessonChange]:
    details = [[f"Title: {course.title}", f"Summary: {course.summary}"] for course in (old, new)]
    ids = [[lesson.id for lesson in course.lessons] for course in (old, new)]
    if [id for id in ids[0] if id in ids[1]] != [id for id in ids[1] if id in ids[0]]:
        for lines, course in zip(details, (old, new), strict=True):
            lines.append(f"Order: {' / '.join(lesson.title for lesson in course.lessons)}")
    if details[0] != details[1]:
        lines = list(compare_lines(*details))
        yield LessonChange(title="The course itself", kind="changed", lines=lines)

    before = {lesson.id: lesson for lesson in old.lessons}
    for lesson in new.lessons:
        earlier = before.pop(lesson.id, None)
        if earlier is None:
            yield LessonChange(title=lesson.title, kind="new", lines=[])
        elif write_out(earlier) == write_out(lesson):
            yield LessonChange(title=lesson.title, kind="same", lines=[])
        else:
            lines = list(compare_lines(write_out(earlier), write_out(lesson)))
            yield LessonChange(title=lesson.title, kind="changed", lines=lines)
    for lesson in before.values():
        yield LessonChange(title=lesson.title, kind="removed", lines=[])


def is_published(db: Session, course_id: str) -> bool:
    return bool(db.scalar(select(Course.active).where(Course.id == course_id)))


def last_approved(db: Session, course_id: str, before: int | None = None) -> Version | None:
    approved = select(Version).where(Version.course_id == course_id, Version.state == "approved")
    if before is not None:
        approved = approved.where(Version.number < before)
    return db.scalar(approved.order_by(Version.number.desc()).limit(1))


def find_draft(db: Session, course_id: str, editor: User, lock: bool = False) -> Draft:
    """Every route that names a course comes through here. A guest has only the courses of their own
    space, and nobody else has those."""
    draft = db.get(Draft, course_id, with_for_update=lock)
    if draft is None or draft.space_id != editor.space_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such course.")
    return draft


def lock_draft(db: Session, course_id: str, editor: User) -> Draft:
    """Everything that changes a course takes this lock, so that two editors can't do it at once."""
    return find_draft(db, course_id, editor, lock=True)


def lock_space(db: Session, editor: User) -> None:
    """Counting comes after this, so that two requests at once can't pass a guest's limit."""
    if editor.space_id:
        db.get(Space, editor.space_id, with_for_update=True)


def check_room(db: Session, editor: User, things: Select[Any], most: int) -> None:
    """A guest came without an account, so they can't fill the database."""
    lock_space(db, editor)
    if (
        editor.space_id
        and (db.scalar(select(func.count()).select_from(things.subquery())) or 0) >= most
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "That is as much as a guest can make.")


def check_revision(draft: Draft, revision: int) -> None:
    if draft.revision != revision:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Someone else has changed this course since you opened it."
        )


def show_draft(db: Session, draft: Draft) -> DraftOut:
    content = Content.model_validate(draft.content)
    versions = db.scalars(
        select(Version).where(Version.course_id == draft.course_id).order_by(Version.number.desc())
    ).all()
    published = is_published(db, draft.course_id)
    sent = next((version for version in versions if version.state == "waiting"), None)
    if sent is None and published:
        sent = next((version for version in versions if version.state == "approved"), None)
    suggestions = db.scalars(
        select(Suggestion)
        .where(
            Suggestion.course_id == draft.course_id,
            Suggestion.state.not_in(["added", "discarded"]),
        )
        .order_by(Suggestion.created_at)
    )
    return DraftOut(
        id=draft.course_id,
        revision=draft.revision,
        content=content,
        problems=list(find_problems(content)),
        versions=[
            VersionLink(
                number=version.number,
                state=version.state,
                sent_at=version.sent_at,
                note=version.note,
            )
            for version in versions
        ],
        suggestions=[
            SuggestionLink(id=one.id, title=(one.lesson or {}).get("title", ""), state=one.state)
            for one in suggestions
        ],
        published=published,
        unsent=sent is None or Content.model_validate(sent.content) != content,
    )


@router.get("/courses")
def list_drafts(db: Db, editor: Editor) -> list[DraftLink]:
    """The ones that wait for a review first, then the latest changes."""
    found = db.execute(
        select(Draft, Version.number, Course.active)
        .outerjoin(Version, (Version.course_id == Draft.course_id) & (Version.state == "waiting"))
        .outerjoin(Course, Course.id == Draft.course_id)
        .where(Draft.space_id.is_not_distinct_from(editor.space_id))
        .order_by(Version.number.is_(None), Draft.updated_at.desc())
    )
    return [
        DraftLink(
            id=draft.course_id,
            title=draft.content["title"],
            lessons=len(draft.content["lessons"]),
            updated_at=draft.updated_at,
            waiting=waiting,
            published=bool(active),
        )
        for draft, waiting, active in found
    ]


@router.post("/courses", status_code=status.HTTP_201_CREATED)
def create_course(course: NewCourse, db: Db, editor: Editor) -> DraftOut:
    check_room(db, editor, select(Draft).where(Draft.space_id == editor.space_id), MOST_COURSES)
    content = Content(title=course.title, summary="", lessons=[])
    draft = Draft(
        course_id=new_id(course.title), content=content.model_dump(), space_id=editor.space_id
    )
    db.add(draft)
    db.commit()
    return show_draft(db, draft)


@router.get("/courses/{course_id}")
def read_draft(course_id: str, db: Db, editor: Editor) -> DraftOut:
    return show_draft(db, find_draft(db, course_id, editor))


@router.post("/courses/{course_id}")
def save_draft(course_id: str, save: Save, db: Db, editor: Editor) -> DraftOut:
    draft = lock_draft(db, course_id, editor)
    check_revision(draft, save.revision)
    set_ids(save.content, Content.model_validate(draft.content))
    check_size(save.content)
    draft.content = save.content.model_dump()
    draft.revision += 1
    draft.updated_at = datetime.now(UTC)
    db.commit()
    return show_draft(db, draft)


@router.post("/courses/{course_id}/versions", status_code=status.HTTP_201_CREATED)
def send_for_review(course_id: str, send: Send, db: Db, editor: Editor) -> VersionLink:
    draft = lock_draft(db, course_id, editor)
    check_revision(draft, send.revision)
    content = Content.model_validate(draft.content)
    if any(find_problems(content)):
        raise HTTPException(status.HTTP_409_CONFLICT, "The course isn't finished yet.")
    check_room(db, editor, select(Version).where(Version.course_id == course_id), MOST_VERSIONS)

    db.execute(
        update(Version)
        .where(Version.course_id == course_id, Version.state == "waiting")
        .values(state="replaced")
    )
    latest = db.scalar(select(func.max(Version.number)).where(Version.course_id == course_id))
    version = Version(
        course_id=course_id,
        number=(latest or 0) + 1,
        content=content.model_dump(),
        editions=choose_editions(db, course_id, content),
        state="waiting",
        sent_by=editor.id,
    )
    db.add(version)
    db.commit()
    return VersionLink(
        number=version.number, state="waiting", sent_at=version.sent_at, note=version.note
    )


def email_of(db: Session, id: UUID | None) -> str | None:
    return id and db.scalar(select(User.email).where(User.id == id))


@router.get("/courses/{course_id}/versions/{number}")
def read_version(course_id: str, number: Number, db: Db, editor: Editor) -> VersionOut:
    find_draft(db, course_id, editor)
    version = db.get(Version, (course_id, number))
    if version is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such version.")
    content = Content.model_validate(version.content)
    earlier = last_approved(db, course_id, before=number)
    return VersionOut(
        course_id=course_id,
        number=number,
        state=version.state,
        content=content,
        sent_by=email_of(db, version.sent_by),
        sent_at=version.sent_at,
        decided_by=email_of(db, version.decided_by),
        decided_at=version.decided_at,
        note=version.note,
        compared_with=earlier and earlier.number,
        changes=list(compare(Content.model_validate(earlier.content), content)) if earlier else [],
        restarts=[
            id
            for id, edition in version.editions.items()
            if earlier and earlier.editions.get(id, edition) != edition
        ],
        workflow_id=version.workflow_id,
    )


def count_changes(db: Session, version: Version) -> dict[str, int]:
    """How many lessons are new, changed and removed. The course's title and summary count as one
    more change."""
    content = Content.model_validate(version.content)
    earlier = last_approved(db, version.course_id, before=version.number)
    if earlier is None:
        return {"new": len(content.lessons), "changed": 0, "removed": 0}
    kinds = [change.kind for change in compare(Content.model_validate(earlier.content), content)]
    return {kind: kinds.count(kind) for kind in ("new", "changed", "removed")}


@router.post("/courses/{course_id}/versions/{number}/decision")
def decide(
    course_id: str, number: Number, decision: Decision, db: Db, editor: Editor
) -> VersionOut:
    """Approving publishes exactly this version. Returning it tells the author what to change."""
    lock_draft(db, course_id, editor)
    version = db.get(Version, (course_id, number))
    if version is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such version.")
    if version.state != "waiting":
        raise HTTPException(status.HTTP_409_CONFLICT, "This version isn't waiting for a review.")
    if not decision.approve and not decision.note:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Say what should change.")

    version.state = "approved" if decision.approve else "returned"
    version.note = decision.note
    version.decided_by = editor.id
    version.decided_at = datetime.now(UTC)
    if decision.approve:
        course = to_course(version)
        check_ids_are_free(db, [course], others=select(Course.id).where(Course.id != course_id))
        old = select(Course.id).where(Course.id == course_id)
        replace_courses(db, old, [course], from_files=False)
        db.execute(
            update(Course).where(Course.id == course_id).values(space_id=editor.space_id)
        )  # In the same step, so that nobody else ever sees a guest's course.
    db.commit()
    return read_version(course_id, number, db, editor)


@router.post("/courses/{course_id}/take-down")
def take_down(course_id: str, db: Db, editor: Editor) -> DraftOut:
    """Hides a course from learners at once. Approving another version shows it again."""
    draft = lock_draft(db, course_id, editor)
    replace_courses(db, select(Course.id).where(Course.id == course_id), [], from_files=False)
    db.commit()
    return show_draft(db, draft)
