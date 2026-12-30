import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode

from learning_api.db import engine
from learning_api.forward import Forwarder
from learning_api.models import Version
from learning_api.samples import read_samples


class Temporal:
    """Stands in for Temporal, and records what it was sent."""

    def __init__(self) -> None:
        self.sent: list[tuple[Any, dict[str, Any]]] = []
        self.down = False
        self.refused: set[str] = set()
        self.meanwhile = lambda: None

    async def start_workflow(self, name: str, started_with: Any, **options: Any) -> None:
        if self.down:
            raise RPCError("Temporal is down", RPCStatusCode.UNAVAILABLE, b"")
        if options["id"] in self.refused:
            raise RPCError("Too many signals", RPCStatusCode.INVALID_ARGUMENT, b"")
        self.sent.append((started_with, {"name": name, **options}))
        self.meanwhile()


@pytest.fixture
def temporal() -> Temporal:
    return Temporal()


@pytest.fixture
def forwarder(db: Session, temporal: Temporal) -> Forwarder:
    return Forwarder(engine, temporal)  # type: ignore[arg-type]


def ask(editor: TestClient) -> str:
    """Asks for a lesson in a new course."""
    sample = read_samples()[0]
    course = editor.post("/studio/courses", json={"title": "AI for sales"}).json()["id"]
    new = {"id": str(uuid4()), "source": sample.source, "audience": sample.audience}
    reply = editor.post(f"/studio/courses/{course}/suggestions", json=new)
    assert reply.status_code == 201
    return new["id"]


def test_one_refused_message_does_not_hold_up_the_others(
    editor: TestClient, temporal: Temporal, forwarder: Forwarder
) -> None:
    first, second = ask(editor), ask(editor)
    temporal.refused = {f"draft/{first}"}
    for _ in range(2):  # It waits a while before it tries the first one again.
        asyncio.run(forwarder.forward())
    assert [sent["suggestion_id"] for sent, _ in temporal.sent] == [second]

    temporal.refused = set()
    forwarder.retry_at[UUID(first)] = datetime.now(UTC)
    asyncio.run(forwarder.forward())
    assert [sent["suggestion_id"] for sent, _ in temporal.sent] == [second, first]


def test_the_drafting_workflow_hears_what_the_editor_wants(
    editor: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    sample = read_samples()[0]
    course = editor.post("/studio/courses", json={"title": "AI for sales"}).json()["id"]
    path = f"/studio/courses/{course}/suggestions"
    new = {"id": str(uuid4()), "source": sample.source, "audience": sample.audience}
    id = editor.post(path, json=new).json()["id"]

    # The editor changes their mind while Temporal is being told.
    temporal.meanwhile = lambda: editor.post(f"{path}/{id}/discard", json={"round": 1}) and None
    for _ in range(3):
        asyncio.run(forwarder.forward())
        temporal.meanwhile = lambda: None

    # All of it, so that no text gets in. worker/src/learning_worker/drafting.py reads this shape.
    assert [(started_with, options) for started_with, options in temporal.sent] == [
        (
            {"suggestion_id": id},
            {
                "name": "DraftingWorkflow",
                "id": f"draft/{id}",
                "id_reuse_policy": WorkflowIDReusePolicy.REJECT_DUPLICATE,
                "task_queue": "learning",
                "start_signal": "record_wishes",
                "start_signal_args": [{"rounds": 1, "closed": closed}],
            },
        )
        for closed in (False, True)
    ]


def test_late_news_does_not_start_an_ended_workflow_again(
    editor: TestClient, temporal: Temporal, forwarder: Forwarder
) -> None:
    id = ask(editor)

    def refuse() -> None:
        raise WorkflowAlreadyStartedError(id, "DraftingWorkflow")

    temporal.meanwhile = refuse
    for _ in range(2):
        asyncio.run(forwarder.forward())
    assert len(temporal.sent) == 1


def test_a_request_waits_while_temporal_is_down(
    editor: TestClient, temporal: Temporal, forwarder: Forwarder
) -> None:
    ask(editor)
    temporal.down = True
    with pytest.raises(RPCError):
        asyncio.run(forwarder.forward())
    temporal.down = False
    asyncio.run(forwarder.forward())
    assert len(temporal.sent) == 1


LESSON = {
    "title": "Tie a bowline",
    "summary": "A loop that holds",
    "body": "Make a small loop first.",
    "exercises": [
        {
            "prompt": "What comes first?",
            "choices": [
                {"text": "A small loop", "why": "The end goes through it.", "correct": True},
                {"text": "A tight knot", "why": "It is hard to untie.", "correct": False},
            ],
        }
    ],
}


def send_version(editor: TestClient, course: str, *titles: str) -> int:
    """Sends a course with these lessons for review."""
    path = f"/studio/courses/{course}"
    lessons = [LESSON | {"title": title} for title in titles]
    draft = editor.get(path).json()
    content = {"title": "Knots", "summary": "Tie them", "lessons": lessons}
    save = {"revision": draft["revision"], "content": content}
    revision = editor.post(path, json=save).json()["revision"]
    return editor.post(f"{path}/versions", json={"revision": revision}).json()["number"]


def test_the_review_workflow_hears_what_was_decided(
    editor: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    course = editor.post("/studio/courses", json={"title": "Knots"}).json()["id"]
    path = f"/studio/courses/{course}/versions"
    number = send_version(editor, course, "Bowline", "Hitch")

    # The editor approves it while Temporal is being told.
    approve = {"approve": True}
    temporal.meanwhile = lambda: editor.post(f"{path}/{number}/decision", json=approve) and None
    for _ in range(3):
        asyncio.run(forwarder.forward())
        temporal.meanwhile = lambda: None

    id = editor.get(f"{path}/{number}").json()["workflow_id"]
    assert id == f"review/{course.removeprefix('knots-')}/1"  # No words from the title.
    # All of it, so that no text gets in. worker/src/learning_worker/review.py reads this shape.
    assert temporal.sent == [
        (
            {"version": 1, "new": 2, "changed": 0, "removed": 0},
            {
                "name": "ReviewWorkflow",
                "id": id,
                "id_reuse_policy": WorkflowIDReusePolicy.REJECT_DUPLICATE,
                "task_queue": "learning",
                "start_signal": "record_state",
                "start_signal_args": [{"state": state}],
            },
        )
        for state in ("waiting", "approved")
    ]


def test_each_version_has_a_review_workflow_of_its_own(
    editor: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    course = editor.post("/studio/courses", json={"title": "Knots"}).json()["id"]
    send_version(editor, course, "Bowline")
    asyncio.run(forwarder.forward())
    send_version(editor, course, "Bowline", "Hitch")  # Before anyone decided on the first one.
    asyncio.run(forwarder.forward())
    heard = [
        (sent["version"], options["start_signal_args"][0]["state"])
        for sent, options in temporal.sent
    ]
    assert heard == [(1, "waiting"), (1, "replaced"), (2, "waiting")]


def test_a_review_goes_on_while_temporal_is_down(
    editor: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    course = editor.post("/studio/courses", json={"title": "Knots"}).json()["id"]
    path = f"/studio/courses/{course}/versions/{send_version(editor, course, 'Bowline')}"
    temporal.down = True
    with pytest.raises(RPCError):
        asyncio.run(forwarder.forward())
    assert editor.post(f"{path}/decision", json={"approve": True}).status_code == 200
    assert editor.get(f"/courses/{course}").status_code == 200
    temporal.down = False
    asyncio.run(forwarder.forward())
    assert [options["start_signal_args"][0] for _, options in temporal.sent] == [
        {"state": "approved"}
    ]
    assert db.scalars(select(Version.told)).all() == ["approved"]
