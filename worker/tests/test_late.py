"""What happens when the worker was down at the moment when something was due.

Temporal's test server can't skip time without a worker, so these call the workflow's steps directly
and set its clock.
"""

from datetime import UTC, datetime, timedelta

import pytest
from temporalio import workflow

from learning_worker.messages import Learner, Progress
from learning_worker.schedule import Card
from learning_worker.workflow import LearnerWorkflow

START = datetime(2027, 1, 1, 12, tzinfo=UTC)


def at(day: int, hour: int = 12) -> datetime:
    return START.replace(hour=hour) + timedelta(days=day)


class Late:
    """A learner's workflow that only does something when this test wakes it."""

    def __init__(self, monkeypatch) -> None:
        self.now = START
        self.sent = []
        monkeypatch.setattr(workflow, "now", lambda: self.now)
        self.workflow = LearnerWorkflow(Learner("ada"))

        async def send(kind, text, now):
            self.sent.append((now, kind, text))

        monkeypatch.setattr(self.workflow, "send", send)

    def tell(self, now, version, days=None, last_active=None, **due):
        self.now = now
        active = last_active or now
        cards = {name: Card(1, time, active) for name, time in due.items()}
        self.workflow.record_progress(Progress(version, active, cards, days or {}))

    async def wake(self, now):
        self.now = now
        await self.workflow.do_what_is_due()


@pytest.fixture
def late(monkeypatch):
    return Late(monkeypatch)


async def test_a_late_reminder_is_the_only_one_that_day(late):
    late.tell(at(0), 2, one=at(1), two=at(2))
    await late.wake(
        at(3, 6)
    )  # The first was planned for day 2 at 8, and the second for day 3 at 8.
    late.tell(at(3, 7), 3, one=at(1), two=at(2), three=at(9))  # An answer doesn't bring it forward.
    await late.wake(at(3, 8))
    await late.wake(at(4, 8))
    assert late.sent == [
        (at(3, 6), "reminder", "Cards to review: 1"),
        (at(4, 8), "reminder", "Cards to review: 1"),
    ]


async def test_a_late_summary_does_not_count_a_day_twice(late):
    days = {"2027-01-01": [1, 0], "2027-01-07": [1, 0], "2027-01-08": [0, 1]}
    late.tell(at(0), 1, one=at(40))
    late.tell(at(7, 11), 3, days, one=at(40))
    await late.wake(at(8))  # A day late.
    late.tell(at(13), 3, days, one=at(40))
    await late.wake(at(14))
    assert [text for _, _, text in late.sent] == [
        "This week: 2 known, 0 missed",
        "This week: 0 known, 1 missed",
    ]
