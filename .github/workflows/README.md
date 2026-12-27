# .github/workflows/

Each runs on pull requests and on `main`, and only when a change could affect its part.

* `web.yml`: lint, types and unit tests, and one job for each browser.
* `worker.yml`: lint and tests for the Temporal worker, and the restart demo against a real Temporal server.

If a check ever becomes required for merging, note that GitHub leaves a skipped workflow's checks waiting forever.
