"""Workflows that are already running must survive every change to the code.

A worker that picks one up runs the new code against the old history, and gets stuck if the steps
differ. These tests do the same with saved histories. If one fails, don't record it again: put the
change behind workflow.patched(), so that old runs keep their old steps.
"""

from pathlib import Path

import pytest
from temporalio.client import WorkflowHistory
from temporalio.worker import Replayer

from learning_worker.drafting import DraftingWorkflow
from learning_worker.messages import workflow_id
from learning_worker.workflow import LearnerWorkflow

histories = sorted((Path(__file__).parent / "histories").glob("*.json"))


def test_there_are_histories():
    assert histories


@pytest.mark.parametrize("path", histories, ids=lambda path: path.stem)
async def test_old_runs_still_replay(path):
    history = WorkflowHistory.from_json(workflow_id("ada"), path.read_text())
    await Replayer(workflows=[LearnerWorkflow, DraftingWorkflow]).replay_workflow(history)
