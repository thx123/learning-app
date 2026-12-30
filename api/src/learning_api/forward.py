"""Tells the workflows what happened in the studio: `python -m learning_api.forward`.

A drafting workflow hears what the editor wants, and a review workflow what was decided. This also
deletes the spaces of guests whose time is over, once their workflows know.

It runs beside the API, so that nobody in the studio ever waits for Temporal. While Temporal is
down, `told` stays behind in the tables. A workflow gets all that it should know by now each time,
so it doesn't matter if a message arrives twice or late.
"""

import asyncio
import logging
import os
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, func, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode

from . import demo
from .db import engine
from .models import Suggestion, Version
from .studio import count_changes

# These belong to the worker, in worker/src/learning_worker/. Nothing is imported from there.
DRAFTING = "DraftingWorkflow"
WISHES = "record_wishes"
REVIEW = "ReviewWorkflow"
STATE = "record_state"
TASK_QUEUE = "learning"

PAUSE = 2  # seconds
LONGEST_PAUSE = 30
RETRY_ONE = 60  # when Temporal works, but refuses one message
DOWN = (RPCStatusCode.UNAVAILABLE, RPCStatusCode.DEADLINE_EXCEEDED, RPCStatusCode.CANCELLED)

log = logging.getLogger(__name__)


async def connect() -> Client:
    return await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        namespace=os.environ.get("TEMPORAL_NAMESPACE", "default"),
        # Temporal keeps the identity in every history. The default includes this computer's name.
        identity="learning-api",
    )


class Forwarder:
    def __init__(self, engine: Engine, client: Client) -> None:
        self.engine = engine
        self.client = client
        self.retry_at: dict[UUID | tuple[str, int], datetime] = {}

    async def forward(self) -> None:
        """Tells every workflow that has news. Raises if Temporal is down."""
        with Session(self.engine) as db:
            drafts = db.scalars(
                select(Suggestion.id)
                .where(Suggestion.told < Suggestion.changes)
                .order_by(Suggestion.created_at)
            ).all()
            reviews = db.execute(
                select(Version.course_id, Version.number)
                .where(Version.told.is_distinct_from(Version.state))
                .order_by(Version.sent_at)
            ).all()
        for id, tell in [
            *((id, self.tell_draft) for id in drafts),
            *((tuple(id), self.tell_review) for id in reviews),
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

    async def tell_draft(self, id: UUID) -> None:
        with Session(self.engine) as db:
            suggestion = db.get(Suggestion, id)
            if suggestion is None:
                return
            changes, state = suggestion.changes, suggestion.state
            wishes = {"rounds": suggestion.round, "closed": state in ("added", "discarded")}
        await self.send(DRAFTING, f"draft/{id}", {"suggestion_id": str(id)}, WISHES, wishes)
        with Session(self.engine) as db:
            # What changed since then is still to be told.
            told = func.greatest(Suggestion.told, changes)
            db.execute(update(Suggestion).where(Suggestion.id == id).values(told=told))
            db.commit()

    async def tell_review(self, id: tuple[str, int]) -> None:
        with Session(self.engine) as db:
            version = db.get(Version, id)
            if version is None:
                return
            state, workflow_id = version.state, version.workflow_id
            about = {"version": version.number, **count_changes(db, version)}
        await self.send(REVIEW, workflow_id, about, STATE, {"state": state})
        with Session(self.engine) as db:
            course_id, number = id
            db.execute(
                update(Version)
                .where(Version.course_id == course_id, Version.number == number)
                .values(told=state)
            )
            db.commit()

    async def send(self, workflow: str, id: str, about: Any, signal: str, news: Any) -> None:
        """Starts the workflow if there is none yet."""
        try:
            await self.client.start_workflow(
                workflow,
                about,
                id=id,
                # It only ends once the editor is done, so late news must not start it again.
                id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
                task_queue=TASK_QUEUE,
                start_signal=signal,
                start_signal_args=[news],
            )
        except WorkflowAlreadyStartedError:
            log.info("The workflow %s has already ended", id)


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
