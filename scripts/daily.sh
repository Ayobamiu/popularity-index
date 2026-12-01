#!/bin/zsh
# Daily job: refresh the index, rebuild the public page, publish both.
# Run by ~/Library/LaunchAgents/org.popindex.update.plist (see docs/daily-update.md).
# Commits only data/scores, data/v2 and site/; never touches other files.
set -euo pipefail

REPO="${0:A:h:h}"
UV="${UV:-$HOME/.local/bin/uv}"
cd "$REPO"

echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) daily run"

branch="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$branch" != "main" ]]; then
  echo "not on main (on $branch); skipping so a work branch is never published"; exit 1
fi
git pull --ff-only origin main

fail() {
  echo "FAILED: $1"
  /usr/bin/osascript -e "display notification \"$1\" with title \"Popularity Index daily run failed\"" 2>/dev/null || true
  exit 1
}

"$UV" run python -m popindex update || fail "update exited non-zero (see logs/update.log)"
"$UV" run python scripts/build_site.py || fail "site build failed"
budget_ok=1
"$UV" run python scripts/check_run.py || budget_ok=0

git add data/scores data/v2 site
if git diff --cached --quiet; then
  echo "no changes"
  [[ $budget_ok == 1 ]] || fail "budget or freshness check failed (see logs/update.log)"
  exit 0
fi
day="$(python3 -c 'import json;print(json.load(open("data/scores/latest.json"))["date"])')"
git commit -q -m "daily: scores for $day"
git push -q origin main || fail "git push failed"
echo "published scores for $day"
[[ $budget_ok == 1 ]] || fail "budget or freshness check failed (see logs/update.log)"
