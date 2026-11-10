# Popularity Index

A "Forbes list for popularity": ranking people by attention across every platform, with daily and monthly trends. It is designed to be simple, scalable to any platform, and arbitrage-free.

- **[SPEC.md](SPEC.md)**: goal, criteria, contract, validation, roles. Start here.
- **[docs/v2-tools.md](docs/v2-tools.md)**: every finished v2 tool and check on this branch — daily update (incl. W1 open universe), rank/history/country queries, name resolution (W3), W7 checks incl. the expanded event check, the shared-bias audit (W8), new sources, and the owner-approved method changes with links to `decisions/`.
- **[docs/daily-update.md](docs/daily-update.md)**: operating the daily update — idempotent, resumable, offline mode, late data / vintages / gaps, scheduling (cron / launchd).
- **`tests/acceptance/`** plus **`popindex/types.py`**: the frozen contract (git tag `contract-v1`). Done means these pass. Only the owner changes them, by re-tagging.
- **`cortex.goal.json`**: the goal for the [cortex](../cortex) orchestrator, which builds this unattended.

```sh
uv run pytest tests/acceptance -q        # how close v1 is
node ../cortex/bin/cortex.mjs run .      # let the agents work on it
node ../cortex/bin/cortex.mjs status     # check in
```

## Running the index

Everything runs offline from the committed snapshots in `data/snapshots/` (Wikipedia, GDELT, Bluesky, Hacker News for 2025-01..2026-10; Mastodon and CC-News for a few November 2026 days). Scores use the owner-approved W4 weights (METHOD.md):

```sh
uv run python -m popindex rank             # top 20 by the latest day's score, with day_change / month_change
uv run python -m popindex rank --top 50 --json   # JSON rows: person, person_id, score, day_change, month_change
uv run python -m popindex validate         # outside-validation metrics (YouGov, events) as JSON
uv run pytest tests -q                     # acceptance + red-team regression suite
```

Refreshing a snapshot from its live API: `uv run python scripts/refresh_<source>.py` (see each `data/snapshots/<source>.meta.json`). The method is in [METHOD.md](METHOD.md); attacks and fixes are in [redteam/REPORT.md](redteam/REPORT.md).

## Queries

`rank` can score any day or period from the committed snapshots, offline. Scores come straight from `period_score` / `daily_scores` / `rank` in `popindex/index.py` (see `popindex/queries.py`):

```sh
uv run python -m popindex rank --date 2026-09-15 --top 10   # daily scores on one day
uv run python -m popindex rank --from 2026-09-01 --to 2026-09-30 --top 10  # period score over a range
uv run python -m popindex rank --month 2026-09 --top 10      # same as --from/--to over the month
uv run python -m popindex rank --month 2026-09 --person "Taylor Swift"  # one person's rank and score
uv run python -m popindex history --person Q26876 --from 2026-09-01 --to 2026-09-30  # daily series
uv run python -m popindex rank --date 2026-09-15 --country FR --top 10   # attention from France
uv run python -m popindex rank --date 2026-09-15 --region FR,DE,IT --top 10  # sum-then-rank over a region
uv run python -m popindex history --person Q26876 --from 2026-09-15 --to 2026-09-17 --country US
```

`--person` takes a Wikidata QID or a name (case-insensitive; a unique partial match works). `--country CC` / `--region A,B,…` switch to the **location lens** (Wikimedia DP per-country pageviews + GDELT source country when present): the same scoring recipe on attention counted from that place. Global `rank` without those flags is unchanged. Countries on Wikimedia's not-published list (e.g. `CN`) return an error rather than a GDELT-only ranking, and are dropped from mixed regions (`RU,FR` = `FR`). A country with press rows but no Wikimedia reader rows is refused as "press only". Country rank rows also show `n_people` and a DP-noise rank range (`rank_lo`..`rank_hi`); see `decisions/W6-geo-fixes.md` and docs/v2-tools.md. Add `--format json|csv` to change the output, or `--out FILE` to write it to a file (format defaults to JSON, or CSV for a `.csv` name):

```sh
uv run python -m popindex rank --month 2026-09 --top 5 --format csv
uv run python -m popindex history --person "Taylor Swift" --out taylor.json
```

Rank rows are `{person, person_id, score, rank}`; history rows are `{person, person_id, date, score}` with `0.0` on days with no data. The plain `rank --top N [--json]` output is unchanged.

Agents work on the branch `cortex/popularity-index/main`. `main` only changes when you merge.
