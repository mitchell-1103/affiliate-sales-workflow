#!/usr/bin/env bash
# Commits the given paths to main and pushes, safely next to other runs:
# rebases on whatever landed meanwhile and retries up to 4 times (2, 4, 8, 16 s).
# Usage: tools/save.sh "message" path...
set -uo pipefail
cd "$(dirname "$0")/.."
msg="$1"; shift
git config user.name "affiliate-bot"; git config user.email "actions@users.noreply.github.com"
git add "$@" 2>/dev/null
git diff --cached --quiet && { echo "nothing to save"; exit 0; }
git commit -qm "$msg [skip ci]"
for wait in 2 4 8 16; do
  git pull -q --rebase origin main && git push -q origin HEAD:main && { echo "saved: $msg"; exit 0; }
  sleep "$wait"
done
echo "could not save after 4 tries"; exit 1
