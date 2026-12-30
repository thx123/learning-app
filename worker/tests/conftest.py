from collections.abc import AsyncIterator

import pytest
from temporalio.testing import WorkflowEnvironment


@pytest.fixture
async def env() -> AsyncIterator[WorkflowEnvironment]:
    """A Temporal server that skips ahead whenever everything is waiting."""
    async with await WorkflowEnvironment.start_time_skipping() as env:
        yield env
