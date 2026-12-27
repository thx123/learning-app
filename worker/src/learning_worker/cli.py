"""Stands in for the web app until it is connected: learner review | status | leave"""

import argparse
import asyncio
from datetime import UTC, datetime

from temporalio.client import Client

from .connection import connect
from .messages import TASK_QUEUE, Learner, Review, Status, workflow_id
from .workflow import LearnerWorkflow


async def review(
    client: Client, learner: Learner, card_id: str, knew_it: bool, at: datetime
) -> None:
    """Tells the learner's workflow about a review, and starts the workflow if there is none."""
    await client.start_workflow(
        LearnerWorkflow.run,
        learner,
        id=workflow_id(learner.learner_id),
        task_queue=TASK_QUEUE,
        start_signal="record_review",
        start_signal_args=[Review(card_id, knew_it, at)],
    )


def describe(status: Status) -> str:
    until = f"{status.until:%Y-%m-%d %H:%M}" if status.until else "as long as it takes"
    return "\n".join(
        [
            f"Waiting for      {status.waiting_for}",
            f"Until            {until}",
            f"Runs so far      {status.runs}",
            *(
                f"Card             {card_id}: step {card.step}, due {card.due:%Y-%m-%d}"
                for card_id, card in status.cards.items()
            ),
            *(f"Sent             {message}" for message in status.sent),
        ]
    )


async def run(options: argparse.Namespace) -> None:
    client = await connect("learner-cli")
    handle = client.get_workflow_handle_for(LearnerWorkflow.run, workflow_id(options.learner))
    match options.command:
        case "review":
            learner = Learner(options.learner, speed=86_400 / options.day_seconds)
            await review(client, learner, options.card, not options.missed, datetime.now(UTC))
            print(f"Recorded a review of {options.card}")
        case "status":
            print(describe(await handle.query(LearnerWorkflow.status)))
        case "leave":
            await handle.signal(LearnerWorkflow.leave)
            await handle.result()
            print("The workflow has ended")


def main() -> None:
    parser = argparse.ArgumentParser(prog="learner")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in [
        ("review", "record a review, and start the workflow if needed"),
        ("status", "show what the workflow is waiting for"),
        ("leave", "end the workflow"),
    ]:
        command = commands.add_parser(name, help=text)
        command.add_argument("learner")
        if name == "review":
            command.add_argument("card")
            command.add_argument("--missed", action="store_true")
            command.add_argument(
                "--day-seconds",
                type=float,
                default=86_400,
                help="how long a day lasts; only counts when the workflow starts",
            )
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
