"""Lessons that AI drafts from an editor's source. The editor decides what goes into the course.

The AI's work takes a while, so a request is only saved here. forward.py tells the workflow, and
draft_worker.py fills in the lesson.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import AfterValidator, BaseModel, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .accounts import Editor
from .ai import is_live
from .db import Db
from .drafting import Flag, Written, WrittenChoice, plain, to_lesson
from .models import Draft, Suggestion, User
from .samples import find_sample, read_samples
from .studio import (
    Content,
    check_room,
    check_size,
    find_draft,
    lock_draft,
    lock_space,
    set_ids,
    storable,
)

MOST_ROUNDS = 5  # Each costs money. After that, editing by hand is quicker.
GUEST_ROUNDS = 3  # for each guest, with a real AI service
GUEST_SUGGESTIONS = 10
MOST_LESSONS = 30  # as in studio.Content

# What to tell the editor when a round fails. The keys are ai.Stopped's reasons and the workflow's.
WHY = {
    "off": "This copy of the app isn't connected to an AI service anymore.",
    "budget": "This month's money for AI is used up. It starts again next month.",
    "key": "The AI service refused this app's key. The person who runs the app can fix it.",
    "refused": "The AI service won't work with this text.",
    "bad_answer": "The AI's answers couldn't be used. A shorter source may help.",
    "example": "This example isn't in the app anymore. Discard this lesson, and draft a new one.",
    "unavailable": "The AI service couldn't be reached for a while.",
}

router = APIRouter(prefix="/studio", tags=["studio"])


class SampleOut(BaseModel):
    name: str
    audience: str
    source: str


class AiInfo(BaseModel):
    live: bool  # Whether sources go to an AI service. If not, only the samples work.
    samples: list[SampleOut]


class NewSuggestion(BaseModel):
    # Made by the browser for each form, so that sending the same form again asks only once.
    id: UUID
    source: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=200, max_length=20_000),
        AfterValidator(storable),
    ]
    audience: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=300),
        AfterValidator(storable),
    ]


class Again(BaseModel):
    round: int  # the one that the editor saw
    note: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=1_000), AfterValidator(storable)
    ] = ""


class Discard(BaseModel):
    round: int


class Keep(BaseModel):
    round: int
    sentences: list[int]
    questions: list[int]


class Found(BaseModel):
    text: str  # the sentence or the question
    reason: str


class Step(BaseModel):
    text: str
    at: datetime
    found: list[Found]  # what a check flagged


class SentenceOut(BaseModel):
    number: int | None  # None in a heading
    text: str
    quote: str  # the source's words behind it, or empty
    flag: str | None  # why the editor should look at it


class BlockOut(BaseModel):
    kind: Literal["heading", "paragraph", "list"]
    sentences: list[SentenceOut]


class SuggestedQuestion(BaseModel):
    number: int
    prompt: str
    quote: str
    choices: list[WrittenChoice]
    flag: str | None


class SuggestedLesson(BaseModel):
    title: str
    summary: str
    blocks: list[BlockOut]
    questions: list[SuggestedQuestion]


class SuggestionOut(BaseModel):
    id: UUID
    course_id: str
    course_title: str
    audience: str
    source: str
    prepared: bool  # The AI's answers were written in advance.
    state: Literal["waiting", "working", "ready", "failed", "added", "discarded"]
    round: int
    note: str
    problem: str  # what to tell the editor about a round that failed
    steps: list[Step]
    lesson: SuggestedLesson | None  # once the round is over
    can_ask: bool  # whether there can be another round
    notes: list[str]  # with prepared answers, the only changes that can be asked for


def show_lesson(suggestion: Suggestion) -> SuggestedLesson:
    written = Written.model_validate(suggestion.lesson)
    flags = {
        (flag.kind, flag.number): flag.reason
        for flag in map(Flag.model_validate, suggestion.flags or [])
    }
    numbers = iter(range(len(written.sentences())))

    def number_of(kind: str) -> int | None:
        return None if kind == "heading" else next(numbers)

    return SuggestedLesson(
        title=written.title,
        summary=written.summary,
        blocks=[
            BlockOut(
                kind=block.kind,
                sentences=[
                    SentenceOut(
                        number=(number := number_of(block.kind)),
                        text=sentence.text,
                        quote=sentence.quote,
                        flag=None if number is None else flags.get(("sentence", number)),
                    )
                    for sentence in block.sentences
                ],
            )
            for block in written.blocks
        ],
        questions=[
            SuggestedQuestion(
                number=number, flag=flags.get(("question", number)), **question.model_dump()
            )
            for number, question in enumerate(written.questions)
        ],
    )


def next_notes(suggestion: Suggestion) -> list[str]:
    if suggestion.sample is None:
        return []
    sample = find_sample(suggestion.sample)
    return sample.notes[suggestion.round - 1 : suggestion.round] if sample else []


def can_use_ai(db: Session, editor: User) -> bool:
    """Whether another round may go to an AI service. Guests share the owner's money."""
    if not is_live() or editor.space_id is None:
        return is_live()
    used = (
        select(func.sum(Suggestion.round))
        .join(Draft)
        .where(Draft.space_id == editor.space_id, Suggestion.sample.is_(None))
    )
    return (db.scalar(used) or 0) < GUEST_ROUNDS


def can_ask(db: Session, suggestion: Suggestion, editor: User) -> bool:
    if suggestion.state not in ("ready", "failed") or suggestion.round >= MOST_ROUNDS:
        return False
    return bool(next_notes(suggestion)) if suggestion.sample else can_use_ai(db, editor)


def show(db: Session, suggestion: Suggestion, editor: User) -> SuggestionOut:
    draft = db.get_one(Draft, suggestion.course_id)
    is_over = suggestion.state in ("ready", "added")
    return SuggestionOut(
        id=suggestion.id,
        course_id=suggestion.course_id,
        course_title=draft.content["title"],
        audience=suggestion.audience,
        source=suggestion.source,
        prepared=suggestion.sample is not None,
        state=suggestion.state,
        round=suggestion.round,
        note=suggestion.note,
        problem=WHY.get(suggestion.problem, WHY["unavailable"]) if suggestion.problem else "",
        steps=[Step.model_validate(step) for step in suggestion.steps],
        lesson=show_lesson(suggestion) if is_over and suggestion.lesson else None,
        can_ask=can_ask(db, suggestion, editor),
        notes=next_notes(suggestion),
    )


def find(db: Session, course_id: str, id: UUID, editor: User, lock: bool = False) -> Suggestion:
    find_draft(db, course_id, editor)
    suggestion = db.get(Suggestion, id, with_for_update=lock)
    if suggestion is None or suggestion.course_id != course_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such lesson.")
    return suggestion


def check_round(suggestion: Suggestion, round: int) -> None:
    if suggestion.round != round or suggestion.state in ("added", "discarded"):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This has changed since you opened it. Reload the page."
        )


def end(suggestion: Suggestion, state: str) -> None:
    suggestion.state = state
    suggestion.changes += 1


@router.get("/ai")
def read_ai(editor: Editor) -> AiInfo:
    samples = [SampleOut(**sample.model_dump()) for sample in read_samples()]
    return AiInfo(live=is_live(), samples=samples)


@router.post("/courses/{course_id}/suggestions", status_code=status.HTTP_201_CREATED)
def suggest_lesson(course_id: str, new: NewSuggestion, db: Db, editor: Editor) -> SuggestionOut:
    lock_draft(db, course_id, editor)
    if db.get(Suggestion, new.id):
        return show(db, find(db, course_id, new.id, editor), editor)
    theirs = select(Suggestion).join(Draft).where(Draft.space_id == editor.space_id)
    check_room(db, editor, theirs, GUEST_SUGGESTIONS)
    sample = None
    if not is_live() or editor.space_id:  # The example costs a guest nothing.
        source = plain(new.source)
        sample = next((s.id for s in read_samples() if plain(s.source) == source), None)
    if sample is None and not can_use_ai(db, editor):
        why = "This copy of the app isn't connected to an AI service, so only the example works."
        if is_live():
            why = "You have used up the AI drafts that a guest gets. The example still works."
        raise HTTPException(status.HTTP_409_CONFLICT, why)
    suggestion = Suggestion(
        id=new.id,
        course_id=course_id,
        source=new.source,
        audience=new.audience,
        sample=sample,
        created_by=editor.id,
    )
    db.add(suggestion)
    db.commit()
    return show(db, suggestion, editor)


@router.get("/courses/{course_id}/suggestions/{id}")
def read_suggestion(course_id: str, id: UUID, db: Db, editor: Editor) -> SuggestionOut:
    return show(db, find(db, course_id, id, editor), editor)


@router.post("/courses/{course_id}/suggestions/{id}/again")
def ask_again(course_id: str, id: UUID, again: Again, db: Db, editor: Editor) -> SuggestionOut:
    """Another round, with the change that the editor asks for."""
    suggestion = find(db, course_id, id, editor, lock=True)
    check_round(suggestion, again.round)
    lock_space(db, editor)
    if not can_ask(db, suggestion, editor):
        raise HTTPException(status.HTTP_409_CONFLICT, "The AI can't write this one again.")
    if suggestion.state == "ready" and not again.note:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Say what should change.")
    if suggestion.sample and again.note not in next_notes(suggestion):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "The answers were prepared, so only the change that is offered works.",
        )
    if again.note or suggestion.state == "ready":  # After a failure, the last wish still stands.
        suggestion.note = again.note
    suggestion.round += 1
    suggestion.state = "waiting"
    suggestion.problem = ""
    suggestion.changes += 1
    db.commit()
    return show(db, suggestion, editor)


class Added(BaseModel):
    lesson_id: str


@router.post("/courses/{course_id}/suggestions/{id}/add")
def add_to_course(course_id: str, id: UUID, keep: Keep, db: Db, editor: Editor) -> Added:
    """Puts what the editor kept at the end of the draft, where it can be edited like any other."""
    draft = lock_draft(db, course_id, editor)
    suggestion = find(db, course_id, id, editor, lock=True)
    check_round(suggestion, keep.round)
    if suggestion.state != "ready":
        raise HTTPException(status.HTTP_409_CONFLICT, "The lesson isn't ready yet.")
    written = Written.model_validate(suggestion.lesson)
    lesson = to_lesson(written, set(keep.sentences), set(keep.questions))
    if not lesson.body:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Keep at least one sentence.")
    saved = Content.model_validate(draft.content)
    if len(saved.lessons) >= MOST_LESSONS:
        raise HTTPException(status.HTTP_409_CONFLICT, "The course has too many lessons already.")
    content = saved.model_copy(update={"lessons": [*saved.lessons, lesson]})
    set_ids(content, saved)
    check_size(content)
    draft.content = content.model_dump()
    draft.revision += 1
    draft.updated_at = datetime.now(UTC)
    end(suggestion, "added")
    db.commit()
    return Added(lesson_id=lesson.id)


@router.post("/courses/{course_id}/suggestions/{id}/discard")
def discard(course_id: str, id: UUID, seen: Discard, db: Db, editor: Editor) -> SuggestionOut:
    suggestion = find(db, course_id, id, editor, lock=True)
    if suggestion.state != "discarded":
        check_round(suggestion, seen.round)
        end(suggestion, "discarded")
        db.commit()
    return show(db, suggestion, editor)
