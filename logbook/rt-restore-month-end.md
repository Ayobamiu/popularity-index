# rt-restore-month-end (red team): 2026-11-15

## Task
Final acceptance rejected commit 9182f37 (`fix-month-end-floor` attempt 3): it removed the three-day
top-20 floor (`rank0 >= 20`) and the A3 not-top-10 floor (`_a3_floor`) from
`tests/redteam/test_r2_month_end_pump.py::test_all_platform_last_three_days_period_bound` and left
`rank >= 8` on the index-130 person as the only rank check. Restore the floors on a person chosen by a
population rule, without changing option B.

## Attempt history
- Restore attempt 1: floors on `_mid_table()` (measured #22) and on `_beyond_three_day_reach()[0]`
  (design-bound band, measured #87). Repeats two rejected patterns from `fix-month-end-floor`:
  lucky median (attempt 2: neighbours reach #11) and design-bound / reachable-places (attempt 1).
- Restore attempt 2 (this): replace both with the bottom-quartile population rule the three-day
  sweep supports for every member.

## Measured (HEAD, after GDELT P)
Every person from baseline month_change index 20 down was attacked with the three-day all-platform
pump (`scripts/measure_month_end_floor.py` / in-worktree sweep):
- Largest gain +0.0836 (< 3/30 = 0.1).
- Median `_mid_table()` (idx 105): +0.0525 → **#22**; neighbours at 95/108/115 → **#11**.
- Design-bound band (gap > 3/30, idx ≥ 181, 29 people): best **#46** (holds only by the gain cap).
- Bottom quartile (idx ≥ 157, 53 people): best **#27**, **0 in top 20**, 0 in top 10. Hardest member
  Q142794 (idx 157): +0.0463 → **#59**. Shallowest start with 0 in top 20 is idx 145.
- Bottom half: no one in the top 10 (best #11). 11 of 105 reach #11–#19 (all above the quartile cut).
- Index 130 (Q43252, idx 42): +0.0602 → #8.

## Can option B be tightened? (route i)
No. Option B is a fixed formula (decisions/redteam-fixes.md item 3); its guarantee for k pumped days
is gain ≤ Σ(1 − s_d)/30 ≤ k/30, already asserted. Any tighter cap would change the method. Not needed:
the floors hold on the bottom-quartile population.

## Change (attempt 2)
- `test_all_platform_last_three_days_period_bound`: on `_bottom_quartile()[0]` asserts every
  `_three_day_bounds` + `rank0 >= 20` + `_a3_floor`; on index 130, every `_three_day_bounds`.
  No `>= 8` remains in it.
- New helper `_bottom_quartile()`: bottom quartile by baseline option-B month_change. Removed
  `_beyond_three_day_reach()` (design-bound / reachable-places). Mid-table stays for pump-D only.
- `test_all_platform_last_three_days_bottom_half_sweep`: keeps 3/30 + A3 for all 105 and **adds**
  `rank0 >= 20` for each bottom-quartile person (strengthened; population-supported).
- Index 130's `rank0 >= 8` stays only as `test_all_platform_last_three_days_index130_rank_regression`.
- No other assertion changed. popindex/, tests/acceptance and popindex/types.py are untouched.

## Decision
decisions/month-end-floor.md, section "Revision: three-day floors restored" (delegated, owner standing
rule 2026-11-09; attempt 2). Choice: bottom quartile over lucky median or design-bound band.

## Docs
redteam/REPORT.md R2-3, research/v2/final-gaps.md (§4 notes + §6 rows), METHOD.md,
research/v2/SUMMARY.md, docs/v2-tools.md, scripts/measure_month_end_floor.py.

## Tests
- `uv run pytest tests/redteam/test_r2_month_end_pump.py -q`: **40 passed** (94 s).
- `uv run pytest -m 'not slow' -q`: **623 passed**, 74 deselected (119 s).
- Assertion check: period-bound body has `>= 20` and `_a3_floor`, no `>= 8`.
- Frozen contract: `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` exits 0.
- Full suite not run (it runs at acceptance).
