import json
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from draft_now import draft
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from temporalio.exceptions import ApplicationError

from learning_api import ai
from learning_api.db import engine
from learning_api.draft_worker import Activities, Checked, Finished, Outcome, Work, Wrote
from learning_api.drafting import (
    Drafter,
    Verdicts,
    Written,
    doubt,
    find_flags,
    find_weaknesses,
    judge,
    plain,
    to_lesson,
)
from learning_api.models import AiCall, Suggestion
from learning_api.samples import read_samples

SAMPLE = read_samples()[0]
SOURCE = "Read each quote in the original. Delete any point without one. " * 5


def written(**changes: Any) -> Written:
    lesson = {
        "title": "Check a brief",
        "summary": "Trust only what has a quote.",
        "blocks": [
            {"kind": "heading", "sentences": [{"text": "Check", "quote": ""}]},
            {
                "kind": "paragraph",
                "sentences": [
                    {"text": "Read each quote.", "quote": "Read each quote in the original."},
                    {"text": "Try it today.", "quote": ""},
                ],
            },
            {"kind": "heading", "sentences": [{"text": "Then", "quote": ""}]},
            {
                "kind": "list",
                "sentences": [
                    {"text": "Delete the rest.", "quote": "delete any  point\nwithout one"}
                ],
            },
        ],
        "questions": [question()],
    }
    return Written.model_validate({**lesson, **changes})


def question(**changes: Any) -> dict[str, Any]:
    return {
        "prompt": "A point has no quote. What now?",
        "quote": "Delete any point without one.",
        "choices": [
            {"text": "Delete it", "why": "Nobody may have said it.", "correct": True},
            {"text": "Keep it", "why": "It may be made up.", "correct": False},
        ],
        **changes,
    }


FINE = {
    "sentences": [{"number": n, "fine": True, "reason": ""} for n in range(3)],
    "questions": [{"number": 0, "fine": True, "reason": ""}],
}


def start(
    editor: TestClient, source: str = SAMPLE.source, audience: str = "Sales"
) -> tuple[str, str]:
    course = editor.post("/studio/courses", json={"title": "AI for sales"}).json()["id"]
    reply = editor.post(
        f"/studio/courses/{course}/suggestions",
        json={"id": str(uuid4()), "source": source, "audience": audience},
    )
    assert reply.status_code == 201, reply.text
    return f"/studio/courses/{course}", reply.json()["id"]


# The checks


def test_a_quote_must_be_in_the_source() -> None:
    assert list(find_flags(written(), SOURCE)) == []
    invented = written()
    invented.blocks[1].sentences[0].quote = "Read each quote twice in the original."
    invented.blocks[3].sentences[0].quote = "Delete"
    flags = [(flag.number, flag.reason) for flag in find_flags(invented, SOURCE)]
    assert flags == [
        (0, "The source doesn't contain this passage."),
        (2, "The passage is too short to show anything."),
    ]


@pytest.mark.parametrize(
    ("quote", "is_there"),
    [
        ("15 days to respond", True),
        ("5 days to respond", False),
        ("days to respond", True),
        ("days to res", False),
        ("costs 1.5", True),
        ("costs 1", False),
        ("No refunds.", True),
    ],
)
def test_a_quote_has_whole_words_and_numbers(quote: str, is_there: bool) -> None:
    source = plain("Allow 15 days to respond. It costs 1.5 dollars. No refunds.")
    assert (doubt(quote, source) == "") == is_there


def test_a_quote_typed_in_another_way_still_counts() -> None:
    curly = written()
    curly.blocks[1].sentences[0].quote = "Don’t trust “likely” – check"
    assert not list(find_flags(curly, SOURCE + 'Don\'t trust "likely" - check it.'))


@pytest.mark.parametrize(
    ("choices", "problem"),
    [
        ([("Delete it", False), ("Keep it", False)], "exactly one"),
        ([("Delete it", True), ("Keep it", True)], "exactly one"),
        ([("Delete it", True), ("delete  it", False)], "the same choice twice"),
        ([("Delete it, because nobody said it", True), ("Keep it", False)], "much longer"),
        ([("Delete it", True), ("All of the above", False)], "guessed"),
        ([("Delete it", True), ("", False)], "empty"),
    ],
)
def test_weak_questions_are_found(choices: list[tuple[str, bool]], problem: str) -> None:
    weak = [{"text": text, "why": "So.", "correct": correct} for text, correct in choices]
    lesson = written(questions=[question(choices=weak)])
    assert problem in " ".join(find_weaknesses(lesson.questions[0]))


def test_what_the_ai_did_not_check_is_not_fine() -> None:
    assert list(judge(written(), Verdicts.model_validate(FINE))) == []
    skipped = {**FINE, "sentences": FINE["sentences"][:2]}
    assert [flag.number for flag in judge(written(), Verdicts.model_validate(skipped))] == [2]


def test_a_bad_verdict_is_never_overruled() -> None:
    bad = {"number": 0, "fine": False, "reason": "No."}
    good = {"number": 0, "fine": True, "reason": ""}
    for both in ([bad, good], [good, bad]):
        verdicts = Verdicts.model_validate({**FINE, "questions": both})
        assert [flag.reason for flag in judge(written(), verdicts)] == ["No."]


def test_the_course_shows_what_the_editor_saw() -> None:
    lesson = written()
    lesson.blocks[1].sentences[0].text = "Do ~~not~~ *respond* to a_b_c [here](x) &amp; <b>."
    lesson.blocks[3].sentences[0].text = "1. # is not a heading"
    body = to_lesson(lesson, {0, 2}, set()).body
    assert r"Do \~\~not\~\~ \*respond\* to a\_b\_c \[here\](x) \&amp; \<b>." in body
    assert r"- 1\. # is not a heading" in body


def test_a_heading_goes_with_the_sentences_below_it() -> None:
    body = "## Check\n\nRead each quote. Try it today.\n\n## Then\n\n- Delete the rest."
    assert to_lesson(written(), {0, 1, 2}, {0}).body == body
    partly = to_lesson(written(), {1}, set())
    assert partly.body == "## Check\n\nTry it today."
    assert partly.exercises == []


# From a source to a lesson in the course


def test_the_example_goes_through_every_step(editor: TestClient, db: Session) -> None:
    path, id = start(editor)
    waiting = editor.get(f"{path}/suggestions/{id}").json()
    assert (waiting["state"], waiting["prepared"], waiting["lesson"]) == ("waiting", True, None)

    draft(UUID(id))
    ready = editor.get(f"{path}/suggestions/{id}").json()
    assert ready["state"] == "ready"
    assert [step["text"] for step in ready["steps"]] == [
        "Wrote: 10 sentences and 2 questions.",
        "Checked it against the source: 4 problems.",
        "Rewrote it to fix that: 9 sentences and 2 questions.",
        "Checked it against the source: 1 problem.",
    ]
    assert ready["steps"][1]["found"][1] == {
        "text": "Teams that check first ship 40% faster.",
        "reason": "The source doesn't contain this passage.",
    }
    sentences = [s for b in ready["lesson"]["blocks"] for s in b["sentences"]]
    assert [s["number"] for s in sentences if s["flag"]] == [8]
    assert editor.get(path).json()["suggestions"] == [
        {"id": id, "title": "Check the license before you use a package", "state": "ready"}
    ]

    keep = {"round": 1, "sentences": list(range(8)), "questions": [0, 1]}
    lesson_id = editor.post(f"{path}/suggestions/{id}/add", json=keep).json()["lesson_id"]
    course = editor.get(path).json()
    (lesson,) = course["content"]["lessons"]
    assert lesson["id"] == lesson_id
    assert "Most authors" not in lesson["body"]
    assert len(lesson["exercises"]) == 2
    assert course["problems"] == ["The course needs a summary."]
    assert (course["revision"], course["suggestions"]) == (2, [])
    # Twice adds nothing.
    assert editor.post(f"{path}/suggestions/{id}/add", json=keep).status_code == 409
    assert db.scalar(select(func.count()).select_from(AiCall)) == 0


def test_the_prepared_answers_fit_their_source() -> None:
    for sample in read_samples():
        for step, answer in sample.answers.items():
            if step.endswith("write"):
                check = Verdicts.model_validate(sample.answers[step.replace("write", "check")])
                lesson = Written.model_validate(answer)
                assert len(check.sentences) == len(lesson.sentences()), step
                assert len(check.questions) == len(lesson.questions), step
                flags = {(f.kind, f.number) for f in find_flags(lesson, sample.source)}
                # Only the first try has mistakes that need no judgment to find.
                assert flags == ({("sentence", 2), ("question", 0)} if step[:3] == "1.1" else set())


def test_an_example_that_is_gone_breaks_no_page(editor: TestClient, db: Session) -> None:
    path, id = start(editor)
    draft(UUID(id))
    _, waiting = start(editor)
    db.execute(update(Suggestion).values(sample="gone"))
    db.commit()
    old = editor.get(f"{path}/suggestions/{id}").json()
    assert (old["state"], old["can_ask"], old["notes"]) == ("ready", False, [])
    with pytest.raises(ai.Stopped, match="example"):
        Drafter(engine).write(UUID(waiting), 1, 1)


def test_a_change_makes_another_round(editor: TestClient) -> None:
    path, id = start(editor)
    draft(UUID(id))
    ready = editor.get(f"{path}/suggestions/{id}").json()
    again = f"{path}/suggestions/{id}/again"
    assert editor.post(again, json={"round": 1, "note": ""}).status_code == 400
    assert editor.post(again, json={"round": 1, "note": "In French"}).status_code == 409
    assert editor.post(again, json={"round": 1, "note": ready["notes"][0]}).status_code == 200
    assert editor.post(again, json={"round": 1, "note": ready["notes"][0]}).status_code == 409
    draft(UUID(id))
    second = editor.get(f"{path}/suggestions/{id}").json()
    assert (second["state"], second["round"], second["can_ask"]) == ("ready", 2, False)
    assert len(second["lesson"]["questions"]) == 3
    assert second["steps"][-1]["text"] == "Checked it against the source: 0 problems."


def test_the_same_form_asks_only_once(editor: TestClient, db: Session) -> None:
    course = editor.post("/studio/courses", json={"title": "AI for sales"}).json()["id"]
    form = {"id": str(uuid4()), "source": SAMPLE.source, "audience": "Sales"}
    path = f"/studio/courses/{course}/suggestions"
    first, second = (editor.post(path, json=form).json() for _ in range(2))
    assert first == second
    assert db.scalar(select(func.count()).select_from(Suggestion)) == 1


def test_an_old_tab_does_not_discard_a_newer_round(editor: TestClient) -> None:
    path, id = start(editor)
    draft(UUID(id))
    note = editor.get(f"{path}/suggestions/{id}").json()["notes"][0]
    editor.post(f"{path}/suggestions/{id}/again", json={"round": 1, "note": note})
    reply = editor.post(f"{path}/suggestions/{id}/discard", json={"round": 1})
    assert reply.status_code == 409
    assert editor.get(f"{path}/suggestions/{id}").json()["state"] == "waiting"


def test_a_step_that_runs_again_changes_nothing(editor: TestClient) -> None:
    path, id = start(editor)
    activities = Activities(Drafter(engine))
    work = Work(id, 1, 1)
    wrote = activities.write_lesson(work)
    assert wrote == Wrote(sentences=10, questions=2)
    assert activities.check_lesson(work) == Checked(problems=4)
    before = editor.get(f"{path}/suggestions/{id}").json()
    assert activities.write_lesson(work) == wrote
    assert activities.check_lesson(work) == Checked(problems=4)
    assert editor.get(f"{path}/suggestions/{id}").json() == before


def test_a_discarded_lesson_stays_that_way(editor: TestClient) -> None:
    path, id = start(editor)
    assert (
        editor.post(f"{path}/suggestions/{id}/discard", json={"round": 1}).json()["state"]
        == "discarded"
    )
    activities = Activities(Drafter(engine))
    assert activities.write_lesson(Work(id, 1, 1)) == Wrote(sentences=0, questions=0)
    assert activities.finish_round(Outcome(id, 1, "")) == Finished(state="discarded")
    after = editor.get(f"{path}/suggestions/{id}").json()
    assert (after["state"], after["steps"]) == ("discarded", [])


def test_only_the_example_works_without_an_ai_service(editor: TestClient) -> None:
    course = editor.post("/studio/courses", json={"title": "AI for sales"}).json()["id"]
    assert editor.get("/studio/ai").json()["live"] is False
    new = {"id": str(uuid4()), "source": SOURCE, "audience": "Sales"}
    reply = editor.post(f"/studio/courses/{course}/suggestions", json=new)
    assert reply.status_code == 409
    assert "only the example works" in reply.json()["detail"]


def test_a_suggestion_belongs_to_its_course(editor: TestClient) -> None:
    _, id = start(editor)
    other = editor.post("/studio/courses", json={"title": "Another"}).json()["id"]
    assert editor.get(f"/studio/courses/{other}/suggestions/{id}").status_code == 404


# With an AI service


class Service:
    """Stands in for Gemini."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.answers: list[Any] = []

    def reply(self, answer: Any, status: str = "completed") -> None:
        content = [{"type": "text", "text": json.dumps(answer)}]
        body = {
            "status": status,
            "steps": [{"type": "thought"}, {"type": "model_output", "content": content}],
            "usage": {"total_input_tokens": 1_000, "total_tokens": 3_000},
        }
        self.answers.append(httpx.Response(200, json=body))

    def send(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> Service:
    service = Service()
    monkeypatch.setenv("AI", "gemini")
    monkeypatch.setenv("AI_MONTHLY_LIMIT", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-key")
    monkeypatch.setattr(ai, "send", service.send)
    return service


def spent(db: Session) -> Decimal:
    db.rollback()
    return ai.spent_this_month(db)


COST = Decimal("0.0165")  # 1,000 tokens in and 2,000 out


def test_any_source_works_with_an_ai_service(
    editor: TestClient, db: Session, service: Service
) -> None:
    path, id = start(editor, SOURCE, "People who write briefs")
    service.reply(written().model_dump())
    service.reply(FINE)
    draft(UUID(id))
    ready = editor.get(f"{path}/suggestions/{id}").json()
    assert (ready["state"], ready["prepared"], ready["can_ask"]) == ("ready", False, True)
    assert spent(db) == 2 * COST

    first, second = (json.loads(request.content) for request in service.requests)
    assert SOURCE.strip() in first["input"] and "People who write briefs" in first["input"]
    assert first["store"] is False
    assert "$ref" not in json.dumps(first) and "$defs" not in json.dumps(first)
    assert "Sentence 2: Delete the rest." in second["input"]
    assert "not-a-key" not in json.dumps(first)


def test_a_rewrite_says_what_to_fix_or_change(editor: TestClient, service: Service) -> None:
    path, id = start(editor, SOURCE)
    wrong = {**FINE, "questions": [{"number": 0, "fine": False, "reason": "Both are right."}]}
    for answer in (written().model_dump(), wrong, written().model_dump(), FINE):
        service.reply(answer)
    draft(UUID(id))
    assert "- question 0: Both are right." in json.loads(service.requests[2].content)["input"]

    again = {"round": 1, "note": "Make it shorter"}
    assert editor.post(f"{path}/suggestions/{id}/again", json=again).status_code == 200
    service.reply(written().model_dump())
    service.reply(FINE)
    draft(UUID(id))
    asked = json.loads(service.requests[4].content)["input"]
    assert "asks for this change: Make it shorter" in asked and "Both are right" not in asked


def test_a_paid_answer_is_used_again_after_a_crash(
    editor: TestClient, db: Session, service: Service
) -> None:
    _, id = start(editor, SOURCE)
    service.reply(written().model_dump())
    step = ("1.1 write", "Rules", "Question", Written)
    ai.ask(db, UUID(id), *step)  # The answer was saved, and then the process died.
    Drafter(engine).write(UUID(id), 1, 1)
    assert len(service.requests) == 1
    assert spent(db) == COST


def test_a_second_try_does_not_pay_while_the_first_waits(
    editor: TestClient, db: Session, service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, id = start(editor, SOURCE)
    work = Work(id, 1, 1)
    problems = []

    def slow(request: httpx.Request) -> httpx.Response:
        monkeypatch.setattr(ai, "send", service.send)
        with pytest.raises(ApplicationError) as error:  # Temporal starts it again meanwhile.
            Activities(Drafter(engine)).write_lesson(work)
        problems.append(error.value.type or str(error.value))
        return service.send(request)

    service.reply(written().model_dump())
    monkeypatch.setattr(ai, "send", slow)
    Activities(Drafter(engine)).write_lesson(work)
    assert (problems, len(service.requests)) == (["Busy"], 1)
    assert spent(db) == COST


def test_a_call_that_died_is_given_up_later(
    editor: TestClient, db: Session, service: Service
) -> None:
    _, id = start(editor, SOURCE)
    ai.set_aside(db, UUID(id), "1.1 write", 1_000)  # And then the process died.
    with pytest.raises(ai.Busy):
        ai.set_aside(db, UUID(id), "1.1 write", 1_000)
    db.rollback()
    db.execute(update(AiCall).values(created_at=AiCall.created_at - ai.LEASE))
    db.commit()
    ai.set_aside(db, UUID(id), "1.1 write", 1_000)


def test_nothing_is_sent_once_ai_is_off(
    editor: TestClient, db: Session, service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, id = start(editor, SOURCE)
    monkeypatch.setenv("AI", "saved")
    with pytest.raises(ApplicationError) as error:
        Activities(Drafter(engine)).write_lesson(Work(id, 1, 1))
    assert (error.value.type, service.requests, spent(db)) == ("off", [], 0)


def test_the_monthly_limit_holds_before_the_call(
    editor: TestClient, db: Session, service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, id = start(editor, SOURCE)
    monkeypatch.setenv("AI_MONTHLY_LIMIT", "0.12")  # A call may cost a little more than that.
    with pytest.raises(ApplicationError) as error:
        Activities(Drafter(engine)).write_lesson(Work(id, 1, 1))
    assert (error.value.type, error.value.non_retryable) == ("budget", True)
    assert service.requests == []

    Drafter(engine).finish(UUID(id), 1, "budget")
    failed = editor.get(f"{path}/suggestions/{id}").json()
    assert failed["state"] == "failed" and "used up" in failed["problem"]
    assert editor.post(f"{path}/suggestions/{id}/again", json={"round": 1}).status_code == 200


@pytest.mark.parametrize(
    ("answer", "problem", "final", "cost"),
    [
        (httpx.Response(429), "Busy", False, 0),
        (httpx.Response(503), "Busy", False, 0),
        (httpx.Response(401), "key", True, 0),
        (httpx.Response(402), "budget", True, 0),
        (httpx.ConnectError("Down"), "Busy", False, 0),
        (httpx.ReadTimeout("Slow"), "Busy", False, "most"),
        (httpx.Response(200, text="Not JSON"), "Busy", False, "most"),
    ],
)
def test_problems_with_the_ai_service(
    editor: TestClient,
    db: Session,
    service: Service,
    answer: Any,
    problem: str,
    final: bool,
    cost: Any,
) -> None:
    _, id = start(editor, SOURCE)
    service.answers.append(answer)
    with pytest.raises(ApplicationError) as error:
        Activities(Drafter(engine)).write_lesson(Work(id, 1, 1))
    assert (error.value.type or str(error.value), error.value.non_retryable) == (problem, final)
    if cost == "most":  # Nobody knows what it cost.
        assert spent(db) > Decimal("0.12")
    else:
        assert spent(db) == cost


def test_answers_that_cannot_be_used_are_not_paid_forever(
    editor: TestClient, db: Session, service: Service
) -> None:
    _, id = start(editor, SOURCE)
    problems = []
    for _ in range(4):
        service.reply({"title": "A secret from the source"})
        with pytest.raises(ApplicationError) as error:
            Activities(Drafter(engine)).write_lesson(Work(id, 1, 1))
        problems.append(error.value.type or str(error.value))
        assert "secret" not in repr(error.value) and error.value.__cause__ is None
    assert problems == ["Busy", "Busy", "Busy", "bad_answer"]
    assert spent(db) == 3 * COST


def test_costs_stay_when_a_suggestion_goes(
    editor: TestClient, db: Session, service: Service
) -> None:
    _, id = start(editor, SOURCE)
    service.reply(written().model_dump())
    Drafter(engine).write(UUID(id), 1, 1)
    db.delete(db.get_one(Suggestion, UUID(id)))
    db.commit()
    assert spent(db) == COST
