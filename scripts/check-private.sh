#!/bin/bash
# Looks for email addresses, keys and private terms in what is about to be public. It reads Git's
# staging area, so it works before a commit as well as in CI. It prints places, never the match,
# because CI logs are public too.
#
# Your own terms, such as a phone number or an employer, go in .private-terms, one on each line.
# Git ignores that file, so only this computer checks for them.
set -euo pipefail
cd "$(dirname "$0")/.."

found=0
report() {
  [ -z "$2" ] && return
  printf '%s:\n%s\n' "$1" "$2" | sort -u
  found=1
}

# Lock files are full of hashes. Everything else is checked, including the copy of Python Lab.
files=(. ':!package-lock.json' ':!*/uv.lock')
places() { cut -d: -f1,2; }

emails=$(git grep --cached -nIoiE '[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}' -- "${files[@]}" |
  grep -viE '@([a-z0-9-]+\.)*example\.(com|org|net)$|noreply\.github\.com$|:git@github\.com$' | places || true)
report "Email addresses (use example.com in examples)" "$emails"

keys='sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|(AKIA|ASIA)[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}|xox[abprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY'
report "Keys" "$(git grep --cached -nIE -e "$keys" -- "${files[@]}" | places || true)"

report "Files that hold secrets or personal documents" \
  "$(git ls-files | grep -iE '(^|/)(\.env[^/]*|[^/]*(resume|curriculum)[^/]*\.(md|pdf|docx?)|[^/]*\.(pem|p12|dump))$' | grep -vE '(^|/)\.env\.example$' || true)"

if [ -s .private-terms ]; then
  terms=$(grep -v '^[[:space:]]*$' .private-terms || true)
  [ -n "$terms" ] && report "Terms from .private-terms" "$(git grep --cached -nIiF -e "$terms" -- "${files[@]}" | places || true)"
fi

[ "$found" = 0 ] && echo "Nothing private found."
exit "$found"
