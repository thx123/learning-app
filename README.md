# Learning App

Learn Python by predicting, fixing and writing code, then see each idea again before you forget it.

The home page opens on an exercise. From there you can go on to Python Lab, where Python runs in your browser. There is nothing to install and no account to create. Progress is saved only in your browser for now.

## A workflow for each learner

Behind the app is a [Temporal](https://docs.temporal.io/) workflow that follows one learner for as long as they stay, which can be years. It isn't connected to the web page yet; for now a command stands in for it.

The workflow waits for whichever comes first: a review by the learner, or the next thing to do for them.

* When cards are due, it sends one reminder for all of them.
* Each week, it sums up what the learner knew and missed.
* After 7 days without a visit, it sends one nudge. Then it waits with no timer at all, so a learner who is away for years costs nothing.

Messages only go to the worker's log so far.

`make demo` shows what that is worth. It starts a workflow, kills and deletes every container while the workflow waits, and starts again from the database's files. The reminder still goes out.

How it copes with years:

| Problem | Answer |
|---|---|
| Servers restart | Temporal keeps each workflow's history and timers in Postgres |
| A history can't grow forever | The workflow moves its state to a fresh run every 10,000 events |
| The code changes while workflows run | Tests replay saved histories against the new code |
| Nobody can wait a year for a test | Temporal's test server skips the waiting: [a year of study](worker/tests/test_workflow.py) takes seconds |
| A message arrives twice, late or out of order | A review counts once, at the time when it happened |

For reminders alone, a table and a scheduled job would do. A workflow earns its place when each learner has several waits, retries and branches, and you want to see exactly what happened.

## Run it

Needs Node 24 or newer, [uv](https://docs.astral.sh/uv/) and Docker.

```bash
make setup
make dev      # the app at http://localhost:3000, and Temporal at http://localhost:8080
make demo     # under a minute, after the first download
```

For the web app alone, `npm ci` and `npm run dev` are enough. `make stop` stops Temporal and keeps its data.

To talk to a workflow while `make dev` runs:

```bash
docker compose exec worker learner review ada slice-stop            # or --missed
docker compose exec worker learner status ada
docker compose exec worker learner leave ada
```

## Check it

```bash
make check                           # lint and types
make test                            # logic and workflows
npx playwright install               # once: the browsers
make test-browser                    # builds the app, then tests it in three browsers and at phone size
APP_URL=https://... make test-browser      # tests a deployed copy
```

## What's where

| Path | What it is |
|---|---|
| [`src/app/`](src/app/README.md) | The pages |
| [`src/lib/`](src/lib/README.md) | Logic without any page in it |
| [`public/`](public/README.md) | Files served as they are, including the copy of Python Lab |
| [`worker/`](worker/README.md) | The Temporal workflow, in Python |
| [`temporal/`](temporal/README.md) | Setup for the local Temporal server that `compose.yaml` starts |
| [`scripts/`](scripts/README.md) | The restart demo, and the command that updates Python Lab |
| [`tests/`](tests/README.md) | Browser tests |
| [`.github/workflows/`](.github/workflows/README.md) | CI |

## Python Lab

[Python Lab](https://github.com/thx123/python-lab) is plain HTML, CSS and JavaScript, and also has its own site. The app serves an unchanged copy at `/python/`, and `public/python/source.json` records which commit it came from.
