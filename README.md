# Learning App

Practice Python, and learn how to use AI at work.

* **Python Lab** runs Python in your browser and brings each idea back before you forget it.
* **AI skills for work** is a course of six short lessons on when to use AI, how to tell it what you need, and how to catch its mistakes.
* **The studio** is where editors write courses. AI can draft a lesson from an expert's notes, and every sentence shows its source.

This is a prototype. The full app isn't hosted anywhere yet, so you run it on your own computer.

## Try it

### In your browser, with nothing to install

Open [Python Lab](https://thx123.github.io/python-lab/). There is no account, and your progress stays in your browser.

### The whole app, on your computer

You need [Git](https://git-scm.com/downloads), [`make`](https://www.gnu.org/software/make/), [Node 24 or newer](https://nodejs.org/) and [Docker](https://docs.docker.com/get-started/get-docker/). Docker has to be running. You don't need an AI key.

To get Git and `make` together:

* **Mac:** run `xcode-select --install`.
* **Ubuntu or Debian:** run `sudo apt install git make`.
* **Windows:** install [WSL](https://learn.microsoft.com/windows/wsl/install), then follow the Ubuntu step inside it.

**1. Get the code and start it.**

```bash
git clone https://github.com/thx123/learning-app
cd learning-app
make dev
```

The first start takes longer, because it downloads what it needs. `npm` may print warnings about ESLint and `fsevents`. You can ignore them. Then it prints two links:

```
When it says Ready below, open:

  Try the app         http://localhost:3000/try/...
  See the workflows   http://localhost:8080 (Temporal)
                      One starts when AI drafts a lesson, or you choose Review changes.
```

**2. Open the first link, and press Start.** There is no account to create. **Try the studio** on the home page, http://localhost:3000, leads there too.

**3. Turn an expert's notes into a lesson.** You are now in a sample course, "Open source at work".

1. Choose **Draft a lesson with AI**, then **Draft a lesson**. The notes are already filled in.
2. See what the checks found. Then choose **See it in Temporal**: a workflow ran these steps, and now waits for your decision. Read its **Timeline** from the bottom up, and click a step to see its input and result.
3. Back in the app, choose what to keep, then **Add to the course**. The workflow ends.
4. The course's page says what you added. Choose **Review changes**, look at what changed, then **Approve and publish**. Usually another person does that, but in this demo you do it yourself. A second workflow waits for this decision, and the page links to it.
5. Choose **Try the new lesson** and answer its questions, as a learner would. Each question only has to be solved once.

What AI writes here was prepared in advance, so nothing is sent to an AI service. The app's own checks are real. To use your own notes, see [Drafting with AI](#drafting-with-ai).

**4. Crash it.** In a second terminal, in the same folder:

```bash
make demo-crash
```

It asks AI for a lesson and sends a course for review, like you just did, and deletes every container while both workflows wait. Then it starts them again. The lesson still comes, and the review still ends. It takes about a minute, and prints links to watch them.

**5. Look around.**

| Open | To see |
|---|---|
| http://localhost:3000/courses/ | The courses, including "AI skills for work" |
| http://localhost:3000/python/ | Python Lab |
| http://localhost:8080 | Every lesson from AI and every review, as a workflow in Temporal. The **Timeline** of each one says what it did |
| http://localhost:8000/docs | The API |

**To stop**, press Ctrl+C in the first terminal, then run `make stop`. Your data is kept for next time. To delete it and start again from nothing, run `make reset`. It asks first.

### If something goes wrong

| What you see | What to do |
|---|---|
| `Cannot connect to the Docker daemon` | Start Docker, then run `make dev` again |
| `port is already allocated` | Another program uses port 5433, 7233, 8000 or 8080. Stop it, then run `make dev` again |
| The app opens on another port than 3000 | Something else uses 3000. Stop it and run `make dev` again, because demo links point to 3000 |
| The link leads to what you made before | Choose **Start over with a new course** on its page |
| You lost the link, or it has ended | Press Ctrl+C and run `make dev` again. It prints a new one |

## The courses

Anyone can read the lessons of "AI skills for work". With an account you can answer the exercises. The app keeps what you solved, says which lesson comes next, and congratulates you when you finish. Each question only has to be solved once.

## The studio

Editors write courses in the app at `/studio/`. Each lesson has a page of its own, next to a preview that works like the real lesson, and the course's page says what learners don't see yet. **Review changes** makes a numbered version that never changes. Another look shows what differs from the last approved version, and approving it publishes exactly that version. A small edit keeps what learners have solved. A question that now asks something else starts again.

A demo link opens the studio without an account. To use it with one, [create an account](http://localhost:3000/sign-up/), then make it an editor:

```bash
docker compose exec api python -m learning_api.editors add you@example.com
```

### Drafting with AI

An editor can also paste something that an expert wrote and say who it is for. AI then drafts one lesson from it, and every sentence shows the passage behind it.

1. AI writes the lesson, quoting the source for each fact.
2. The app checks that each quote is really in the source, and looks for weak questions, such as one whose right answer is the longest. AI then checks separately whether each quote says what its sentence says.
3. If something is wrong, AI gets one chance to fix it. What is still wrong is shown to the editor, and left out unless they decide otherwise.
4. The editor chooses what to keep, or asks for a change. Nothing reaches learners without the usual review.

Without a key, this works with one example, and nothing goes to an AI service. Claude wrote the example's answers in advance, with a few mistakes on purpose, so that the checks have something to find. For any other source, make the two files that `.env.example` describes: `.env` turns Gemini on, and `.env.drafter` holds the key, which only the drafting process gets. Each call counts against a monthly limit before it is made, and the app stops at that limit. The code for Gemini follows its documentation, and is only tested against a stand-in so far.

### Letting people try it

A private link lets people try the studio without an account:

```bash
docker compose exec api python -m learning_api.demo add "Harbor Lane" --days 30 --guests 50
docker compose exec api python -m learning_api.demo list
docker compose exec api python -m learning_api.demo stop "Harbor Lane"
```

`add` prints the link once, because the app only keeps a hash of it. Each person who starts gets a space of their own with a short course in it. Nobody else sees what they make, and it is deleted after 7 days. A guest can make 5 courses and ask for 10 lessons from AI. Of those, a real AI service answers 3 requests, and prepared answers can be used for the rest.

The same link also lets a guest start over with a new course, which takes another of its places.

The link only opens where the app runs, so for now that is this computer. For a copy that others can reach, set `APP_URL` to its address, so that `add` prints the right link, and `DEMO_ONLY=1`, which turns off accounts and leaves the links as the only way in. With a link in `DEMO_LINK`, the web app also offers it to everyone on the home page, as `make dev` does. `compose.yaml` itself is for development, and isn't safe on the internet.

## How it fits together

```
Browser ──► Next.js ──► FastAPI ──► Postgres
                                      │
                                  forwarder ──► Temporal and its worker (separate database)
```

The browser never calls the API itself. Next.js does, with a sign-in token that scripts in the page can't read. The web app's types are made from the API's own description, so the two can't drift apart unnoticed.

## The workflows

Behind the studio are two kinds of [Temporal](https://docs.temporal.io/) workflow.

* **Each lesson that AI drafts** has one. It has the lesson written and checked, tries again while the AI service is busy, and then waits for the editor for as long as it takes. It ends once the editor has added or discarded the lesson.
* **Each version that is sent for review** has one, however its lessons were written. It waits until an editor approves the version or sends it back, and ends with what was decided.

Writing a lesson by hand needs no workflow until you choose **Review changes**.

The studio never depends on Temporal. The API saves each request and decision, and publishes an approved version at once. A small process, the forwarder, then tells the workflow. It keeps trying while Temporal is down. Temporal only gets ids, counts and states, never the source or the lesson.

`make demo-crash` shows what that is worth. It deletes every container while both kinds wait, and starts again from the database's files. They go on where they were.

| Problem | Answer |
|---|---|
| Servers restart | Temporal keeps each workflow's history and timers in Postgres |
| The code changes while workflows run | Tests replay saved histories against the new code |
| Nobody can wait months for a test | Temporal's test server skips the waiting: [an editor who takes 100 days](worker/tests/test_drafting.py) takes seconds |
| A message arrives twice or late | Each one holds all that the workflow should know by now |

## Where it stands

As of 29 December 2026, all of this works on one computer. Nothing is hosted.

| Built | Pull requests |
|---|---|
| Accounts, and the course "AI skills for work" | up to #7 |
| The studio: drafts, preview, versions, review and publishing | #8 |
| AI drafts a lesson from a source, with checks and an editor's choice | #9 |
| Private demo links, with a space for each guest | #10 |

Not proven yet:

* The code for Gemini has never run against the real service, and nothing measures how good a real AI's lessons are.
* Nobody independent has reviewed how guests are kept apart.

What's next, in this order:

1. **Try a real AI.** Make the two files that `.env.example` describes, set a spending cap at Google, and draft a few lessons from different sources. Then add a small set of sources with known mistakes, to measure the checks.
2. **Host it, so that a demo link can be sent to someone.** Decide where. It needs a build of the web app for production, real passwords for Postgres and Temporal, HTTPS, backups, and only the web app reachable from outside. Set `DEMO_ONLY=1` and `APP_URL`. Get the review of guest spaces first.
3. **Subscriptions.** A learner follows a course, and hears about new lessons.
4. **Feedback for editors.** Show what learners miss, with a suggested fix. Simulated learners can fill it for a demo.

Left out on purpose, to keep the prototype small: reviews that come back after some days (Python Lab has them), video, payments, a marketplace, sign-up for authors, a desktop app, and running Python in studio lessons.

## Work on it

To change the code or run the tests, you also need [uv](https://docs.astral.sh/uv/).

| Command | What it does |
|---|---|
| `make dev` | Starts the app, and makes a link to try it. Installs what is missing first |
| `make stop` | Stops everything in Docker, and keeps the data |
| `make reset` | Asks first, then deletes every account, studio course, answer and workflow |
| `make demo-crash` | Crashes everything, and shows a workflow carrying on |
| `make check` | Looks for mistakes, personal details and keys |
| `make test` | Runs every test, also in three browsers and at phone size. About 3 minutes |
| `make types` | Makes the web app's types again, after a change to the API |

For Python Lab alone, `npm ci` and `npm run dev` are enough.

A new computer starts with an empty database, so accounts, editors, studio courses and demo links have to be made again. The files `.env` and `.env.drafter` aren't in Git either.

To try a workflow without the web page while `make dev` runs:

```bash
docker compose exec worker learner review ada slice-stop            # or --missed
docker compose exec worker learner status ada
docker compose exec worker learner leave ada
```

To run only some tests, use `npm test`, `npm run test:browser`, or `uv run pytest` in `api/` or `worker/`. To test a deployed copy, run `APP_URL=https://... npm run test:browser`.

## What's where

| Path | What it is |
|---|---|
| [`src/app/`](src/app/README.md) | The pages |
| [`src/lib/`](src/lib/README.md) | Logic without any page in it |
| [`public/`](public/README.md) | Files served as they are, including the copy of Python Lab |
| [`api/`](api/README.md) | Accounts, courses and answers, in Python |
| [`worker/`](worker/README.md) | The Temporal workflows, in Python |
| [`temporal/`](temporal/README.md) | Setup for the local Temporal server that `compose.yaml` starts |
| [`scripts/`](scripts/README.md) | The checks that stop everything halfway, the search for private details, and the command that updates Python Lab |
| [`tests/`](tests/README.md) | Browser tests |
| `.githooks/` | Runs the search for private details before each commit. `make dev` turns it on |
| [`.github/workflows/`](.github/workflows/README.md) | CI |

## Python Lab

[Python Lab](https://github.com/thx123/python-lab) is plain HTML, CSS and JavaScript, and also has its own site. The app serves an unchanged copy at `/python/`, and `public/python/source.json` records which commit it came from.

## JavaScript Lab

[JavaScript Lab](https://thx123.github.io/javascript-lab/) is a sister project with [its own repo](https://github.com/thx123/javascript-lab), and is not part of this app. It teaches how JavaScript works with a web page: small examples that grow step by step, project code to trace, and a map of topics.
