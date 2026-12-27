#!/bin/bash
# Looks for email addresses, keys and private terms in what is about to be public. It reads Git's
# staging area, so it works before a commit as well as in CI. It prints places, never the match,
# because CI logs are public too.
#
# Your own terms, such as a phone number or an employer, go in .private-terms, one on each line.
# Git ignores that file, so only this computer checks for them.
set -euo pipefail
cd "$(dirname "$0")/.."

# grep and git grep answer 1 when they find nothing. Anything higher means that they didn't work, and
# then this script must fail too, instead of finding "nothing".
search() {
  local status=0
  "$@" || status=$?
  [ "$status" -le 1 ] || { echo "The search failed: $1 answered $status" >&2; return "$status"; }
}

found=0
report() {
  [ -z "$2" ] && return
  printf '%s:\n' "$1"
  sort -u <<<"$2"
  found=1
}

# Lock files are full of hashes. Everything else is checked, including the copy of Python Lab.
in_files() { search git grep --cached -nI "$@" -- . ':!package-lock.json' ':!*/uv.lock'; }
places() { cut -d: -f1,2; }

# Each result is stored on a line of its own, so that a failure ends the script.
emails=$(in_files -oiE '[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}' |
  search grep -viE '@([a-z0-9-]+\.)*example\.(com|org|net)$|noreply\.github\.com$|:git@github\.com$' | places)
report "Email addresses (use example.com in examples)" "$emails"

keys=$(in_files -E -e 'sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|(AKIA|ASIA)[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}|xox[abprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY' | places)
report "Keys" "$keys"

# By name, because the content of a binary file isn't searched.
names='(^|/)(\.env[^/]*|[^/]*(resume|curriculum)[^/]*\.(md|pdf|docx?)|[^/]*\.(pem|p12|(sql|dump|backup|bak|db|sqlite3?)(\.(gz|bz2|xz|zst|zip))?))$'
files=$(git ls-files | search grep -iE "$names" | search grep -vE '(^|/)\.env\.example$')
report "Files that hold secrets, learners' data or personal documents" "$files"

if [ -s .private-terms ]; then
  terms=$(search grep -v '^[[:space:]]*$' .private-terms)
  if [ -n "$terms" ]; then
    mine=$(in_files -iF -e "$terms" | places)
    report "Terms from .private-terms" "$mine"
  fi
fi

[ "$found" = 0 ] && echo "Nothing private found."
exit "$found"
