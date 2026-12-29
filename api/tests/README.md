# tests/

They need Postgres, which `make test-api` starts. They empty the database, so they refuse any whose name doesn't end in `_test`.

* `test_accounts.py`: signing up, in and out.
* `test_courses.py`: reading lessons, answering and progress.
* `test_forward.py`: what the workflow is told, and what happens while Temporal is down.
* `test_studio.py`: writing, reviewing and publishing a course.
* `test_mastery.py`: the waits between reviews, and what counts as mastered.
* `move_back.py`: not a test. The browser tests use it to move answers into the past.
* `test_project.py`: migrations, `openapi.json` and lesson files that must agree with the code.
