# Logbook: build owner-approved geo-spoofing fixes (2026-11-08)

Task: `b-geo-approved` (code). Decision: `decisions/W6-geo-fixes.md`, owner answer verbatim
"Q1 a, Q2 a, Q3 c". Built Q1 (a) and Q2 (a) only; Q3 (c) deferred, nothing built for it.

## What was built

- `popindex/geo.py`
  - `scored_region(region)`: region minus `NOT_PUBLISHED`. All scoring sums only these codes, so
    not-published countries' rows never enter a mixed region (`RU,FR` = `FR`). Q1 (a).
  - `region_reader_status(obs, region, start, end)` → `not_published` / `no_data` /
    `press_only` / `ok`. Presence-based: `press_only` when every row in the window comes from
    `PRESS_SOURCES = {"gdelt_geo"}`. `region_scores` / `region_daily_scores` return `{}` unless
    `ok`. `region_query_allowed(region, observations)` now uses the observations when given
    (code-list behaviour unchanged when called without them). Q1 (a).
  - `region_rank_intervals` / `region_rank_table`: `n_people` and DP-noise rank interval
    (`rank_lo`, `rank_hi`) per person. 50 seeded Monte Carlo re-draws of Gaussian noise on
    `wikipedia_geo` rows only, σ = 95% half-width / 1.96 (35.7 / 176.5 / 352.5 from the Wikimedia
    README, tier read off the country's smallest released row, erring wide). Central 95% of ranks,
    widened to include the published rank. Q2 (a).
- `popindex/queries.py`: country/region `rank` goes through `region_rank_rows` (JSON/CSV fields
  `n_people`, `rank_lo`, `rank_hi`; table prints "DP rank range … of N"). Press-only regions raise
  "press only: …" (CLI exit 2) in `rank`, `scores_for_date/period`, `history`. A region with no rows
  at all still returns no rows (unchanged).
- Docs: README, METHOD.md (located-sources section), docs/v2-tools.md, research/v2/W6-location.md,
  redteam/REPORT.md (table status per G-item + "Status after the owner decision").

## Tests

- `tests/redteam/test_geo_spoof_r2.py`: G8 tests flipped on purpose
  (`..._refused_as_press_only`, `..._press_dropped_from_mixed_region`); each still replays the
  original attack on the ungated raw sum, so the attack record is checked. G5/G6 keep their
  MEASURED-SUCCESS asserts and add label asserts (`n_people`, interval). New
  `test_geo_dp_rank_interval_labels_noise_dominated_countries` (Q2 a). New residual
  MEASURED-SUCCESS `test_geo_press_only_country_press_still_counts_in_mixed_published_region`.
  Fixture targets pinned to the R2-9 raw-sum World order (the fix legitimately changes the World
  region by dropping not-published press, which would otherwise shift positional targets).
- `tests/test_gdelt_geo.py::test_gkg_derived_us_ranking_uses_real_counts`: it scored US from
  GDELT rows alone, which is exactly what Q1 (a) now refuses. Changed to assert the refusal, then
  that GDELT counts change the US ranking when scored with the US reader rows. Not a weakening:
  it now asserts more.
- New `tests/test_geo_fixes.py` (14 unit/CLI tests, < 0.5 s).
- `tests/acceptance_v2/` (contract-v2) passes unchanged; `tests/acceptance/`, `popindex/types.py`,
  `popindex/index.py` untouched.

## Assumptions

- "Refuse or label press only": implemented as refuse, with the "press only" label in the error.
- "Wikimedia reader rows absent" = no located rows from a non-press source in the query window.
  Unknown/synthetic sources count as reader signal, so the synthetic contract-v2 world is unaffected.
- The DP interval re-draws noise around the published (already noisy) values; it ignores rows
  suppressed below the release floor. Draw count and seed fix Monte Carlo precision, not scoring.

## For later tasks

- Residual G8r (open): `LU,FR` still sums LU press rows (FR #101 → #4 with 10 LU articles/day).
  Q1 (a) as worded does not cover it; closing it needs a new owner decision.
- G7 (press-geo hardening) remains deferred per Q3 (c).

## Attempt 2 (2026-11-08)

Re-checked attempt 1's committed work; no code changes needed. Verified: frozen v1 contract
unchanged from `contract-v1`; `popindex/index.py` untouched; fast set `uv run pytest -m 'not slow'
-q -x` → 427 passed, 69 deselected (99 s). No geo test is in the SLOW list in `tests/conftest.py`,
so the geo red-team tests ran in the fast set. The geo registry has only `wikipedia_geo` and
`gdelt_geo`, so "press only" (all rows from `gdelt_geo`) is the same as "no Wikimedia reader rows"
for every real country.
