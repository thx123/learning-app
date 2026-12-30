# worker/tests/

* `test_drafting.py`: lessons with and without problems, an AI service that is down, and an editor who takes months. Temporal's test server skips the waiting.
* `test_replay.py`: replays the runs in [`histories/`](histories/README.md) against the current code.
* `record_history.py`: saves a new run there.
