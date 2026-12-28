import asyncio
from datetime import datetime, timedelta
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_courses import ATTEMPTS, EXERCISE, RIGHT, WRONG, choose

from learning_api.forward import forward_one
from learning_api.models import Attempt, Outbox


class Temporal:
    """Stands in for Temporal, and records what it was sent."""

    def __init__(self) -> None:
        self.sent: list[tuple[Any, dict[str, Any]]] = []
        self.down = False

    async def start_workflow(self, name: str, learner: Any, **options: Any) -> None:
        if self.down:
            raise RuntimeError("Temporal is down")
        self.sent.append((learner, {"name": name, **options}))

    def reviews(self) -> list[dict[str, Any]]:
        return [options["start_signal_args"][0] for _, options in self.sent]


@pytest.fixture
def temporal() -> Temporal:
    return Temporal()


def forward(db: Session, temporal: Temporal) -> None:
    async def all_of_them() -> None:
        while await forward_one(db, temporal):  # type: ignore[arg-type]
            pass

    asyncio.run(all_of_them())


def waiting(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Outbox)) or 0


def test_the_workflow_hears_about_each_answer_once(
    learner: TestClient, db: Session, temporal: Temporal
) -> None:
    answer = choose(WRONG)
    learner.post(ATTEMPTS, json=answer)
    learner.post(ATTEMPTS, json=answer)  # Sent twice, saved once.
    learner.post(ATTEMPTS, json=choose(RIGHT))
    forward(db, temporal)
    forward(db, temporal)

    first, second = db.scalars(select(Attempt).order_by(Attempt.created_at)).all()
    # All of it, so that nothing personal gets in. worker/tests/test_workflow.py reads this shape.
    due = (first.created_at + timedelta(hours=16)).isoformat()
    assert temporal.reviews() == [
        {
            "card_id": EXERCISE.id,
            "knew_it": knew_it,
            "reviewed_at": attempt.created_at.isoformat(),
            "step": 0,
            "due": due,
        }
        for attempt, knew_it in ((first, False), (second, True))
    ]
    id = str(first.user_id)
    started_with, options = temporal.sent[0]
    assert started_with == {"learner_id": id}
    assert (options["name"], options["id"], options["task_queue"], options["start_signal"]) == (
        "LearnerWorkflow",
        f"learner/{id}",
        "learning",
        "record_review",
    )
    assert waiting(db) == 0


def test_answers_wait_while_temporal_is_down(
    learner: TestClient, db: Session, temporal: Temporal
) -> None:
    temporal.down = True
    assert learner.post(ATTEMPTS, json=choose(WRONG)).json()["correct"] is False
    assert learner.post(ATTEMPTS, json=choose(RIGHT)).json()["correct"] is True
    with pytest.raises(RuntimeError):
        forward(db, temporal)
    db.rollback()
    assert waiting(db) == 2

    temporal.down = False
    forward(db, temporal)
    times = [datetime.fromisoformat(review["reviewed_at"]) for review in temporal.reviews()]
    assert len(times) == 2 and times == sorted(times)


def test_answers_from_before_the_outbox_are_sent_too(
    learner: TestClient, db: Session, temporal: Temporal, alembic_config: Config
) -> None:
    learner.post(ATTEMPTS, json=choose(RIGHT))
    db.rollback()
    command.downgrade(alembic_config, "0001")
    command.upgrade(alembic_config, "head")
    forward(db, temporal)
    assert len(temporal.sent) == 1
