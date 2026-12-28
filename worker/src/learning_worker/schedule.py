"""When each review card comes back. The same rule as Python Lab's src/schedule.js.

Plain functions without a clock, so that the workflow can call them safely when it replays.
"""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, time, timedelta

INTERVALS = (1, 3, 7, 21)  # days
REMINDER_TIME = time(8)  # UTC, until learners can choose a time zone


@dataclass
class Card:
    step: int  # how many times in a row it was known, up to 4; 0 means that it was missed
    due: datetime
    reviewed_at: datetime
    reminded: bool = False


def morning_after(moment: datetime, days: int) -> datetime:
    """Cards due on the same day share one time, so that they share one reminder."""
    return datetime.combine(moment.date() + timedelta(days), REMINDER_TIME, moment.tzinfo)


def reminder_after(due: datetime) -> datetime:
    """The first reminder time when this is due. All that came due since the last one shares it."""
    due = due.astimezone(UTC)
    today = morning_after(due, 0)
    return today if due <= today else morning_after(due, 1)


def after_review(card: Card | None, knew_it: bool, reviewed_at: datetime) -> Card:
    if not knew_it:
        return Card(0, morning_after(reviewed_at, 1), reviewed_at)
    # Knowing a card before its day proves little, so its date stays the same.
    if card and card.step > 0 and card.due.date() > reviewed_at.date():
        return replace(card, reviewed_at=reviewed_at)
    step = min((card.step if card else 0) + 1, len(INTERVALS))
    return Card(step, morning_after(reviewed_at, INTERVALS[step - 1]), reviewed_at)
