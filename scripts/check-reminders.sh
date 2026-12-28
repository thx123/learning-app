#!/bin/bash
# Checks that an answer reaches its workflow, even if Temporal was down: `make check-reminders`.
# It adds an invented learner to the local database, and removes them afterwards.
set -euo pipefail
cd "$(dirname "$0")/.."

learner=""
email=""
since=$(date -u +%Y-%m-%dT%H:%M:%SZ)
step() { printf '\n\033[1m%s\033[0m\n' "$1"; }
sql() { docker compose exec -T postgres psql -U learning -d learning_app -qAt -v ON_ERROR_STOP=1 -c "$1"; }
waiting() { sql "SELECT count(*) FROM outbox JOIN attempts ON id = attempt_id WHERE user_id = '$learner'"; }
started() { docker inspect --format '{{.State.StartedAt}} {{.RestartCount}}' "$(docker compose ps --quiet forwarder)"; }
status() { docker compose exec -T worker learner status "$learner" 2>/dev/null; }
wait_for() { # What to say when it fails, then the command.
  local problem=$1
  shift
  for _ in $(seq 60); do
    if "$@"; then return; fi
    printf .
    sleep 1
  done
  printf '\n%s\n' "$problem"
  docker compose logs --since "$since" --tail 30 forwarder worker
  exit 1
}
clean_up() {
  docker compose up --detach --wait temporal forwarder >/dev/null 2>&1 || true
  if [ -n "$learner" ]; then
    docker compose exec -T worker learner leave "$learner" >/dev/null 2>&1 || true
  fi
  # The address is random, so this can only be the learner made below.
  if [ -n "$email" ]; then sql "DELETE FROM users WHERE email = '$email'" || true; fi
}
trap clean_up EXIT

step "1. Start everything, then stop Temporal"
docker compose up --detach --build --quiet-pull --wait api worker forwarder
docker compose stop temporal forwarder

step "2. A learner answers. It works without Temporal"
email="$(docker compose exec -T api python -c 'import uuid; print(uuid.uuid4())')@example.com"
docker compose exec -T api python - "$email" <<'PYTHON'
import json, sys, uuid
from urllib.request import Request, urlopen

email = sys.argv[1]


def call(path, body=None, token=""):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    data = json.dumps(body).encode() if body else None
    with urlopen(Request(f"http://localhost:8000{path}", data, headers), timeout=10) as reply:
        return json.load(reply)


token = call("/sign-up", {"email": email, "password": uuid.uuid4().hex})["token"]
course = call("/courses/ai-at-work", token=token)
lesson = call(f"/courses/ai-at-work/lessons/{course['lessons'][0]['id']}", token=token)
exercise = lesson["exercises"][0]
answer = {"id": str(uuid.uuid4()), "choice": exercise["choices"][0], "learner": email}
call(f"/exercises/{exercise['id']}/attempts", answer, token)
PYTHON
learner=$(sql "SELECT id FROM users WHERE email = '$email'")
test "$(waiting)" = 1

step "3. The forwarder tries, and keeps the answer"
since=$(date -u +%Y-%m-%dT%H:%M:%SZ)
docker compose start forwarder
tried() { docker compose logs --since "$since" forwarder 2>/dev/null | grep -q "Trying again"; }
wait_for "The forwarder never tried." tried
test "$(waiting)" = 1
before=$(started)

step "4. Start Temporal again. The same forwarder catches up"
docker compose start temporal
planned() { status | grep -q "the next review to be due" && [ "$(waiting)" = 0 ]; }
wait_for "The answer never reached the workflow." planned
test "$(started)" = "$before"
status
step "The workflow is waiting to send the reminder."
