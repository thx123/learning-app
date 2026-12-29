"""One workflow for each lesson that AI drafts from a source.

It has the lesson written, checked and, if the checks find something, written once more. Then it
waits for the editor, for as long as it takes. The API's own process does the work, in
api/src/learning_api/draft_worker.py: it has the texts and the AI key. This side only sees ids.
"""

from dataclasses import dataclass
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

WORK_QUEUE = "drafting"
MOST_ATTEMPTS = 2  # Each one is paid for. What is still wrong then is for the editor.

# About 20 minutes in all, for an AI service that is busy or down.
PATIENT = RetryPolicy(
    initial_interval=timedelta(seconds=5),
    backoff_coefficient=3,
    maximum_interval=timedelta(minutes=5),
    maximum_attempts=8,
)


# Temporal stores these, so never rename a field, and give each new one a default.


@dataclass
class Suggestion:
    suggestion_id: str


@dataclass
class Wishes:
    """What the editor wants by now. The latest replaces what came before."""

    rounds: int  # Grows each time the editor asks for another version of the lesson.
    closed: bool  # The editor has added the lesson to the course, or doesn't want it.


@dataclass
class Work:
    suggestion_id: str
    round: int
    attempt: int


@dataclass
class Outcome:
    suggestion_id: str
    round: int
    problem: str  # Empty if the lesson is ready, or a word that the API knows.


@workflow.defn
class DraftingWorkflow:
    @workflow.init
    def __init__(self, suggestion: Suggestion) -> None:
        self.id = suggestion.suggestion_id
        self.wanted = 0
        self.done = 0
        self.closed = False

    @workflow.run
    async def run(self, suggestion: Suggestion) -> None:
        while True:
            await workflow.wait_condition(lambda: self.closed or self.wanted > self.done)
            if self.closed:
                return
            self.done = self.wanted
            problem = await self.draft(self.done)
            # With no limit on tries, because the editor's page waits for this.
            await workflow.execute_activity(
                "finish_round",
                Outcome(self.id, self.done, problem),
                task_queue=WORK_QUEUE,
                start_to_close_timeout=timedelta(seconds=30),
            )

    @workflow.signal
    def record_wishes(self, wishes: Wishes) -> None:
        self.wanted = max(self.wanted, wishes.rounds)
        self.closed = self.closed or wishes.closed

    async def draft(self, round: int) -> str:
        """Answers what went wrong, or nothing."""
        try:
            for attempt in range(1, MOST_ATTEMPTS + 1):
                work = Work(self.id, round, attempt)
                await self.ask("write_lesson", work)
                if self.closed or not await self.ask("check_lesson", work):
                    break
        except ActivityError as error:
            cause = error.cause
            if isinstance(cause, ApplicationError) and cause.non_retryable and cause.type:
                return cause.type
            return "unavailable"
        return ""

    async def ask(self, activity: str, work: Work) -> int:
        """Answers how many problems there are."""
        return await workflow.execute_activity(
            activity,
            work,
            result_type=int,
            task_queue=WORK_QUEUE,
            # Longer than a call to the AI can take, so that no second one starts beside it.
            start_to_close_timeout=timedelta(minutes=10),
            retry_policy=PATIENT,
        )
