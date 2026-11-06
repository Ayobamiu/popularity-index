# Popularity Index: SPEC

A "Forbes list for popularity": a transparent, live, global ranking of **people** by how much attention they get **across platforms**, with **daily and monthly trends**.

## The gap (from prior research, Nov 2026)

Nobody offers this today:
- **Academic indexes** (MIT Pantheon, Skiena's "Who's Bigger") are based on Wikipedia and mostly static.
- **Surveys** (YouGov fame %, Q Scores, Nielsen N-Score) focus on the US and are slow (quarterly or twice a year).
- **Platform trackers** (IMDbPro STARmeter, Famous Birthdays, Celebrity Charts, Social Blade, Chartmetric) each see one platform.

## The three criteria (set by the owner; these are non-negotiable)

1. **Simple.** The *idea* fits in one short paragraph a non-technical reader understands. Computing it can be hard.
2. **Scalable.** Works for every place people judge popularity, including platforms that don't exist yet. Adding a platform means adding one source plugin with **zero changes to the core scoring code**.
3. **Arbitrage-free.** Nobody can game it:
   - **No cheap inflation.** Pumping one person's numbers on one platform (bots, fake views) has bounded, saturating effect. Past a point, buying more fake attention buys nothing.
   - **No inconsistent routes.** Measuring the same reality via different routes gives the same ranking. Examples: changing a platform's units, splitting one platform into sub-sources, or computing monthly scores from daily ones vs. directly.

## Contract (frozen)

`tests/acceptance/` and `popindex/types.py` are the contract. **They are frozen at git tag `contract-v1`. Agents must never edit them.** Final acceptance fails if they differ from the tag. If a test looks wrong, raise it as a question for the owner. Do not work around it.

Required interfaces (the tests import these):

| Module | Must provide |
|---|---|
| `popindex/types.py` | `Observation(person_id, source, date, value)`: raw attention count for one person, one source, one day (given) |
| `popindex/index.py` | `period_score(observations, start, end) -> dict[person_id, float]` (higher = more popular)<br>`daily_scores(observations) -> dict[person_id, dict[date, float]]`<br>`rank(scores) -> list[person_id]` (most popular first) |
| `popindex/sources/` | One module per platform. `registry() -> dict[name, Source]`; each `Source` has `.name` and `.fetch(person_ids, start, end) -> list[Observation]` |
| `popindex/validate.py` | `run(offline=True) -> dict` with `n_people`, `yougov_spearman`, `n_events`, `event_recall` (see Validation) |
| `python -m popindex rank --top N --json` | JSON list of N rows `{person, score, day_change, month_change}` from committed data, offline |
| `METHOD.md` | A `## Definition` section of ≤120 words stating the score in plain language, then the details |

`popindex/index.py` must not mention any specific source by name and stays ≤300 code lines.

## Data

- At least **3 real, independent platforms**. Prefer free, keyless, global sources first: Wikipedia pageviews (all languages), GDELT news mentions, and then others (YouTube, Reddit, Google Trends, X, TikTok, Spotify…) where access permits. If a source needs an API key or paid access, ask the owner instead of scraping around terms of service.
- A **reference universe of ≥100 people**, spread across fields and countries (not just US celebrities).
- Raw pulls are committed as snapshots under `data/` (with retrieval date and source URL) so everything recomputes offline and deterministically.

## Validation (outside checks, not self-grading)

- **Survey agreement:** Spearman correlation ≥ **0.6** between our scores and YouGov fame % for every reference person YouGov covers (≥100 people). YouGov figures go in `data/reference/yougov.csv`, with a source URL per row.
- **Known events:** ≥ **20** dated, documented events (album drop, scandal, death, election, final, award…) in `data/reference/events.csv`, with sources. The person's daily score must spike within ±3 days for ≥ **80%** of them.

*(These thresholds are proposals. The owner may tighten them.)*

## Roles (how the work is split)

- **Researcher:** finds data sources, reference data, prior art. Every factual claim cites a URL. Writes to `research/`.
- **Builder:** implements sources, scoring and the CLI against the contract.
- **Red team:** tries to game the score. Each attack gets a write-up in `redteam/REPORT.md` and becomes a regression test in `tests/redteam/` that must pass. Target: ≥5 distinct attacks (sock-puppet platform, single-platform bot spike, unit change, sub-source split, coordinated multi-platform pump, missing-data exploitation…).
- **Logbook:** every task adds one file `logbook/YYYY-MM-DD-<task>.md`: what was tried, what was learned, and dead ends. Never edit another task's entry; one file per task avoids merge conflicts.

## Out of scope for v1

A website, accounts, a live daily cron. v1 is the method, the data pipeline, the validation and the CLI. The orchestrator is a separate project (`~/Documents/cortex`) and none of its code belongs here.
