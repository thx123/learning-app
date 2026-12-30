from datetime import timedelta

import pytest
from temporalio.client import WorkflowExecutionStatus, WorkflowHandle
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from learning_worker.drafting import TASK_QUEUE
from learning_worker.review import Review, ReviewWorkflow, Version


async def tell(env: WorkflowEnvironment, state: str) -> WorkflowHandle:
    """As api/src/learning_api/forward.py does."""
    return await env.client.start_workflow(
        ReviewWorkflow.run,
        Version(version=2, new=1),
        id="review/1f0c/2",
        task_queue=TASK_QUEUE,
        start_signal="record_state",
        start_signal_args=[Review(state)],
    )


def work(env: WorkflowEnvironment) -> Worker:
    # Without a cache it replays everything at each step.
    return Worker(
        env.client, task_queue=TASK_QUEUE, workflows=[ReviewWorkflow], max_cached_workflows=0
    )


@pytest.mark.parametrize("state", ["approved", "returned", "replaced"])
async def test_it_waits_months_for_a_decision(env, state):
    async with work(env):
        handle = await tell(env, "waiting")
        await env.sleep(timedelta(days=100))
        assert (await handle.describe()).status == WorkflowExecutionStatus.RUNNING
        await tell(env, "waiting")  # The same news again changes nothing.
        await tell(env, state)
        assert await handle.result() == Review(state)


async def test_a_decision_from_before_it_started_ends_it_at_once(env):
    async with work(env):
        handle = await tell(env, "approved")
        assert await handle.result() == Review("approved")
