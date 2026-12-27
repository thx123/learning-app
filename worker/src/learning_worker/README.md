# learning_worker/

* `workflow.py`: what happens to a learner over time.
* `schedule.py`: when a card comes back. Plain functions, with the same rule as Python Lab.
* `messages.py`: what goes into and out of the workflow. Temporal stores these for years, so read its note before changing them.
* `activities.py`: sending messages. For now they only go to the log.
* `main.py`: runs the worker.
* `cli.py`: the `learner` command, which stands in for the web app.
* `connection.py`: connects to Temporal.
