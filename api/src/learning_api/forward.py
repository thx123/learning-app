"""Tells each learner's workflow about their answers: `python -m learning_api.forward`.

It runs beside the API, so that answering never waits for Temporal. While Temporal is down, answers
stay in the outbox. If this stops between sending one and removing it, the answer is sent again, and
the workflow ignores the second one.
"""

import asyncio
import logging
import os
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from temporalio.client import Client
from temporalio.service import RPCError

from .db import engine
from .mastery import remember
from .models import Attempt, Outbox

# These three belong to the worker, in worker/src/learning_worker/. Nothing is imported from there.
WORKFLOW = "LearnerWorkflow"
SIGNAL = "record_review"
TASK_QUEUE = "learning"

PAUSE = 2  # seconds
LONGEST_PAUSE = 30

log = logging.getLogger(__name__)


async def connect() -> Client:
    return await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        namespace=os.environ.get("TEMPORAL_NAMESPACE", "default"),
        # Temporal keeps the identity in every history. The default includes this computer's name.
        identity="learning-api",
    )


def describe(db: Session, attempt: Attempt) -> dict[str, Any]:
    """The worker's `Review`. No email or answer text, because Temporal keeps what it gets."""
    answers = db.execute(
        select(Attempt.exercise_id, Attempt.score == 1, Attempt.created_at)
        .where(
            Attempt.user_id == attempt.user_id,
            Attempt.exercise_id == attempt.exercise_id,
            Attempt.created_at <= attempt.created_at,
        )
        .order_by(Attempt.created_at)
    )
    memory = remember((exercise, right, at) for exercise, right, at in answers)[attempt.exercise_id]
    return {
        "card_id": attempt.exercise_id,
        "knew_it": attempt.score == 1,
        "reviewed_at": attempt.created_at.isoformat(),
        "step": memory.step,
        "due": memory.due.isoformat(),
    }


async def forward_one(db: Session, client: Client) -> bool:
    """Sends the oldest answer in the outbox. False if there is none."""
    oldest = (
        select(Outbox, Attempt)
        .join(Attempt, Attempt.id == Outbox.attempt_id)
        .order_by(Attempt.created_at)
        .limit(1)
        .with_for_update(of=Outbox)  # Two of these processes must not send in a different order.
    )
    row = db.execute(oldest).first()
    if row is None:
        return False
    waiting, attempt = row
    learner = str(attempt.user_id)
    await client.start_workflow(  # Starts it only if this learner has none yet.
        WORKFLOW,
        {"learner_id": learner},
        id=f"learner/{learner}",
        task_queue=TASK_QUEUE,
        start_signal=SIGNAL,
        start_signal_args=[describe(db, attempt)],
    )
    db.delete(waiting)
    db.commit()
    return True


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    client: Client | None = None
    pause = PAUSE
    while True:
        try:
            client = client or await connect()
            with Session(engine) as db:
                while await forward_one(db, client):
                    pass
            pause = PAUSE
        except (RPCError, RuntimeError, OperationalError) as error:  # Client.connect: RuntimeError
            pause = min(pause * 2, LONGEST_PAUSE)
            log.warning("Trying again in %s seconds: %s", pause, str(error).partition("\n")[0])
        await asyncio.sleep(pause)


if __name__ == "__main__":
    asyncio.run(main())
