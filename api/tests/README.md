# tests/

They need Postgres, which `make test-api` starts. They empty the database, so they refuse any whose name doesn't end in `_test`.

* `test_accounts.py`: signing up, in and out.
* `test_courses.py`: reading lessons, answering and progress.
* `test_project.py`: migrations, `openapi.json` and lesson files that must agree with the code.
