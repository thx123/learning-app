import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import pytest
from temporalio import activity
from temporalio.client import WorkflowExecutionStatus, WorkflowHandle
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from learning_worker.drafting import (
    WORK_QUEUE,
    Checked,
    DraftingWorkflow,
    Outcome,
    Suggestion,
    Wishes,
    Work,
)
from learning_worker.messages import TASK_QUEUE

ID = "1f0c"


class Api:
    """Stands in for the process that writes and checks, and records what it was asked."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.finished: list[Outcome] = []
        self.problems = [0]  # what each check finds; the last one repeats
        self.failures: list[Exception] = []

    @activity.defn(name="write_lesson")
    async def write_lesson(self, work: Work) -> dict[str, int]:
        self.calls.append(f"write {work.round}.{work.attempt}")
        if self.failures:
            raise self.failures.pop(0)
        return {"sentences": 10, "questions": 2}

    @activity.defn(name="check_lesson")
    async def check_lesson(self, work: Work) -> Checked:
        self.calls.append(f"check {work.round}.{work.attempt}")
        return Checked(self.problems.pop(0) if len(self.problems) > 1 else self.problems[0])

    @activity.defn(name="finish_round")
    async def finish_round(self, outcome: Outcome) -> dict[str, str]:
        self.finished.append(outcome)
        return {"state": "failed" if outcome.problem else "ready"}


@pytest.fixture
def api() -> Api:
    return Api()


@pytest.fixture
def workers(env: WorkflowEnvironment, api: Api):
    @asynccontextmanager
    async def start() -> AsyncIterator[None]:
        work = [api.write_lesson, api.check_lesson, api.finish_round]
        async with (
            Worker(
                env.client,
                task_queue=TASK_QUEUE,
                workflows=[DraftingWorkflow],
                max_cached_workflows=0,  # Replays everything at each step.
            ),
            Worker(env.client, task_queue=WORK_QUEUE, activities=work),
        ):
            yield

    return start


async def tell(env: WorkflowEnvironment, rounds: int, closed: bool = False) -> WorkflowHandle:
    """As api/src/learning_api/forward.py does."""
    return await env.client.start_workflow(
        "DraftingWorkflow",
        Suggestion(ID),
        id=f"draft/{ID}",
        task_queue=TASK_QUEUE,
        start_signal="record_wishes",
        start_signal_args=[Wishes(rounds, closed)],
    )


async def test_a_lesson_without_problems_is_written_once(env, api, workers):
    async with workers():
        await tell(env, 1)
        await env.sleep(timedelta(minutes=1))
    assert api.calls == ["write 1.1", "check 1.1"]
    assert api.finished == [Outcome(ID, 1, "")]


async def test_a_lesson_with_problems_is_written_once_more_at_most(env, api, workers):
    api.problems = [3]
    async with workers():
        await tell(env, 1)
        await env.sleep(timedelta(minutes=1))
    assert api.calls == ["write 1.1", "check 1.1", "write 1.2", "check 1.2"]
    assert api.finished == [Outcome(ID, 1, "")]


async def test_temporal_says_what_each_step_is_for(env, api, workers):
    api.problems = [3, 1]
    async with workers():
        handle = await tell(env, 1)
        await env.sleep(timedelta(minutes=1))
        await tell(env, 2)
        await env.sleep(timedelta(minutes=1))
    labels = [
        json.loads(event.user_metadata.summary.data)
        async for event in handle.fetch_history_events()
        if event.HasField("activity_task_scheduled_event_attributes")
    ]
    assert labels == [
        "Write the lesson",
        "Check it against the source",
        "Rewrite it to fix 3 problems",
        "Check it again",
        "Tell the editor that it is ready",
        "Write it again, because the editor asked",
        "Check it against the source",
        "Rewrite it to fix 1 problem",
        "Check it again",
        "Tell the editor that it is ready",
    ]


async def test_it_waits_months_for_the_editor(env, api, workers):
    async with workers():
        handle = await tell(env, 1)
        await env.sleep(timedelta(days=100))
        assert (await handle.describe()).status == WorkflowExecutionStatus.RUNNING
        await tell(env, 1)  # The same news again changes nothing.
        await tell(env, 2)
        await env.sleep(timedelta(minutes=1))
        await tell(env, 2, closed=True)
        await handle.result()
    assert api.calls == ["write 1.1", "check 1.1", "write 2.1", "check 2.1"]
    assert [outcome.round for outcome in api.finished] == [1, 2]


async def test_a_busy_ai_service_is_asked_again(env, api, workers):
    api.failures = [RuntimeError("Busy")] * 3
    async with workers():
        await tell(env, 1)
        await env.sleep(timedelta(minutes=10))
    assert api.calls == ["write 1.1"] * 4 + ["check 1.1"]
    assert api.finished == [Outcome(ID, 1, "")]


async def test_giving_up_tells_the_editor_who_can_ask_again(env, api, workers):
    api.failures = [RuntimeError("Down")] * 8
    async with workers():
        await tell(env, 1)
        await env.sleep(timedelta(hours=1))
        assert api.finished == [Outcome(ID, 1, "unavailable")]
        await tell(env, 2)
        await env.sleep(timedelta(minutes=1))
    assert api.finished[1:] == [Outcome(ID, 2, "")]


async def test_what_trying_again_cannot_help_stops_at_once(env, api, workers):
    api.failures = [ApplicationError("", type="budget", non_retryable=True)]
    async with workers():
        await tell(env, 1)
        await env.sleep(timedelta(minutes=1))
    assert api.calls == ["write 1.1"]
    assert api.finished == [Outcome(ID, 1, "budget")]


async def test_a_lesson_that_nobody_wants_anymore_costs_nothing(env, api, workers):
    async with workers():
        handle = await tell(env, 1, closed=True)
        await handle.result()
    assert api.calls == []
