"""Lessons that AI drafts from an editor's source. The editor decides what goes into the course.

The AI's work takes a while, so a request is only saved here. forward.py tells the workflow, and
draft_worker.py fills in the lesson.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import AfterValidator, BaseModel, StringConstraints
from sqlalchemy.orm import Session

from .accounts import Editor
from .ai import is_live
from .db import Db
from .drafting import Flag, Written, WrittenChoice, plain, to_lesson
from .models import Draft, Suggestion
from .samples import find_sample, read_samples
from .studio import Content, check_size, lock_draft, set_ids, storable

MOST_ROUNDS = 5  # Each costs money. After that, editing by hand is quicker.
MOST_LESSONS = 30  # as in studio.Content

# What to tell the editor when a round fails. The keys are ai.Stopped's reasons and the workflow's.
WHY = {
    "off": "This copy of the app isn't connected to an AI service anymore.",
    "budget": "This month's money for AI is used up. It starts again next month.",
    "key": "The AI service refused this app's key. The person who runs the app can fix it.",
    "refused": "The AI service won't work with this text.",
    "bad_answer": "The AI's answers couldn't be used. A shorter source may help.",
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
    notes = find_sample(suggestion.sample).notes
    return notes[suggestion.round - 1 : suggestion.round]


def can_ask(suggestion: Suggestion) -> bool:
    if suggestion.state not in ("ready", "failed") or suggestion.round >= MOST_ROUNDS:
        return False
    return suggestion.sample is None or bool(next_notes(suggestion))


def show(db: Session, suggestion: Suggestion) -> SuggestionOut:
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
        can_ask=can_ask(suggestion),
        notes=next_notes(suggestion),
    )


def find(db: Session, course_id: str, id: UUID, lock: bool = False) -> Suggestion:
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
    lock_draft(db, course_id)
    if db.get(Suggestion, new.id):
        return show(db, find(db, course_id, new.id))
    sample = None
    if not is_live():
        source = plain(new.source)
        sample = next((s.id for s in read_samples() if plain(s.source) == source), None)
        if sample is None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "This copy of the app isn't connected to an AI service, so only the example works.",
            )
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
    return show(db, suggestion)


@router.get("/courses/{course_id}/suggestions/{id}")
def read_suggestion(course_id: str, id: UUID, db: Db, editor: Editor) -> SuggestionOut:
    return show(db, find(db, course_id, id))


@router.post("/courses/{course_id}/suggestions/{id}/again")
def ask_again(course_id: str, id: UUID, again: Again, db: Db, editor: Editor) -> SuggestionOut:
    """Another round, with the change that the editor asks for."""
    suggestion = find(db, course_id, id, lock=True)
    check_round(suggestion, again.round)
    if not can_ask(suggestion):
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
    return show(db, suggestion)


class Added(BaseModel):
    lesson_id: str


@router.post("/courses/{course_id}/suggestions/{id}/add")
def add_to_course(course_id: str, id: UUID, keep: Keep, db: Db, editor: Editor) -> Added:
    """Puts what the editor kept at the end of the draft, where it can be edited like any other."""
    draft = lock_draft(db, course_id)
    suggestion = find(db, course_id, id, lock=True)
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
    suggestion = find(db, course_id, id, lock=True)
    if suggestion.state != "discarded":
        check_round(suggestion, seen.round)
        end(suggestion, "discarded")
        db.commit()
    return show(db, suggestion)
