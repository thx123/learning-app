"""Does the work that the drafting workflows ask for: `python -m learning_api.draft_worker`.

The workflow itself is in worker/src/learning_worker/drafting.py. This process has the texts and the
only copy of the AI key. Temporal keeps what passes through it for a long time, so only ids, numbers
and the kinds of errors do.
"""

import asyncio
import logging
import os
import signal
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from uuid import UUID

from temporalio import activity
from temporalio.exceptions import ApplicationError
from temporalio.worker import Worker

from .ai import Stopped, is_live
from .db import engine
from .drafting import Drafter
from .forward import connect

# These belong to the workflow, like the names of the activities below.
WORK_QUEUE = "drafting"
AT_ONCE = 4

log = logging.getLogger(__name__)


@dataclass
class Work:
    suggestion_id: str
    round: int
    attempt: int


@dataclass
class Outcome:
    suggestion_id: str
    round: int
    problem: str


# What the activities answer. It is there to be read in Temporal, so each number has a name.


@dataclass
class Wrote:
    sentences: int
    questions: int


@dataclass
class Checked:
    problems: int


@dataclass
class Finished:
    state: str


def carefully[Answer](step: Callable[[], Answer]) -> Answer:
    """Runs a step, and lets nothing of a text into the error that Temporal keeps."""
    try:
        return step()
    except Stopped as stopped:
        raise ApplicationError("", type=stopped.reason, non_retryable=True) from None
    except Exception as error:
        log.warning("A step failed: %s", type(error).__name__)
        raise ApplicationError(type(error).__name__) from None


class Activities:
    def __init__(self, drafter: Drafter) -> None:
        self.drafter = drafter

    @activity.defn
    def write_lesson(self, work: Work) -> Wrote:
        id = UUID(work.suggestion_id)
        return Wrote(*carefully(lambda: self.drafter.write(id, work.round, work.attempt)))

    @activity.defn
    def check_lesson(self, work: Work) -> Checked:
        id = UUID(work.suggestion_id)
        return Checked(carefully(lambda: self.drafter.check(id, work.round, work.attempt)))

    @activity.defn
    def finish_round(self, outcome: Outcome) -> Finished:
        id = UUID(outcome.suggestion_id)
        return Finished(carefully(lambda: self.drafter.finish(id, outcome.round, outcome.problem)))


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if is_live() and not os.environ.get("GEMINI_API_KEY"):
        sys.exit("AI=gemini needs a GEMINI_API_KEY. See .env.example.")
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(name, stop.set)
    activities = Activities(Drafter(engine))
    with ThreadPoolExecutor(AT_ONCE) as threads:
        async with Worker(
            await connect(),
            task_queue=WORK_QUEUE,
            activities=[
                activities.write_lesson,
                activities.check_lesson,
                activities.finish_round,
            ],
            activity_executor=threads,
            max_concurrent_activities=AT_ONCE,
        ):
            log.info("Ready to draft")
            await stop.wait()


if __name__ == "__main__":
    asyncio.run(main())
