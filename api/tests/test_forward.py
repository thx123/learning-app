import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode
from test_courses import ATTEMPTS, EXERCISE, FIRST, RIGHT, WRONG, choose, solve, wait

from learning_api.db import engine
from learning_api.forward import Forwarder
from learning_api.models import Attempt, Outbox, User
from learning_api.samples import read_samples
from learning_api.sync import read_courses, save_courses


class Temporal:
    """Stands in for Temporal, and records what it was sent."""

    def __init__(self) -> None:
        self.sent: list[tuple[Any, dict[str, Any]]] = []
        self.down = False
        self.refused: set[str] = set()
        self.meanwhile = lambda: None

    async def start_workflow(self, name: str, learner: Any, **options: Any) -> None:
        if self.down:
            raise RPCError("Temporal is down", RPCStatusCode.UNAVAILABLE, b"")
        if learner.get("learner_id") in self.refused:
            raise RPCError("Too many signals", RPCStatusCode.INVALID_ARGUMENT, b"")
        self.sent.append((learner, {"name": name, **options}))
        self.meanwhile()

    def progress(self) -> list[dict[str, Any]]:
        return [options["start_signal_args"][0] for _, options in self.sent]


@pytest.fixture
def temporal() -> Temporal:
    return Temporal()


@pytest.fixture
def forwarder(db: Session, temporal: Temporal) -> Forwarder:
    return Forwarder(engine, temporal)  # type: ignore[arg-type]


def waiting(db: Session) -> int:
    db.rollback()  # Look again, and not at what an open transaction saw before.
    return db.scalar(select(func.count()).select_from(Outbox)) or 0


def test_the_workflow_hears_where_the_learner_stands(
    learner: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    answer = choose(WRONG)
    learner.post(ATTEMPTS, json=answer)
    learner.post(ATTEMPTS, json=answer)  # Sent twice, saved once.
    learner.post(ATTEMPTS, json=choose(RIGHT))
    for _ in range(2):
        asyncio.run(forwarder.forward())

    first, second = db.scalars(select(Attempt).order_by(Attempt.created_at)).all()
    days: dict[str, list[int]] = {}  # Two, if midnight fell between the answers.
    for attempt in (first, second):
        day = days.setdefault(str(attempt.created_at.astimezone(UTC).date()), [0, 0])
        day[0 if attempt.score == 1 else 1] += 1
    # All of it, so that nothing personal gets in. worker/tests/test_workflow.py reads this shape.
    assert temporal.progress() == [
        {
            "version": 2,
            "last_active": second.created_at.isoformat(),
            "cards": {
                EXERCISE.id: {
                    "step": 0,
                    "due": (first.created_at + timedelta(hours=16)).isoformat(),
                    "reviewed_at": second.created_at.isoformat(),
                }
            },
            "days": days,
        }
    ]
    id = str(first.user_id)
    started_with, options = temporal.sent[0]
    assert started_with == {"learner_id": id}
    assert (options["name"], options["id"], options["task_queue"], options["start_signal"]) == (
        "LearnerWorkflow",
        f"learner/{id}",
        "learning",
        "record_progress",
    )
    assert waiting(db) == 0


def test_answers_wait_while_temporal_is_down(
    learner: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    temporal.down = True
    solve(learner, FIRST)
    with pytest.raises(RPCError):
        asyncio.run(forwarder.forward())
    assert waiting(db) == 3

    temporal.down = False
    asyncio.run(forwarder.forward())
    assert [progress["version"] for progress in temporal.progress()] == [3]
    assert waiting(db) == 0


def test_an_answer_saved_while_another_is_sent_is_not_lost(
    learner: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    learner.post(ATTEMPTS, json=choose(WRONG))

    def answer_again() -> None:
        temporal.meanwhile = lambda: None
        learner.post(ATTEMPTS, json=choose(RIGHT))

    temporal.meanwhile = answer_again
    asyncio.run(forwarder.forward())
    assert waiting(db) == 1
    asyncio.run(forwarder.forward())
    assert [progress["version"] for progress in temporal.progress()] == [1, 2]


def test_one_refused_learner_does_not_hold_up_the_others(
    client: TestClient,
    learner: TestClient,
    db: Session,
    temporal: Temporal,
    forwarder: Forwarder,
) -> None:
    learner.post(ATTEMPTS, json=choose(RIGHT))
    bob = client.post("/sign-up", json={"email": "bob@example.com", "password": "bob's password"})
    headers = {"Authorization": f"Bearer {bob.json()['token']}"}
    answer = {**choose(RIGHT), "learner": "bob@example.com"}
    assert client.post(ATTEMPTS, json=answer, headers=headers).status_code == 201

    ids: dict[str, UUID] = dict(db.execute(select(User.email, User.id)).all())  # type: ignore[arg-type]
    ada, bobs = str(ids["ada@example.com"]), str(ids["bob@example.com"])
    temporal.refused = {ada}
    asyncio.run(forwarder.forward())
    assert [sent["learner_id"] for sent, _ in temporal.sent] == [bobs]
    assert waiting(db) == 1

    temporal.refused = set()
    forwarder.retry_at[ids["ada@example.com"]] = datetime.now(UTC)
    asyncio.run(forwarder.forward())
    assert [sent["learner_id"] for sent, _ in temporal.sent] == [bobs, ada]


def test_only_exercises_in_use_and_recent_days_are_sent(
    learner: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    solve(learner, FIRST)
    wait(db, 20)
    courses = read_courses()
    removed = courses[0].lessons[0].exercises.pop(0)
    save_courses(db, courses)
    asyncio.run(forwarder.forward())
    (progress,) = temporal.progress()
    assert set(progress["cards"]) == {exercise.id for exercise in FIRST.exercises} - {removed.id}
    assert (progress["version"], progress["days"]) == (3, {})


def test_answers_from_before_the_outbox_are_sent_too(
    learner: TestClient,
    db: Session,
    temporal: Temporal,
    forwarder: Forwarder,
    alembic_config: Config,
) -> None:
    learner.post(ATTEMPTS, json=choose(RIGHT))
    db.rollback()
    command.downgrade(alembic_config, "0001")
    command.upgrade(alembic_config, "head")
    asyncio.run(forwarder.forward())
    assert len(temporal.sent) == 1


def test_a_very_long_backlog_can_be_removed(
    learner: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    learner.post(ATTEMPTS, json=choose(RIGHT))
    db.execute(
        text("""
            WITH many AS (
                INSERT INTO attempts (user_id, exercise_id, answer, score)
                SELECT user_id, exercise_id, answer, score FROM attempts, generate_series(1, 66000)
                RETURNING id
            )
            INSERT INTO outbox SELECT id FROM many
        """)
    )
    db.commit()
    asyncio.run(forwarder.forward())
    assert waiting(db) == 0
    assert [progress["version"] for progress in temporal.progress()] == [66001]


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
    editor: TestClient, db: Session, temporal: Temporal, forwarder: Forwarder
) -> None:
    sample = read_samples()[0]
    course = editor.post("/studio/courses", json={"title": "AI for sales"}).json()["id"]
    new = {"id": str(uuid4()), "source": sample.source, "audience": sample.audience}
    editor.post(f"/studio/courses/{course}/suggestions", json=new)

    def refuse() -> None:
        raise WorkflowAlreadyStartedError(new["id"], "DraftingWorkflow")

    temporal.meanwhile = refuse
    for _ in range(2):
        asyncio.run(forwarder.forward())
    assert len(temporal.sent) == 1


def test_a_request_waits_while_temporal_is_down(
    editor: TestClient, temporal: Temporal, forwarder: Forwarder
) -> None:
    sample = read_samples()[0]
    course = editor.post("/studio/courses", json={"title": "AI for sales"}).json()["id"]
    new = {"id": str(uuid4()), "source": sample.source, "audience": sample.audience}
    assert editor.post(f"/studio/courses/{course}/suggestions", json=new).status_code == 201
    temporal.down = True
    with pytest.raises(RPCError):
        asyncio.run(forwarder.forward())
    temporal.down = False
    asyncio.run(forwarder.forward())
    assert len(temporal.sent) == 1
