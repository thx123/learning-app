# learning_worker/

* `drafting.py`: has a lesson written and checked by the API's process, then waits for the editor. Temporal stores what goes in and out for years, so read its note before changing that.
* `review.py`: waits until a version of a course is approved or sent back. The same note applies.
* `main.py`: runs the worker.
* `connection.py`: connects to Temporal.
