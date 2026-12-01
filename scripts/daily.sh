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
"$UV" run python -m popindex.archive || fail "ranking archive failed (see logs/update.log)"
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

# Independent timestamped copy at the Internet Archive (Wayback Machine): wait for
# GitHub Pages to serve the new day, then ask Wayback to save the page and the
# day's archive file. Not fatal (the data is already published); a failure notifies.
SITE_URL="https://ayobamiu.github.io/popularity-index"
UA="popindex/0.3 (+https://github.com/Ayobamiu/popularity-index/issues)"
# Every archive CSV this commit added: the new day plus any revisions (at most 20,
# so a method change that revises the whole history does not flood Wayback).
added=("${(@f)$(git diff --name-only --diff-filter=A HEAD~1 HEAD -- 'site/archive/*.csv' | head -20 | sed 's|^site/||')}")
for i in {1..20}; do
  curl -fsS -A "$UA" "$SITE_URL/latest.json" 2>/dev/null | grep -q "\"date\": \"$day\"" && break
  sleep 30
done
wb_ok=1
urls=("$SITE_URL/" "$SITE_URL/archive/")
for a in $added; do [[ -n "$a" ]] && urls+=("$SITE_URL/$a"); done
for u in $urls; do
  code="$(curl -s -o /dev/null -w '%{http_code}' -m 180 -A "$UA" "https://web.archive.org/save/$u")"
  echo "wayback $code $u"
  [[ "$code" == 2* || "$code" == 3* ]] || wb_ok=0
  sleep 10
done
[[ $wb_ok == 1 ]] || /usr/bin/osascript -e 'display notification "Wayback Machine copy failed (data is published)" with title "Popularity Index"' 2>/dev/null || true
[[ $budget_ok == 1 ]] || fail "budget or freshness check failed (see logs/update.log)"
