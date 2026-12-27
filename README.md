# Learning App

Learn Python by predicting, fixing and writing code, then see each idea again before you forget it.

The home page opens on an exercise. From there you can go on to Python Lab, where Python runs in your browser. There is nothing to install and no account to create. Progress is saved only in your browser for now.

## Run it

Needs Node 24 or newer.

```bash
npm ci
npm run dev                          # http://localhost:3000
```

## Check it

```bash
npm run lint
npm run typecheck
npm test                             # logic
npx playwright install               # once: the browsers
npm run test:browser                 # builds the app, then tests it in three browsers and at phone size
APP_URL=https://... npm run test:browser   # tests a deployed copy
```

## What's where

| Path | What it is |
|---|---|
| [`src/app/`](src/app/README.md) | The pages |
| [`src/lib/`](src/lib/README.md) | Logic without any page in it |
| [`public/`](public/README.md) | Files served as they are, including the copy of Python Lab |
| [`scripts/`](scripts/README.md) | The command that updates that copy |
| [`tests/`](tests/README.md) | Browser tests |
| [`.github/workflows/`](.github/workflows/README.md) | CI |

## Python Lab

[Python Lab](https://github.com/thx123/python-lab) is plain HTML, CSS and JavaScript, and also has its own site. The app serves an unchanged copy at `/python/`, and `public/python/source.json` records which commit it came from.
