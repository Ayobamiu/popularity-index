# Logbook: b-rt-fix-timing-v2 — month-end + late-data red-team fixes

**Date:** 2026-11-07  
**Task:** Build owner-approved month-end (option B) and late-data (Q-LD1/Q-LD2 option b) fixes.  
**Decision:** `decisions/redteam-fixes.md`. No Sybil / split / operator-voting work.

## What changed

### Month-end (option B)

- Added `popindex.index.MONTH_DAYS`, `month_change_windows`, and `month_changes` —
  `period_score(D−29…D) − period_score(D−59…D−30)`.
- Wired that helper everywhere `month_change` is produced:
  - `popindex/queries.py::day_trend_rows`
  - `popindex/__main__.py::rank_rows` (delegates to `day_trend_rows`)
  - `popindex/update.py::_latest_payload` (passes observations through)
- Updated METHOD.md "CLI trends".
- Strengthened `tests/redteam/test_r2_month_end_pump.py`: live `month_change` now
  carries the measured option-B caps (formerly metric 2) as primary assertions;
  A3 `< 0.15` / not-top-10 is only a floor. Docstring records what changed.
  Renamed the three-day case to match option-B behaviour (three days can move
  the window mean, still inside the defence bound).
- Pointed `tests/redteam/test_real_platform_pump.py` at `month_changes`.

### Late data (option b)

- **Q-LD1:** `_fetch_day` keeps the last value per person-day (no summing) and
  returns a duplicate count; the run report / log records `n_duplicates`.
- **Q-LD2:** people present on day `d−1` but absent on day `d` get explicit
  `missing` rows; days with outstanding person-level missings are retried for
  30 days via `_plan_targets(..., missing_days=…)`. Scores unchanged (fold of
  `missing` still yields no value).
- Strengthened `tests/redteam/test_r2_late_data.py` C2 and D from open-hole
  assertions to defence assertions.

## Not built

- Sybil swarm / noisy-split / operator-voting (deferred to W4 per decision).
- Scoring-side coverage cutoffs (Q-LD2 option c).
- Any edit to `tests/acceptance/` or `popindex/types.py`.

## Assumptions

- `queries.py` did not previously compute `month_change`; it now owns
  `day_trend_rows` so all three named modules use the shared helper.
- Partial-day missings key off people valued on calendar `d−1` in the folded
  store (matches the research wording), not the full universe.
- Cache hits report `n_duplicates=0` (duplicates already collapsed at write).

## Verification

- Fast set: `uv run pytest -m 'not slow' -q -x -p no:cacheprovider` → **362 passed**, 69 deselected (~105 s)
- Full suite: `uv run pytest tests -q -p no:cacheprovider` → **431 passed** (~10.4 min)
- Frozen contract: `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` → OK
- Attempt-2 reviewer note: month-end tests keep the measured option-B caps (≤0.011 / ≤0.008 / ≤1/30 / ≤2/30 / ≤0.06 and ranks ≥20) as **primary** assertions on the live `month_change`; `< 0.15` / not-top-10 is only an A3 floor on top of those.
