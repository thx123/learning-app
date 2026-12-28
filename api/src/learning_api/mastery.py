"""How well a learner remembers each exercise, worked out from their answers.

Nothing here is saved, so a better rule applies to everyone's old answers at once. The waits are the
same as Python Lab's.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

INTERVALS = (1, 3, 7, 21)  # days
# An answer late in the evening can be reviewed the next afternoon, whatever the time zone.
EARLY = timedelta(hours=8)
MASTERED = 3  # right answers in a row, each when the exercise was due


@dataclass(frozen=True)
class Memory:
    step: int  # right answers in a row that counted, up to 4; 0 means that it was missed
    due: datetime
    solved: bool  # was ever right


def after_answer(memory: Memory | None, right: bool, at: datetime) -> Memory:
    solved = right or (memory is not None and memory.solved)
    if not right:
        return Memory(0, wait(at, INTERVALS[0]), solved)
    # A right answer before it is due proves little, above all just after the reason was shown. So
    # it can finish a lesson, but the step and the date stay the same.
    if memory and at < memory.due:
        return replace(memory, solved=True)
    step = min((memory.step if memory else 0) + 1, len(INTERVALS))
    return Memory(step, wait(at, INTERVALS[step - 1]), solved)


def wait(at: datetime, days: int) -> datetime:
    return at + timedelta(days) - EARLY


def remember(answers: Iterable[tuple[str, bool, datetime]]) -> dict[str, Memory]:
    """Takes (exercise, right, time), oldest first."""
    memories: dict[str, Memory] = {}
    for exercise, right, at in answers:
        memories[exercise] = after_answer(memories.get(exercise), right, at)
    return memories


def mastery(memories: list[Memory | None]) -> float:
    """From 0 to 1, for the exercises of one lesson. None is one that was never answered."""
    steps = sum(min(memory.step, MASTERED) for memory in memories if memory)
    return steps / (MASTERED * len(memories))
