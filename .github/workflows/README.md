# .github/workflows/

Each runs on pull requests and on `main`. All but `private.yml` run only when a change could affect their part, so a change to Markdown files or the `Makefile` alone only runs `private.yml`. Each lists what it depends on under `paths`. When a part starts to use a file from a new place, add it there, or its checks won't run.

* `web.yml`: lint, types and unit tests, and one job for each browser.
* `api.yml`: lint and tests for the API, and a start in Docker.
* `private.yml`: the search for personal details and keys.
* `worker.yml`: lint and tests for the Temporal worker, and `scripts/demo-crash.sh`, which stops a real Temporal server halfway.

If a check ever becomes required for merging, note that GitHub leaves a skipped workflow's checks waiting forever.
