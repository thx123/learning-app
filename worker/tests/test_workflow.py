"""Follows learners through weeks and years. Temporal's test server skips the waiting."""

from datetime import timedelta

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


async def test_the_app_says_when_an_exercise_is_due(env, worker, outbox):
    # What api/src/learning_api/forward.py sends. Its test_forward.py checks the same shape.
    now = await env.get_current_time()
    minute = timedelta(minutes=1)
    async with worker():
        for index, exercise in enumerate(("one", "two")):
            review = {
                "card_id": exercise,
                "knew_it": True,
                "reviewed_at": (now + index * minute).isoformat(),
                "step": 2,
                "due": (now + timedelta(days=3) + index * minute).isoformat(),
            }
            handle = await env.client.start_workflow(
                "LearnerWorkflow",
                {"learner_id": "ada"},
                id="learner/ada",
                task_queue=TASK_QUEUE,
                start_signal="record_review",
                start_signal_args=[review],
            )
        await env.sleep(timedelta(days=2, hours=23))
        assert outbox.messages == []
        await env.sleep(timedelta(days=1, hours=2))
        assert [message.text for message in outbox.messages] == ["Cards to review: 2"]
        status = await handle.query(LearnerWorkflow.status)
        assert status.cards["one"].step == 2
