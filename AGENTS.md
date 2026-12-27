# Learning App

A public web app for learning Python with spaced review. Next.js (App Router) and TypeScript, for deployment on Vercel, with Temporal workflows in Python (`worker/`).

* This repo is meant to be **public**. Never add personal details, private notes or keys.
* `public/python/` is a copy of [Python Lab](https://github.com/thx123/python-lab). Never edit it here; update it with `npm run sync-lab`.
* This Next.js version may differ from what you know. Read the guide in `node_modules/next/dist/docs/` before using one of its features.
* Import `src/lib/lab.ts` only in server code. It loads every topic.
* `trailingSlash` in `next.config.ts` keeps the lab's relative links working. `/python/` breaks without it.
* Before you call a change done, run `make check`, `make test` and `make test-browser`. After a change to `worker/`, `temporal/` or `compose.yaml`, run `make demo` too.

## Build tools

* npm builds the web app and uv builds the worker, each with its own lock file. The root `Makefile` is the shared way in.
* No Bazel for now. Reconsider it if TypeScript and Python start sharing generated code (such as Protobuf), a third language is added, or CI regularly takes more than about 10 minutes.
* Keep each part self-contained: no imports between `worker/` and the web app.

## Scope

The app demonstrates [Temporal](https://docs.temporal.io/) workflows that follow a learner for days or years: they wait for the next review, react to what the learner does, and survive restarts. Keep all other infrastructure only as big as what runs on it.

The steps are:

1. Python Lab inside the app, for guests. Progress stays in the browser. (Built.)
2. One learning workflow, run locally: Temporal and Postgres in Docker Compose, a Python worker, and a test that simulates a year. (Built.)
3. Sign-in, progress in Postgres (Drizzle), and a timeline that shows what each workflow has done and what it is waiting for.
4. Deployment, and a page on how it is built.
5. An AI tutor whose exercises are checked by a second workflow, with evals.

Rules for the workflow:

* The app's tables hold what the learner did. The workflow decides what happens next. Temporal's own database is separate, and the app never reads it.
* Learning must keep working when Temporal is down. The app saves first, and the workflow catches up later.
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
