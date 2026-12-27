"""What the workflow does to the outside world. These may fail, or run twice."""

from temporalio import activity

from .messages import Message


@activity.defn
async def send_message(message: Message) -> None:
    """Only writes to the worker's log for now. A mail service will go here."""
    activity.logger.info("%s for %s: %s", message.kind, message.learner_id, message.text)
