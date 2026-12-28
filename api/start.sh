#!/bin/sh
# Updates the tables and the courses, then serves the API. Arguments go to uvicorn.
set -eu
cd "$(dirname "$0")"
alembic upgrade head
python -m learning_api.sync
exec uvicorn learning_api.main:app "$@"
