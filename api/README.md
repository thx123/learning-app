# api/

Accounts, courses and answers. [FastAPI](https://fastapi.tiangolo.com/) with SQLAlchemy and Postgres, managed with [uv](https://docs.astral.sh/uv/).

* [`src/learning_api/`](src/learning_api/README.md): the code and the courses.
* [`migrations/`](migrations/README.md): every change to the tables.
* [`tests/`](tests/README.md): `uv run pytest`, once Postgres runs. `make test` in the top folder starts it.
* [`src/learning_api/forward.py`](src/learning_api/forward.py): runs beside the API and tells the learners' workflows about answers.
* `start.sh`: updates the tables and courses, then serves the API. Docker and the browser tests use it.
* `create-databases.sh`: makes the app's databases for `compose.yaml`.
* `openapi.json`: the API's description. `make types` writes it.

`DATABASE_URL` says which database to use. The default is the one `compose.yaml` starts. While it runs, http://localhost:8000/docs lists every route.

## Change a lesson

Edit its file in `src/learning_api/content/`, then run `docker compose up --detach --build api`. A mistake such as two right answers stops the start and names the exercise.
