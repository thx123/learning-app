# Learning App

A public web app for learning Python with spaced review. Next.js (App Router) and TypeScript, for deployment on Vercel.

* This repo is meant to be **public**. Never add personal details, private notes or keys.
* `public/python/` is a copy of [Python Lab](https://github.com/thx123/python-lab). Never edit it here; update it with `npm run sync-lab`.
* This Next.js version may differ from what you know. Read the guide in `node_modules/next/dist/docs/` before using one of its features.
* Import `src/lib/lab.ts` only in server code. It loads every topic.
* `trailingSlash` in `next.config.ts` keeps the lab's relative links working. `/python/` breaks without it.
* Before you call a change done, run `npm run lint`, `npm run typecheck`, `npm test` and `npm run test:browser`.

## Scope

The app demonstrates [Temporal](https://docs.temporal.io/) workflows that follow a learner for days or years: they wait for the next review, react to what the learner does, and survive restarts. Keep all other infrastructure only as big as what runs on it.

The steps are:

1. Python Lab inside the app, for guests. Progress stays in the browser. (Built.)
2. One learning workflow, run locally: Temporal and Postgres in Docker Compose, a Python worker, and a test that simulates a year.
3. Sign-in, progress in Postgres (Drizzle), and a timeline that shows what each workflow has done and what it is waiting for.
4. Deployment, and a page on how it is built.
5. An AI tutor whose exercises are checked by a second workflow, with evals.

Rules for the workflow:

* The app's tables hold what the learner did. The workflow decides what happens next. Temporal's own database is separate, and the app never reads it.
* Learning must keep working when Temporal is down. The app saves first, and the workflow catches up later.
