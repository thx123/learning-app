"""One workflow for each learner. It runs until they leave, which can be years.

It waits for whichever comes first: something the learner does, or the next thing to do for them.
A learner who stops coming gets one nudge. After that it waits with no timer at all, so a learner
who is away for years costs nothing.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

with workflow.unsafe.imports_passed_through():
    from .activities import send_message
    from .messages import Learner, Message, Progress, Review, Status
    from .schedule import Card, after_review, morning_after, reminder_after

AWAY_AFTER = timedelta(days=7)
SUMMARY_EVERY = timedelta(days=7)
KEEP_SENT = 10


@dataclass
class Clock:
    """The learner's time. At speed 1 it is real time; at 86,400 a day passes each second."""

    started_at: datetime
    speed: float

    def at(self, moment: datetime) -> datetime:
        return self.started_at + (moment - self.started_at) * self.speed

    def now(self) -> datetime:
        return self.at(workflow.now())

    def real(self, wait: timedelta) -> timedelta:
        return wait / self.speed


@workflow.defn
class LearnerWorkflow:
    # With init, the state exists before the first signal arrives.
    @workflow.init
    def __init__(self, learner: Learner) -> None:
        self.learner = learner
        learner.started_at = learner.started_at or workflow.now()
        self.clock = Clock(learner.started_at, learner.speed)
        learner.last_active = learner.last_active or self.clock.now()
        if not learner.away:
            learner.next_summary = learner.next_summary or self.clock.now() + SUMMARY_EVERY
        self.changed = False
        self.leaving = False

    @workflow.run
    async def run(self, learner: Learner) -> Status:
        while not self.leaving:
            self.changed = False
            await self.do_what_is_due()
            if self.changed or self.leaving:
                continue
            if self.history_is_long():
                self.learner.runs += 1
                workflow.continue_as_new(self.learner)
            await self.wait()
        return self.status()

    @workflow.signal
    def record_review(self, review: Review) -> None:
        if review.reviewed_at.tzinfo is None:
            workflow.logger.warning("Ignored a review without a time zone")
            return
        learner = self.learner
        now = self.clock.now()
        reviewed_at = min(self.clock.at(review.reviewed_at), now)
        card = learner.cards.get(review.card_id)
        # The same review can arrive twice, or after a newer one.
        if card and reviewed_at <= card.reviewed_at:
            return
        learner.cards[review.card_id] = after_review(card, review.knew_it, reviewed_at)
        learner.last_active = max(learner.last_active, reviewed_at)
        if learner.away and now - learner.last_active < AWAY_AFTER:
            learner.away = False
            # They are here now. Cards that came due while they were away can wait for tomorrow.
            learner.quiet_until = morning_after(now, 1)
            learner.next_summary = now + SUMMARY_EVERY
        if review.knew_it:
            learner.week_known += 1
        else:
            learner.week_missed += 1
        self.changed = True

    @workflow.signal
    def record_progress(self, progress: Progress) -> None:
        learner = self.learner
        if progress.version < learner.version:
            return  # A newer one came first.
        now = self.clock.now()
        cards = {}
        for card_id, card in progress.cards.items():
            due, before = reminder_after(card.due), learner.cards.get(card_id)
            reminded = before is not None and before.reminded and before.due == due
            cards[card_id] = Card(card.step, due, card.reviewed_at, reminded)
        learner.cards = cards
        learner.days = progress.days
        learner.last_active = min(progress.last_active, now)
        # Someone who left long ago doesn't need a nudge because the app only now tells us.
        was_away, learner.away = learner.away, now - learner.last_active >= AWAY_AFTER
        if learner.away:
            learner.next_summary = None
        elif was_away or learner.version == 0:
            # From the last answer, so that it comes before the learner counts as away.
            learner.next_summary = learner.last_active + SUMMARY_EVERY
        # Everything that is due goes into the next morning's reminder, so there is one a day.
        learner.quiet_until = max(learner.quiet_until or now, reminder_after(now))
        learner.version = progress.version
        self.changed = True

    @workflow.signal
    def leave(self) -> None:
        self.leaving = True

    @workflow.query
    def status(self) -> Status:
        learner = self.learner
        until, waiting_for = self.next_event()
        return Status(
            learner_id=learner.learner_id,
            waiting_for="nothing: the learner left" if self.leaving else waiting_for,
            until=until,
            away=learner.away,
            cards=learner.cards,
            sent=learner.sent,
            runs=learner.runs,
        )

    def next_event(self) -> tuple[datetime | None, str]:
        learner = self.learner
        if learner.away:
            return None, "the learner to come back"
        events = [
            (learner.next_summary, "the weekly summary"),
            (learner.last_active + AWAY_AFTER, "a sign of the learner"),
        ]
        due = [card.due for card in learner.cards.values() if not card.reminded]
        if due:
            next_due = max(min(due), learner.quiet_until or min(due))
            events.append((next_due, "the next review to be due"))
        return min(events)

    async def wait(self) -> None:
        until, waiting_for = self.next_event()
        timeout = self.clock.real(max(until - self.clock.now(), timedelta())) if until else None
        try:
            await workflow.wait_condition(
                lambda: self.changed or self.leaving,
                timeout=timeout,
                timeout_summary=f"Waiting for {waiting_for}" if timeout else None,
            )
        except TimeoutError:
            pass  # The wait is over, so there is something to do.

    async def do_what_is_due(self) -> None:
        learner = self.learner
        now = self.clock.now()
        if learner.away:
            return

        # State changes come before each await, because a review can arrive during it.
        if now >= learner.next_summary:
            while learner.next_summary <= now:
                learner.next_summary += SUMMARY_EVERY
            known, missed = self.week(before=learner.next_summary - SUMMARY_EVERY)
            learner.week_known = learner.week_missed = 0
            if known or missed:
                await self.send("summary", f"This week: {known} known, {missed} missed", now)

        if now >= learner.last_active + AWAY_AFTER:
            learner.away = True
            learner.next_summary = None
            learner.week_known = learner.week_missed = 0
            await self.send("nudge", "Your cards are here when you want them", now)
            return

        if learner.quiet_until and now < learner.quiet_until:
            return
        due = [card for card in learner.cards.values() if card.due <= now and not card.reminded]
        if due:
            for card in due:
                card.reminded = True
            if learner.days is not None:
                # One a day, even when this one is late because the worker was down.
                learner.quiet_until = morning_after(now, 1)
            await self.send("reminder", f"Cards to review: {len(due)}", now)

    def week(self, before: datetime) -> tuple[int, int]:
        """What was known and missed: in the 7 whole days before a date, or since the last summary.

        The date is when the summary should go out. A late one must not count a day twice.
        """
        learner = self.learner
        if learner.days is None:
            return learner.week_known, learner.week_missed
        dates = [str(before.date() - timedelta(days)) for days in range(1, 8)]
        week = [learner.days[date] for date in dates if date in learner.days]
        return sum(known for known, _ in week), sum(missed for _, missed in week)

    async def send(self, kind: str, text: str, now: datetime) -> None:
        learner = self.learner
        key = f"{learner.learner_id}/{kind}/{now.date()}"
        try:
            await workflow.execute_activity(
                send_message,
                Message(learner.learner_id, kind, text, key),
                start_to_close_timeout=timedelta(seconds=30),
                # A message that is a day late is no use. The learner's schedule goes on without it.
                schedule_to_close_timeout=timedelta(days=1),
                retry_policy=RetryPolicy(maximum_interval=timedelta(minutes=10)),
                summary=text,
            )
            result = text
        except ActivityError:
            workflow.logger.warning("Gave up on a %s", kind)
            result = f"{text} (not sent)"
        learner.sent = [*learner.sent, f"{now:%Y-%m-%d %H:%M} {kind}: {result}"][-KEEP_SENT:]

    def history_is_long(self) -> bool:
        info = workflow.info()
        return (
            info.is_continue_as_new_suggested()
            or info.get_current_history_length() >= self.learner.history_limit
        )
