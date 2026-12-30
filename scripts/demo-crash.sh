#!/bin/bash
# Shows that workflows go on even if everything stops halfway: `make demo-crash`.
# It adds an invented editor and a course to the local database, and removes them afterwards. The
# AI's answers are prepared, so nothing goes to an AI service.
set -euo pipefail
cd "$(dirname "$0")/.."
export AI=saved

email=""
course=""
step() { printf '\n\033[1m%s\033[0m\n' "$1"; }
sql() { docker compose exec -T postgres psql -U learning -d learning_app -qAt -v ON_ERROR_STOP=1 -c "$1"; }
state() { sql "SELECT state || ' ' || round FROM suggestions WHERE id = '$id'"; }
workflow() { docker compose run --rm --no-deps -T --entrypoint temporal create-namespace workflow describe --workflow-id "$1" --output json 2>/dev/null; }
page() { echo "http://localhost:8080/namespaces/default/workflows/${1//\//%2F}"; }
wait_for() { # What to say when it fails, then the command.
  local problem=$1
  shift
  for _ in $(seq 90); do
    if "$@"; then return; fi
    printf .
    sleep 1
  done
  printf '\n%s\n' "$problem"
  docker compose logs --tail 30 forwarder worker drafter
  exit 1
}
clean_up() {
  unset AI # As it was, for whoever uses the app next.
  docker compose up --detach --wait api worker forwarder drafter >/dev/null 2>&1 || true
  # Both are random, so these can only be the ones made below.
  if [ -n "$course" ]; then
    sql "DELETE FROM suggestions WHERE course_id = '$course'; DELETE FROM versions WHERE course_id = '$course'; DELETE FROM drafts WHERE course_id = '$course'" || true
  fi
  if [ -n "$email" ]; then sql "DELETE FROM users WHERE email = '$email'" || true; fi
}
trap clean_up EXIT

# Calls the API as the invented editor: a path, then a body.
call() {
  docker compose exec -T api python - "$token" "$@" <<'PYTHON'
import json, sys
from urllib.request import Request, urlopen

token, path, *body = sys.argv[1:]
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
data = body[0].encode() if body else None
with urlopen(Request(f"http://localhost:8000{path}", data, headers), timeout=10) as reply:
    print(json.dumps(json.load(reply)))
PYTHON
}
read_json() { python3 -c "import json, sys; print(json.load(sys.stdin)$1)"; }

cat <<'TEXT'
This asks AI for a lesson, and sends a course for review. It deletes every container while both
workflows wait, and shows that they go on. It takes about a minute. Your data stays, but the app is
down for part of that time.
TEXT

step "1. Start everything, then stop the part that writes"
docker compose up --detach --build --quiet-pull --wait
docker compose stop drafter

step "2. An editor asks for a lesson, and sends the course for review"
email="$(docker compose exec -T api python -c 'import uuid; print(uuid.uuid4())')@example.com"
token=""
token=$(call /sign-up "{\"email\": \"$email\", \"password\": \"$email\"}" | read_json '["token"]')
docker compose exec -T api python -m learning_api.editors add "$email"
course=$(call /studio/courses '{"title": "Check drafting"}' | read_json '["id"]')
new=$(call /studio/ai | python3 -c 'import json, sys, uuid
sample = json.load(sys.stdin)["samples"][0]
print(json.dumps({"id": str(uuid.uuid4()), "source": sample["source"], "audience": sample["audience"]}))')
id=$(call "/studio/courses/$course/suggestions" "$new" | read_json '["id"]')
is_told() { [ "$(sql "SELECT told = changes FROM suggestions WHERE id = '$id'")" = t ]; }
wait_for "The workflow never heard of it." is_told
test "$(state)" = "waiting 1"
call "/studio/courses/$course" '{"revision": 1, "content": {"title": "Check drafting", "summary": "Invented",
  "lessons": [{"title": "One", "summary": "Invented", "body": "Text", "exercises": [{"prompt": "Which?", "choices": [
    {"text": "This", "why": "Yes", "correct": true}, {"text": "That", "why": "No", "correct": false}]}]}]}}' >/dev/null
call "/studio/courses/$course/versions" '{"revision": 2}' >/dev/null
review=$(call "/studio/courses/$course/versions/1" | read_json '["workflow_id"]')
heard() { [ "$(sql "SELECT told FROM versions WHERE course_id = '$course'")" = waiting ]; }
wait_for "The review's workflow never started." heard
echo "Watch them in Temporal:"
echo "  The lesson  $(page "draft/$id")"
echo "  The review  $(page "$review")"

step "3. Delete every container while both workflows wait. Only the database's files stay"
docker compose kill
docker compose down

step "4. Start again. The lesson is written and checked"
docker compose up --detach --wait
is_ready() { [ "$(state)" = "ready $1" ]; }
wait_for "The lesson never came." is_ready 1
path="/studio/courses/$course/suggestions/$id"
call "$path" | python3 -c 'import json, sys
for step in json.load(sys.stdin)["steps"]: print("  " + step["text"])'

step "5. Restart the worker. The same workflow still waits, and does another round"
docker compose restart worker
note=$(call "$path" | python3 -c 'import json, sys; print(json.dumps({"round": 1, "note": json.load(sys.stdin)["notes"][0]}))')
call "$path/again" "$note" >/dev/null
wait_for "The second round never came." is_ready 2

step "6. The editor discards the lesson and sends the course back, and both workflows end"
call "$path/discard" '{"round": 2}' >/dev/null
call "/studio/courses/$course/versions/1/decision" '{"approve": false, "note": "Say more."}' >/dev/null
is_over() { workflow "$1" | grep -q WORKFLOW_EXECUTION_STATUS_COMPLETED; }
wait_for "The lesson's workflow never ended." is_over "draft/$id"
wait_for "The review's workflow never ended." is_over "$review"
step "Both workflows went on where they were, and nothing was lost."
echo "See what they did with the links above."
