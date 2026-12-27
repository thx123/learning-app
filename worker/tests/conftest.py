from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from learning_worker.messages import TASK_QUEUE, Message
from learning_worker.workflow import LearnerWorkflow


class Outbox:
    """Stands in for the mail service, and records what it was asked to send."""

    def __init__(self) -> None:
        self.messages: list[Message] = []
        self.failures = 0

    @activity.defn(name="send_message")
    async def send_message(self, message: Message) -> None:
        if self.failures:
            self.failures -= 1
            raise RuntimeError("The mail service is down")
        self.messages.append(message)

    @property
    def kinds(self) -> list[str]:
        return [message.kind for message in self.messages]


@pytest.fixture
def outbox() -> Outbox:
    return Outbox()


@pytest.fixture
async def env() -> AsyncIterator[WorkflowEnvironment]:
    """A Temporal server that skips ahead whenever everything is waiting."""
    async with await WorkflowEnvironment.start_time_skipping() as env:
        yield env


@pytest.fixture
def worker(env: WorkflowEnvironment, outbox: Outbox):
    @asynccontextmanager
    async def start() -> AsyncIterator[None]:
        async with Worker(
            env.client,
            task_queue=TASK_QUEUE,
            workflows=[LearnerWorkflow],
            activities=[outbox.send_message],
            # Replays the whole history for every step, so that anything unsafe to replay fails.
            max_cached_workflows=0,
        ):
            yield

    return start
