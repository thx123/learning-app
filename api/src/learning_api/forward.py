"""Tells the workflows what happened in the app: `python -m learning_api.forward`.

A learner's workflow hears where they stand, and a drafting workflow what the editor wants. It also
deletes the spaces of guests whose time is over, once their workflows know.

It runs beside the API, so that answering never waits for Temporal. While Temporal is down, answers
stay in the outbox. The workflow gets the learner's whole progress each time, not single answers, so
it doesn't matter if a message arrives twice, late, or after many answers.
"""

import asyncio
import logging
import os
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, Uuid, and_, any_, delete, func, literal, select, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode

from . import demo
from .db import engine
from .mastery import remember
from .models import Attempt, Course, Exercise, Lesson, Outbox, Suggestion

# These belong to the worker, in worker/src/learning_worker/. Nothing is imported from there.
WORKFLOW = "LearnerWorkflow"
SIGNAL = "record_progress"
DRAFTING = "DraftingWorkflow"
WISHES = "record_wishes"
TASK_QUEUE = "learning"

PAUSE = 2  # seconds
LONGEST_PAUSE = 30
RETRY_ONE = 60  # when Temporal works, but refuses one learner's message
DOWN = (RPCStatusCode.UNAVAILABLE, RPCStatusCode.DEADLINE_EXCEEDED, RPCStatusCode.CANCELLED)

log = logging.getLogger(__name__)


async def connect() -> Client:
    return await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        namespace=os.environ.get("TEMPORAL_NAMESPACE", "default"),
        # Temporal keeps the identity in every history. The default includes this computer's name.
        identity="learning-api",
    )


def describe(db: Session, learner: UUID, now: datetime) -> dict[str, Any]:
    """The worker's `Progress`. No email or answer text, because Temporal keeps what it gets."""
    in_use = and_(Exercise.active, Lesson.active, Course.active)
    answers = db.execute(
        select(Attempt.exercise_id, Attempt.score == 1, Attempt.created_at, in_use)
        .join(Exercise, Exercise.id == Attempt.exercise_id)
        .join(Lesson, Lesson.id == Exercise.lesson_id)
        .join(Course, Course.id == Lesson.course_id)
        .where(Attempt.user_id == learner)
        .order_by(Attempt.created_at)
    ).all()
    memories = remember((exercise, right, at) for exercise, right, at, used in answers if used)
    answered = {exercise: at for exercise, _, at, _ in answers}
    recent = Counter(
        (at.astimezone(UTC).date().isoformat(), right)
        for _, right, at, _ in answers
        if at > now - timedelta(days=14)
    )
    return {
        "version": len(answers),  # Only ever grows, because answers are never removed.
        "last_active": answers[-1][2].isoformat(),
        "cards": {
            exercise: {
                "step": memory.step,
                "due": memory.due.isoformat(),
                "reviewed_at": answered[exercise].isoformat(),
            }
            for exercise, memory in memories.items()
        },
        "days": {day: [recent[day, True], recent[day, False]] for day, _ in recent},
    }


class Forwarder:
    def __init__(self, engine: Engine, client: Client) -> None:
        self.engine = engine
        self.client = client
        self.retry_at: dict[UUID, datetime] = {}

    async def forward(self) -> None:
        """Tells every workflow that has news. Raises if Temporal is down."""
        with Session(self.engine) as db:
            waiting = db.scalars(
                select(Attempt.user_id)
                .join(Outbox, Outbox.attempt_id == Attempt.id)
                .group_by(Attempt.user_id)
                .order_by(func.min(Attempt.created_at))
            ).all()
            changed = db.scalars(
                select(Suggestion.id)
                .where(Suggestion.told < Suggestion.changes)
                .order_by(Suggestion.created_at)
            ).all()
        for id, tell in [
            *((suggestion, self.tell_wishes) for suggestion in changed),
            *((learner, self.tell) for learner in waiting),
        ]:
            if self.retry_at.get(id, datetime.min.replace(tzinfo=UTC)) > datetime.now(UTC):
                continue
            try:
                await tell(id)
                self.retry_at.pop(id, None)
            except RPCError as error:
                if error.status in DOWN:
                    raise
                # The others must not wait for this one.
                self.retry_at[id] = datetime.now(UTC) + timedelta(seconds=RETRY_ONE)
                log.error("Could not tell the workflow of %s: %s", id, error)

    async def tell_wishes(self, id: UUID) -> None:
        with Session(self.engine) as db:
            suggestion = db.get(Suggestion, id)
            if suggestion is None:
                return
            changes, state = suggestion.changes, suggestion.state
            wishes = {"rounds": suggestion.round, "closed": state in ("added", "discarded")}
        try:
            await self.client.start_workflow(
                DRAFTING,
                {"suggestion_id": str(id)},
                id=f"draft/{id}",
                # It only ends once the editor is done, so late news must not start it again.
                id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
                task_queue=TASK_QUEUE,
                start_signal=WISHES,
                start_signal_args=[wishes],
            )
        except WorkflowAlreadyStartedError:
            log.info("The workflow of %s has already ended", id)
        with Session(self.engine) as db:
            # What changed since then is still to be told.
            told = func.greatest(Suggestion.told, changes)
            db.execute(update(Suggestion).where(Suggestion.id == id).values(told=told))
            db.commit()

    async def tell(self, learner: UUID) -> None:
        with Session(self.engine) as db:
            # Read these first. An answer that is saved from here on stays in the outbox.
            news = db.scalars(
                select(Outbox.attempt_id).join(Attempt).where(Attempt.user_id == learner)
            ).all()
            if not news:
                return
            progress = describe(db, learner, datetime.now(UTC))
        await self.client.start_workflow(  # Starts it only if this learner has none yet.
            WORKFLOW,
            {"learner_id": str(learner)},
            id=f"learner/{learner}",
            task_queue=TASK_QUEUE,
            start_signal=SIGNAL,
            start_signal_args=[progress],
        )
        with Session(self.engine) as db:
            # As one array, because a statement can only have 65,535 parameters.
            sent = literal(list(news), ARRAY(Uuid))
            db.execute(delete(Outbox).where(Outbox.attempt_id == any_(sent)))
            db.commit()


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    forwarder: Forwarder | None = None
    pause = PAUSE
    while True:
        try:
            with Session(engine) as db:  # Even while Temporal is down.
                demo.clean_up(db)
            forwarder = forwarder or Forwarder(engine, await connect())
            await forwarder.forward()
            pause = PAUSE
        except (RPCError, RuntimeError, DBAPIError) as error:  # RuntimeError: could not connect
            pause = min(pause * 2, LONGEST_PAUSE)
            log.warning("Trying again in %s seconds: %s", pause, str(error).partition("\n")[0])
        await asyncio.sleep(pause)


if __name__ == "__main__":
    asyncio.run(main())
