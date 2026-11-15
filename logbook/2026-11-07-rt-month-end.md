# Logbook: rt-month-end, Red team R2: last-day-of-month pump on month_change (2026-11-07)

## What was tried
- Read `popindex/__main__.py::rank_rows` (month_change = score(D) − score(D−30), a missing day = 0),
  METHOD.md "CLI trends", `tests/redteam/_real.py`, `test_real_platform_pump.py`, and A3 / R2-4 in
  research/v2/W9-W10-redteam.md.
- On committed real data (D = 2026-09-30, D−30 = 2026-08-31), targets at September ranks 80/105/130:
  - 1e6× pump on one platform and on all platforms, on the last 1, 2 and 3 days;
  - withholding the target from one or all platforms on D−30;
  - pump and withhold combined.
- Measured the month_change gain, the month_change rank, the daily rank on D, and the September
  period-score gain, per platform-day of budget (`scripts/redteam_month_end_sweep.py`).
- Measured a cutoff-free defense, 30-day window means (and a 7-day variant), under the same attacks
  (`scripts/redteam_month_end_defense.py`).
- Wrote `tests/redteam/test_r2_month_end_pump.py` (37 cases, ~65 s). It asserts the measured worst
  cases and the defense's bounds.

## What was learned
- The attack succeeds on month_change. One platform-day gives up to +0.297 (#175 → #8 by
  month_change). Withholding on D−30 gives up to +0.221 (#107 → #7) and costs nothing. Combined on
  all platforms it reaches +0.995 (the scale maximum).
- Pumping more days than D adds nothing to month_change, so the best attack is the cheapest one.
- The period score holds: ≤ 1/90 per platform-day, and withholding on D−30 changes it by exactly 0.
  A single-platform pump never enters the daily top 20 (best #27).
- 30-day window means cut every gain about 30× (one platform-day: +0.010, no top-20 entry). The
  7-day means keep much of the hole open.

## Decisions / hand-offs
- The fix is a method change, written up as "(needs owner decision)" in
  research/v2/redteam-fixes/rt-month-end.md. The recommendation is option B (30-day window means).
  The answer goes in `decisions/month-change.md`.
- `popindex/index.py`, the rank CLI, tests/acceptance/ and popindex/types.py are untouched.
