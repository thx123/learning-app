"""Runs the worker: python -m learning_worker.main"""

import asyncio
import logging
import signal

from temporalio.worker import Worker

from .activities import send_message
from .connection import connect
from .drafting import DraftingWorkflow
from .messages import TASK_QUEUE
from .workflow import LearnerWorkflow


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(name, stop.set)
    client = await connect("learning-worker")
    async with Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[LearnerWorkflow, DraftingWorkflow],
        activities=[send_message],
    ):
        logging.info("Worker started")
        await stop.wait()


if __name__ == "__main__":
    asyncio.run(main())
