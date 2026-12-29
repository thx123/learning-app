# learning_worker/

* `workflow.py`: what happens to a learner over time.
* `drafting.py`: has a lesson written and checked by the API's process, then waits for the editor.
* `schedule.py`: when a card comes back. Plain functions, with the same rule as Python Lab, and when its reminder goes out. The app sends its own dates.
* `messages.py`: what goes into and out of the workflow. Temporal stores these for years, so read its note before changing them.
* `activities.py`: sending messages. For now they only go to the log.
* `main.py`: runs the worker.
* `cli.py`: the `learner` command, which tries a workflow without the web app.
* `connection.py`: connects to Temporal.
