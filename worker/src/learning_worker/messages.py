"""What goes into and out of the workflow.

Temporal stores these for years, so never rename a field, and give each new one a default.
"""

from dataclasses import dataclass, field
from datetime import datetime

from .schedule import Card

TASK_QUEUE = "learning"


def workflow_id(learner_id: str) -> str:
    return f"learner/{learner_id}"


@dataclass
class Review:
    card_id: str
    knew_it: bool
    reviewed_at: datetime


@dataclass
class Progress:
    """Where a learner stands, from the app. It replaces what the workflow knew.

    The app works out what is due, so that a reminder never disagrees with its review page.
    """

    version: int  # Grows with every answer.
    last_active: datetime
    cards: dict[str, Card]
    days: dict[str, list[int]]  # [known, missed] on each of the last days, such as "2026-12-31"


@dataclass
class Message:
    learner_id: str
    kind: str  # "reminder", "nudge" or "summary"
    text: str
    # The same if the activity runs twice, so that a mail service can drop the second one.
    key: str


@dataclass
class Learner:
    """Everything the workflow remembers. It moves to a fresh run whole, so it must stay small."""

    learner_id: str
    # How fast the learner's days pass. Demos use more than 1; see Clock in workflow.py.
    speed: float = 1
    # Start a fresh run after this many events. Temporal stops a run at 51,200.
    history_limit: int = 10_000
    started_at: datetime | None = None
    last_active: datetime | None = None
    away: bool = False
    quiet_until: datetime | None = None  # no reminders before this
    cards: dict[str, Card] = field(default_factory=dict)
    next_summary: datetime | None = None
    week_known: int = 0
    week_missed: int = 0
    sent: list[str] = field(default_factory=list)  # the latest messages, oldest first
    runs: int = 1
    # From the latest Progress. A learner who only uses the `learner` command has none.
    version: int = 0
    days: dict[str, list[int]] | None = None


@dataclass
class Status:
    learner_id: str
    waiting_for: str
    until: datetime | None  # None means as long as it takes
    away: bool
    cards: dict[str, Card]
    sent: list[str]
    runs: int
