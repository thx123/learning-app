"""Saves the history of a real run for test_replay.py: uv run python tests/record_history.py NAME

Record one whenever the workflow's steps change, and keep the old ones.
"""

import asyncio
import sys
from pathlib import Path

from conftest import Outbox
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker
from test_workflow import Visit

from learning_worker.messages import TASK_QUEUE
from learning_worker.workflow import LearnerWorkflow


async def main(name: str) -> None:
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(
            env.client,
            task_queue=TASK_QUEUE,
            workflows=[LearnerWorkflow],
            activities=[Outbox().send_message],
        ):
            visit = Visit(env)
            await visit.review("slices")
            await visit.review("dicts", knew_it=False)
            await visit.days(1)
            await visit.review("dicts")
            await visit.days(30)  # A reminder, a summary and a nudge, and then nothing.
            await visit.review("slices")
            await visit.days(2)
            history = (await visit.handle.fetch_history()).to_json()
    # The identity names this computer.
    history = history.replace(env.client.identity, "recorder")
    path = Path(__file__).parent / "histories" / f"{name}.json"
    path.write_text(history + "\n")
    print(f"Saved {path.name}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
