#!/bin/bash
# Shows that a waiting workflow survives losing everything but its database: `make demo-crash`.
# One of the learner's days lasts 15 seconds here.
set -euo pipefail
cd "$(dirname "$0")/.."

learner="demo-$(date +%s)"
page="http://localhost:8080/namespaces/default/workflows/learner%2F$learner"
ask() { docker compose exec -T worker learner "$@"; }
step() { printf '\n\033[1m%s\033[0m\n' "$1"; }

cat <<'TEXT'
This starts a workflow for an invented learner, deletes every container while it waits, and shows
that it still sends its reminder. It takes about a minute. Your data stays, but the app is down
for part of that time.
TEXT

step "1. Start Temporal, its database and the worker"
docker compose up --detach --build --quiet-pull

step "2. A learner reviews a card, so it is due again tomorrow"
ask review "$learner" slice-stop --day-seconds 15
ask status "$learner"
echo "Watch it in Temporal: $page"

step "3. Pull the plug while the workflow waits, and delete every container. Only the database's files stay"
docker compose kill
docker compose down

step "4. Start again, and wait for the reminder"
docker compose up --detach
printf 'Waiting for the learner'"'"'s next morning'
for _ in $(seq 120); do
  printf .
  if ask status "$learner" 2>/dev/null | grep -q "reminder: Cards to review: 1"; then
    echo
    ask status "$learner"
    step "The workflow went on where it was, and sent the reminder."
    echo "See its history: $page"
    exit 0
  fi
  sleep 1
done
printf '\nThe reminder never came:\n'
ask status "$learner"
exit 1
