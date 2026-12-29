"""Saves the history of a real run for test_replay.py.

    uv run python tests/record_history.py NAME [--app | --drafting]

With --app, the learner uses the web app instead of the `learner` command. With --drafting, it is a
lesson that AI drafts. Record one whenever a workflow's steps change, and keep the old ones.
"""

import asyncio
import sys
from datetime import timedelta
from pathlib import Path

from conftest import Outbox
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker
from test_drafting import Api, tell
from test_workflow import App, Visit

from learning_worker.drafting import WORK_QUEUE, DraftingWorkflow
from learning_worker.messages import TASK_QUEUE
from learning_worker.workflow import LearnerWorkflow


async def use_command(env: WorkflowEnvironment) -> None:
    visit = Visit(env)
    await visit.review("slices")
    await visit.review("dicts", knew_it=False)
    await visit.days(1)
    await visit.review("dicts")
    await visit.days(30)  # A reminder, a summary and a nudge, and then nothing.
    await visit.review("slices")
    await visit.days(2)


async def use_app(env: WorkflowEnvironment) -> None:
    now = await env.get_current_time()
    app = App(env, now)
    days = {str(app.at(0).date()): [1, 1]}
    await app.tell(2, now, days, one=app.at(1), two=app.at(1))
    await env.sleep(timedelta(days=3))
    await app.tell(3, await env.get_current_time(), days, one=app.at(6), two=app.at(1))
    await env.sleep(timedelta(days=30))  # Reminders, a summary and a nudge, and then nothing.
    await app.tell(4, await env.get_current_time(), days, one=app.at(6), two=app.at(34))
    await env.sleep(timedelta(days=2))


async def draft(env: WorkflowEnvironment) -> str:
    api = Api()
    api.problems = [3, 1, 0]
    api.failures = [RuntimeError("Busy")]
    work = [api.write_lesson, api.check_lesson, api.finish_round]
    async with Worker(env.client, task_queue=WORK_QUEUE, activities=work):
        await tell(env, 1)
        await env.sleep(timedelta(days=3))
        await tell(env, 2)
        await env.sleep(timedelta(days=1))
        handle = await tell(env, 2, closed=True)
        await handle.result()
    return (await handle.fetch_history()).to_json()


async def main(name: str, *options: str) -> None:
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(
            env.client,
            task_queue=TASK_QUEUE,
            workflows=[LearnerWorkflow, DraftingWorkflow],
            activities=[Outbox().send_message],
        ):
            if "--drafting" in options:
                history = await draft(env)
            else:
                await (use_app if "--app" in options else use_command)(env)
                history = (await Visit(env).handle.fetch_history()).to_json()
    # The identity names this computer.
    history = history.replace(env.client.identity, "recorder")
    path = Path(__file__).parent / "histories" / f"{name}.json"
    path.write_text(history + "\n")
    print(f"Saved {path.name}")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
