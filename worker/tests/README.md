# worker/tests/

* `test_schedule.py`: when cards come back.
* `test_workflow.py`: learners over weeks and years, on Temporal's test server, which skips the waiting.
* `test_drafting.py`: lessons with and without problems, an AI service that is down, and an editor who takes months.
* `test_late.py`: a worker that was down when something was due. The test server can't skip time without a worker, so this one sets the clock itself.
* `test_replay.py`: replays the runs in [`histories/`](histories/README.md) against the current code.
* `record_history.py`: saves a new run there.
