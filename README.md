# Popularity Index

**Ranks people by the attention the world actually gives them: no editors, no votes, and no single platform's numbers that money or bots can inflate.**

Live ranking, updated daily: **https://ayobamiu.github.io/popularity-index/** (full ranking and daily history as CSV on the same page).

Each day, each platform ranks the people it sees by attention; only the order counts, so fake views can't lift the person at the top. Each kind of attention (reading, news coverage, social posts) gets an equal share fixed in advance, and platforms of one kind split that share, so adding or copying a platform can't buy weight. No person votes on or adjusts the score. Outside surveys and events are used only to check it, never to tune it.

Sources: Wikipedia pageviews, GDELT and Common Crawl News (news), Bluesky, Hacker News and Mastodon (posts). All free, public and keyless.

Read next:

- **[METHOD.md](METHOD.md)**: the method, every step, its properties, known limits, and validation.
- **[redteam/REPORT.md](redteam/REPORT.md)**: attacks tried against the method and how each was fixed.
- **[decisions/](decisions/)**: every method change, the options considered, and what was chosen.
- **[SPEC.md](SPEC.md)**: the goal, the three criteria (simple, scalable, arbitrage-free) and the frozen test contract.
- **[docs/daily-update.md](docs/daily-update.md)**: running the daily update (resumable, late data, vintages, gaps, scheduling).
- **[docs/v2-tools.md](docs/v2-tools.md)**: every query and check available.

## Reproduce it

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/). No API keys.

```sh
git clone https://github.com/Ayobamiu/popularity-index && cd popularity-index
uv run python -m popindex update           # fetch new days from every source, rescore -> data/scores/
uv run python scripts/build_site.py        # rebuild the public page -> site/
uv run pytest tests -q                     # acceptance + red-team regression suite
```

The contract the method must keep passing is `tests/acceptance/` plus `popindex/types.py` (git tag `contract-v1`).

## Running the index

The commands below run offline from the committed snapshots in `data/snapshots/` (Wikipedia, GDELT, Bluesky, Hacker News for 2025-01..2026-10; Mastodon and CC-News for a few November 2026 days). Scores use the owner-approved W4 weights (METHOD.md):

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
