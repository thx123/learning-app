"""Follows learners through weeks and years. Temporal's test server skips the waiting."""

from datetime import timedelta

import pytest

from learning_worker.cli import review
from learning_worker.messages import TASK_QUEUE, Learner, workflow_id
from learning_worker.workflow import LearnerWorkflow


class Visit:
    """A learner, and the passing of time."""

    def __init__(self, env, **options):
        self.env = env
        self.learner = Learner("ada", **options)
        self.handle = env.client.get_workflow_handle_for(LearnerWorkflow.run, workflow_id("ada"))

    async def review(self, card="slices", knew_it=True, at=None):
        at = at or await self.env.get_current_time()
        await review(self.env.client, self.learner, card, knew_it, at)
        return at

    async def days(self, number):
        await self.env.sleep(timedelta(days=number))

    async def status(self):
        return await self.handle.query(LearnerWorkflow.status)


async def test_cards_due_on_one_day_share_a_reminder(env, worker, outbox):
    visit = Visit(env)
    async with worker():
        await visit.review("slices")
        await visit.review("dicts")
        await visit.days(2)
        assert [message.text for message in outbox.messages] == ["Cards to review: 2"]


async def test_a_learner_who_stops_gets_one_nudge_and_then_silence(env, worker, outbox):
    visit = Visit(env)
    async with worker():
        await visit.review()
        await visit.days(10)
        assert outbox.kinds == ["reminder", "summary", "nudge"]
        before = (await visit.handle.describe()).history_length

        await visit.days(3 * 365)
        status = await visit.status()
        assert (status.waiting_for, status.until) == ("the learner to come back", None)
        assert outbox.kinds == ["reminder", "summary", "nudge"]
        assert (await visit.handle.describe()).history_length == before

        await visit.review()
        status = await visit.status()
        assert not status.away
        assert status.cards["slices"].step == 2


async def test_a_learner_who_returns_is_not_reminded_until_the_next_day(env, worker, outbox):
    visit = Visit(env)
    async with worker():
        for day in range(12):
            await visit.review("sets", knew_it=False)
            if day in (0, 1, 4, 11):
                await visit.review("dicts")  # The last time, it is due again after 21 days.
            await visit.days(1)
        await visit.days(100)
        assert (await visit.status()).away
        outbox.messages.clear()

        await visit.review("sets")
        await visit.env.sleep(timedelta(minutes=5))
        assert outbox.messages == []
        await visit.days(2)  # Early in the day, the next day's reminder is over 24 hours away.
        assert [message.text for message in outbox.messages] == ["Cards to review: 2"]


async def test_a_year_of_study(env, worker, outbox):
    visit = Visit(env, history_limit=200)
    async with worker():
        for card in ("slices", "dicts", "sets"):
            await visit.review(card)
        for _ in range(365):
            await visit.days(1)
            status = await visit.status()
            for name, card in status.cards.items():
                if card.due <= await env.get_current_time():
                    await visit.review(name)

        status = await visit.status()
        assert status.runs > 1, "the history was never cut"
        assert all(card.step == 4 for card in status.cards.values())
        assert "reminder" in outbox.kinds and "summary" in outbox.kinds
        assert len({message.key for message in outbox.messages}) == len(outbox.messages)


async def test_the_same_review_counts_once(env, worker):
    visit = Visit(env)
    async with worker():
        at = await visit.review()
        await visit.days(1)
        later = await visit.review()
        await visit.review(at=later)
        await visit.review(knew_it=False, at=at)
        assert (await visit.status()).cards["slices"].step == 2


async def test_reviews_wait_for_a_worker_that_was_down(env, worker):
    visit = Visit(env)
    at = await visit.review()
    async with worker():
        assert (await visit.status()).cards["slices"].reviewed_at == at


async def test_a_message_is_tried_again(env, worker, outbox):
    outbox.failures = 3
    visit = Visit(env)
    async with worker():
        await visit.review()
        await visit.days(2)
        assert outbox.kinds == ["reminder"]


async def test_a_mail_service_that_stays_down_does_not_stop_the_schedule(env, worker, outbox):
    outbox.failures = 10**9
    visit = Visit(env)
    async with worker():
        await visit.review()
        await visit.days(4)
        status = await visit.status()
        assert status.sent[0].endswith("(not sent)")
        await visit.review()
        assert (await visit.status()).cards["slices"].step == 2


async def test_leaving_ends_the_workflow(env, worker):
    visit = Visit(env)
    async with worker():
        await visit.review()
        await visit.handle.signal(LearnerWorkflow.leave)
        assert (await visit.handle.result()).waiting_for == "nothing: the learner left"


# What api/src/learning_api/forward.py sends. Its test_forward.py checks the same shape.
class App:
    def __init__(self, env, now):
        self.env = env
        self.today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        self.handle = env.client.get_workflow_handle_for(LearnerWorkflow.run, workflow_id("ada"))

    def at(self, day, hour=12, minute=0):
        """A time, counted from the start of today. Noon is far from the reminders at 8."""
        return self.today + timedelta(days=day, hours=hour, minutes=minute)

    async def tell(self, version, last_active, days=None, **due):
        cards = {
            name: {"step": 1, "due": at.isoformat(), "reviewed_at": last_active.isoformat()}
            for name, at in due.items()
        }
        await self.env.client.start_workflow(
            "LearnerWorkflow",
            {"learner_id": "ada"},
            id="learner/ada",
            task_queue=TASK_QUEUE,
            start_signal="record_progress",
            start_signal_args=[
                {
                    "version": version,
                    "last_active": last_active.isoformat(),
                    "cards": cards,
                    "days": days or {},
                }
            ],
        )

    async def status(self):
        return await self.handle.query(LearnerWorkflow.status)

    def key(self, kind, day):
        return f"ada/{kind}/{self.at(day).date()}"


@pytest.fixture
async def app(env):
    return App(env, await env.get_current_time())


def reminders(outbox):
    return [
        (message.key, message.text) for message in outbox.messages if message.kind == "reminder"
    ]


async def test_what_the_app_says_is_due_shares_one_morning_reminder(env, worker, outbox, app):
    now = await env.get_current_time()
    async with worker():
        await app.tell(2, now, one=app.at(2), two=app.at(2, 13))
        await env.sleep(timedelta(days=5))
        assert reminders(outbox) == [(app.key("reminder", 3), "Cards to review: 2")]


async def test_a_backlog_gets_one_reminder_the_next_morning(env, worker, outbox, app):
    now = await env.get_current_time()
    async with worker():
        await app.tell(3, now - timedelta(days=2), one=app.at(-1), two=app.at(-1, 13))
        await app.tell(4, now - timedelta(days=1), one=app.at(-1), two=app.at(-1, 13))
        await env.sleep(timedelta(minutes=1))
        early = len(reminders(outbox))  # 0, unless it is just now 8 in the morning.
        await env.sleep(timedelta(days=3))
        assert [text for _, text in reminders(outbox)] == ["Cards to review: 2"]
        assert early == 0 or now.hour == 7


async def test_a_reminder_is_not_repeated_when_another_card_changes(env, worker, outbox, app):
    now = await env.get_current_time()
    async with worker():
        await app.tell(2, now, one=app.at(1), two=app.at(1))
        await env.sleep(timedelta(days=3))
        assert len(reminders(outbox)) == 1
        await app.tell(3, await env.get_current_time(), one=app.at(1), two=app.at(5))
        await env.sleep(timedelta(days=5))
        assert reminders(outbox)[1:] == [(app.key("reminder", 6), "Cards to review: 1")]


async def test_late_and_repeated_progress_changes_nothing(env, worker, outbox, app):
    now = await env.get_current_time()
    async with worker():
        for version in (5, 5, 4):
            await app.tell(version, now, one=app.at(version))
        assert (await app.status()).cards["one"].due == app.at(6, 8)
        await env.sleep(timedelta(days=6, hours=12))
        assert reminders(outbox) == [(app.key("reminder", 6), "Cards to review: 1")]


async def test_someone_who_left_before_the_app_was_connected_is_left_alone(
    env, worker, outbox, app
):
    now = await env.get_current_time()
    async with worker():
        await app.tell(1, now - timedelta(days=30), one=app.at(-29))
        await env.sleep(timedelta(days=30))
        assert (await app.status()).away
        assert outbox.messages == []

        await app.tell(2, await env.get_current_time(), one=app.at(33))
        assert not (await app.status()).away
        await env.sleep(timedelta(days=5))
        assert reminders(outbox) == [(app.key("reminder", 34), "Cards to review: 1")]


async def test_the_weekly_summary_counts_whole_days(env, worker, outbox, app):
    now = await env.get_current_time()
    days = {str(app.at(day).date()): counts for day, counts in ((-1, [9, 9]), (0, [2, 1]))}
    async with worker():
        await app.tell(21, now, days, one=app.at(20))
        await env.sleep(timedelta(days=6))
        days[str(app.at(6).date())] = [3, 0]
        await app.tell(24, await env.get_current_time(), days, one=app.at(20))
        await env.sleep(timedelta(days=2))
        summaries = [message.text for message in outbox.messages if message.kind == "summary"]
        assert summaries == ["This week: 5 known, 1 missed"]


async def test_one_answer_gets_a_summary_before_the_nudge(env, worker, outbox, app):
    now = await env.get_current_time() - timedelta(seconds=5)  # It took a moment to arrive.
    async with worker():
        await app.tell(1, now, {str(now.date()): [1, 0]}, one=app.at(1))
        await env.sleep(timedelta(days=10))
        assert outbox.kinds == ["reminder", "summary", "nudge"]
