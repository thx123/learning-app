#!/bin/bash
# Checks the whole way from an answer to its reminder, with Temporal down at first: `make check-reminders`.
# It adds an invented learner to the local database, and removes them afterwards.
set -euo pipefail
cd "$(dirname "$0")/.."

email="check-$(date +%s)@example.com"
learner=""
step() { printf '\n\033[1m%s\033[0m\n' "$1"; }
sql() { docker compose exec -T postgres psql -U learning -d learning_app -qAt -v ON_ERROR_STOP=1 -c "$1"; }
waiting() { sql "SELECT count(*) FROM outbox JOIN attempts ON id = attempt_id WHERE user_id = '$learner'"; }
clean_up() {
  docker compose up --detach --wait temporal forwarder >/dev/null 2>&1 || true
  if [ -n "$learner" ]; then docker compose exec -T worker learner leave "$learner" >/dev/null 2>&1 || true; fi
  sql "DELETE FROM users WHERE email = '$email'" || true
}
trap clean_up EXIT

step "1. Start everything, then stop Temporal"
docker compose up --detach --build --quiet-pull --wait api worker forwarder
docker compose stop temporal forwarder

step "2. A learner answers. It works without Temporal"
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
print(call(f"/exercises/{exercise['id']}/attempts", answer, token))
PYTHON
learner=$(sql "SELECT id FROM users WHERE email = '$email'")
# As if they answered two days ago, so that the review is due.
sql "UPDATE attempts SET created_at = created_at - interval '2 days' WHERE user_id = '$learner'"
docker compose start forwarder # Only now, so that it reads the earlier time.
sleep 5
test "$(waiting)" = 1 # It tried, and kept the answer.

step "3. Start Temporal again, and wait for the reminder"
docker compose start temporal
for _ in $(seq 90); do
  if docker compose logs worker 2>/dev/null | grep -q "reminder for $learner: Cards to review: 1" &&
    [ "$(waiting)" = 0 ]; then
    step "The answer reached the workflow, and the reminder went out."
    exit 0
  fi
  printf .
  sleep 1
done
printf '\nThe reminder never came:\n'
docker compose logs --tail 30 forwarder worker
exit 1
