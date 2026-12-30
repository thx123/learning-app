"""One workflow for each version of a course that is sent for review.

It waits for an editor's decision, for as long as it takes. The API has already saved the decision,
and published the version if it was approved, so that both work while Temporal is down. Here you see
what is waiting, and how each review ended.
"""

from dataclasses import dataclass

from temporalio import workflow

# Temporal stores these, so never rename a field, and give each new one a default.


@dataclass
class Version:
    """What is reviewed. Only counts, because Temporal keeps them."""

    version: int
    new: int = 0  # lessons
    changed: int = 0
    removed: int = 0


@dataclass
class Review:
    # "waiting", "approved" or "returned". Or "replaced", if a newer version was sent before anyone
    # decided, or if a guest's time was over.
    state: str


@workflow.defn
class ReviewWorkflow:
    @workflow.init
    def __init__(self, version: Version) -> None:
        self.review = Review("waiting")

    @workflow.run
    async def run(self, version: Version) -> Review:
        workflow.set_current_details("Waiting for an editor to approve it or send it back")
        await workflow.wait_condition(lambda: self.review.state != "waiting")
        workflow.set_current_details("")
        return self.review

    @workflow.signal
    def record_state(self, review: Review) -> None:
        if self.review.state == "waiting":  # A decision is final.
            self.review = review
