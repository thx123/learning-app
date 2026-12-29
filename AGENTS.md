# Learning App

A public web app for learning Python and AI skills for work. Next.js (App Router) and TypeScript for the pages, FastAPI (`api/`) for accounts, courses and answers, and Temporal workflows in Python (`worker/`).

* This repo is meant to be **public**. Never add personal details, private notes or keys. `scripts/check-private.sh` looks for them, before each commit and in CI. Use invented people and organizations and `example.com` in tests and examples, and never commit a database dump or a real learner's words.
* `public/python/` is a copy of [Python Lab](https://github.com/thx123/python-lab). Never edit it here; update it with `npm run sync-lab`.
* This Next.js version may differ from what you know. Read the guide in `node_modules/next/dist/docs/` before using one of its features.
* Import `src/lib/lab.ts` only in server code. It loads every topic.
* `trailingSlash` in `next.config.ts` keeps the lab's relative links working. `/python/` breaks without it.
* Before you call a change done, run `make check` and `make test`. After a change to the API's routes or shapes, run `make types`. After a change to `worker/`, `temporal/` or `compose.yaml`, run `make demo-crash` too. After a change to `worker/` or `forward.py`, run `scripts/check-reminders.sh` and `scripts/check-drafting.sh`. Keep the `Makefile` short: a new check belongs in `check` or `test`, not in a target of its own.

## Build tools

* npm builds the web app, and uv builds the API and the worker, each with its own lock file. The root `Makefile` is the shared way in.
* No Bazel for now. The one generated file, `src/lib/api-types.ts`, comes from the API's OpenAPI description. Reconsider it if generated code spreads, a third language is added, or CI regularly takes more than about 10 minutes.
* Keep each part self-contained: no imports between `api/`, `worker/` and the web app.

## Scope

The app demonstrates [Temporal](https://docs.temporal.io/) workflows that follow a learner for days or years: they wait for the next review, react to what the learner does, and survive restarts. Keep all other infrastructure only as big as what runs on it.

The steps are:

1. Python Lab inside the app, for guests. Progress stays in the browser. (Built.)
2. One learning workflow, run locally: Temporal and Postgres in Docker Compose, a Python worker, and a test that simulates a year. (Built.)
3. Accounts, and the course "AI skills for work" with multiple-choice exercises: FastAPI with its own Postgres database. (Built.)
4. Mastery for each lesson, and what to do next: a review or a lesson. (Built.)
5. The learner workflow connected to the course, so that it knows when reviews are due. (Built. Messages only go to the log.)
6. A timeline that shows what each workflow has done and what it is waiting for.
7. Deployment, and a page on how it is built.
8. A course studio: editors write a course in the app, preview it, and publish a version once it is approved. (Built.)
9. A second workflow that drafts a lesson from a source with AI, checks it, and waits for an editor. (Built, with prepared answers. It has not run with a real AI service yet, and has no evals.)
10. What learners miss, shown to editors, with a suggested fix.
11. Private links that let people try the studio as guests. (Built. It only runs locally.)
12. Subscriptions: a learner follows a course, and the workflow paces it and tells them about new lessons.

"Where it stands" in `README.md` says what isn't proven yet, what comes next and in which order, and what is left out on purpose. Update it with each step.

Rules for the API:

* Only the web server calls it. The browser talks to Next.js, which keeps the sign-in token in a cookie that scripts can't read.
* It owns the app's tables. Change them only with a migration in `api/migrations/`.
* `attempts` is a record of what happened: add rows, never change them. Mastery and what is due are worked out from it on each request, in `mastery.py`, and never saved.
* Never send the right answer to the browser before the learner has answered.
* Courses come from two places. The ones in `api/src/learning_api/content/` are reviewed in pull requests, and the database only has a copy. The ones from the studio live in the database: `studio.py` publishes a version only after an editor approves it. A version's content never changes.
* Never reuse the id of a removed exercise. In the studio, the API makes the ids and never trusts one from the browser.
* Treat what an editor or AI writes as untrusted: it is text and data, never HTML or code that the app runs. Every route in `studio.py` needs an editor.
* AI only suggests. What it writes reaches a course when an editor adds it, and learners when an editor approves a version. Each sentence keeps the source passage it quotes, and `drafting.py` checks it.
* Every AI call goes through `ai.py`, which counts the most it can cost before making it. Only the drafter gets the key. Without one, answers come from `samples/`, and the pages say so. Never show prepared answers as live ones.
* A guest from a demo link is a user with a `space_id`, and sees only the drafts and courses of that space. Whatever reads or changes a course goes through `can_see` in `courses.py` or `find_draft` in `studio.py`. Published courses of a space must never show up for anyone else. A new table with a guest's data needs a line in `remove` in `demo.py`.
* A guest's answers follow a clock that may be ahead (`Space.ahead`). Read them through `memories_of` in `courses.py`, which turns their times into real ones. Sign-ins and the end of a space always use the real time.
* Before the app is deployed with accounts (without `DEMO_ONLY`), sign-in needs a limit on attempts, a way to confirm an email and a way to reset a password.

Rules for the workflow:

* The app's tables hold what the learner did. The workflow decides what happens next. Temporal's own database is separate, and the app never reads it.
* Learning must keep working when Temporal is down. The app saves first, in the answer and `outbox` together, and `forward.py` catches up later.
* The app sends the learner's whole progress with a version, never single answers. It says when an exercise is due (`mastery.py`). The workflow only decides when to send something about it.
* Temporal keeps what it gets for years. Send ids, results and times, never an email address, a learner's words or an editor's source. That includes errors, whose text can quote them.
* Workflows that are already running must survive every change to the code. `worker/tests/test_replay.py` checks this. If it fails, put the change behind `workflow.patched()`; never replace the saved history.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
