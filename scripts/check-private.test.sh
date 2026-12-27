#!/bin/bash
# Tests check-private.sh in a new repository: `make test-private`.
set -euo pipefail
script="$(cd "$(dirname "$0")" && pwd)/check-private.sh"
for name in $(env | sed -n 's/^\(GIT_[A-Z_]*\)=.*/\1/p'); do unset "$name"; done
folder=$(mktemp -d)
trap 'rm -rf "$folder"' EXIT
cd "$folder"
git init --quiet
mkdir scripts
cp "$script" scripts/
at=@ # Keeps the examples below from being found in this file.

# expect <exit status> <text in the output> <what is tested>
expect() {
  local status=0 output
  git add --all
  output=$(./scripts/check-private.sh 2>&1) || status=$?
  if [ "$status" != "$1" ] || [[ "$output" != *"$2"* ]]; then
    printf 'FAILED: %s\nexit %s\n%s\n' "$3" "$status" "$output"
    exit 1
  fi
  echo "ok: $3"
}
try() { # <file> <content> <text in the output> <what is tested>
  printf '%s\n' "$2" >"$1"
  expect 1 "$3" "$4"
  rm "$1"
}

expect 0 "Nothing private found." "a clean repository"
printf 'ada%sexample.com\n' "$at" >example.txt
expect 0 "Nothing private found." "an example address"
try a.txt "ada${at}company.test" "a.txt:1" "an email address"
try a.txt "AKIA""ABCDEFGHIJKLMNOP" "a.txt:1" "a key"
for name in resume.md .env app.dump learners.sql.gz learners.backup; do
  try "$name" "x" "$name" "a file named $name"
done
printf 'Secret Employer\n' >.private-terms
echo .private-terms >.gitignore
try a.txt "I work at secret employer" "a.txt:1" "a private term"

export GIT_DIR=/nowhere
status=0
output=$(./scripts/check-private.sh 2>&1) || status=$?
if [ "$status" = 0 ] || [[ "$output" == *"Nothing private found"* ]]; then
  printf 'FAILED: a broken search must not pass\n%s\n' "$output"
  exit 1
fi
echo "ok: a broken search doesn't pass"
