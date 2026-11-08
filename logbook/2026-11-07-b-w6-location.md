# Logbook: b-w6-location (2026-11-07)

## Task

Build W6 per-country attention and location queries from `decisions/W6-location.md`
(owner: PIndex #6 direction + `W6: a.` contract text) and `research/v2/W6-location.md`.

## Assumptions (scoring Q1–Q4 / Q6–Q8 not separately recorded)

The approved §3 contract text already embeds sum-then-rank (`region_scores` =
`period_score` on summed counts), A1 (v1 untouched), separate `LocatedObservation`
+ `geo_registry()`, CLI `--country`/`--region`, no imputation for not-published
countries, and red-team hooks. Launch sources follow the #6 approval
(Wikimedia DP + GDELT source country). Recompute weights per region (zero core
change). No language lens / Trends.

## What was built

- `popindex/types_v2.py` — `LocatedObservation` (+ `.to_v1()`), `LocatedSource`
- `popindex/geo.py` — `geo_registry`, `sum_to_region`, `region_scores` /
  `region_daily_scores`, `NOT_PUBLISHED`, FIPS/name→ISO helpers
- `popindex/sources_geo/` — `wikipedia_geo`, `gdelt_geo` (never in v1 `registry()`)
- Snapshots: real Wikimedia DP aggregates for 2026-09-15..17
  (`data/snapshots/wikipedia_geo.csv.gz`); `gdelt_geo` header-only (DOC API
  throttled on this network, same as v1 gdelt)
- Parsers + refresh scripts; recorded fixtures under `tests/fixtures/geo/`
- CLI: `rank`/`history` `--country` / `--region`
- `tests/acceptance_v2/` contract-v2 invariants; unit + red-team geo tests
- METHOD Definition sentence; README + `docs/v2-tools.md` usage

## Verification (run at end of task)

- Frozen v1 paths unchanged vs `contract-v1`
- Fast + full pytest

## For later tasks

- Fill `gdelt_geo` via `scripts/refresh_gdelt_geo.py` when DOC API accepts traffic
- Owner still has open Q1–Q4 / Q6–Q8 if they want a scoring decision recorded
  separately from the §3 contract approval
- Tag `contract-v2` when the owner freezes acceptance_v2
