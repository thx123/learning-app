"""Saves the history of a real run for test_replay.py.

    uv run python tests/record_history.py NAME [--review]

With --review, it is the review of a version instead of a lesson that AI drafts. Record one whenever
a workflow's steps change, and keep the old ones.
"""

import asyncio
import sys
from datetime import timedelta
from pathlib import Path

from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker
from test_drafting import Api, tell
from test_review import tell as tell_review
from test_review import work as review_work

from learning_worker.drafting import TASK_QUEUE, WORK_QUEUE, DraftingWorkflow


async def draft(env: WorkflowEnvironment) -> str:
    api = Api()
    api.problems = [3, 1, 0]
    api.failures = [RuntimeError("Busy")]
    work = [api.write_lesson, api.check_lesson, api.finish_round]
    async with (
        Worker(env.client, task_queue=TASK_QUEUE, workflows=[DraftingWorkflow]),
        Worker(env.client, task_queue=WORK_QUEUE, activities=work),
    ):
        await tell(env, 1)
        await env.sleep(timedelta(days=3))
        await tell(env, 2)
        await env.sleep(timedelta(days=1))
        handle = await tell(env, 2, closed=True)
        await handle.result()
    return (await handle.fetch_history()).to_json()


async def review(env: WorkflowEnvironment) -> str:
    async with review_work(env):
        await tell_review(env, "waiting")
        await env.sleep(timedelta(days=3))
        handle = await tell_review(env, "approved")
        await handle.result()
    return (await handle.fetch_history()).to_json()


async def main(name: str, *options: str) -> None:
    async with await WorkflowEnvironment.start_time_skipping() as env:
        history = await (review if "--review" in options else draft)(env)
        # The identity names this computer.
        history = history.replace(env.client.identity, "recorder")
    path = Path(__file__).parent / "histories" / f"{name}.json"
    path.write_text(history + "\n")
    print(f"Saved {path.name}")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
