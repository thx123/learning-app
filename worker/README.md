# worker/

The Temporal workflow that has a lesson drafted, and the worker that runs it. Managed with [uv](https://docs.astral.sh/uv/).

* [`src/learning_worker/`](src/learning_worker/README.md): the code. Start with `drafting.py`.
* [`tests/`](tests/README.md): `uv run pytest`
* `Dockerfile`: the image that `compose.yaml` runs.

`TEMPORAL_ADDRESS` and `TEMPORAL_NAMESPACE` say which server to use. The default is the local one.
