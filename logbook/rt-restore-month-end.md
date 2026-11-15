# rt-restore-month-end (red team): 2026-11-15

## Task
Final acceptance rejected commit 9182f37 (`fix-month-end-floor` attempt 3): it removed the three-day
top-20 floor (`rank0 >= 20`) and the A3 not-top-10 floor (`_a3_floor`) from
`tests/redteam/test_r2_month_end_pump.py::test_all_platform_last_three_days_period_bound` and left
`rank >= 8` on the index-130 person as the only rank check. Restore the floors on a person chosen by a
population rule, without changing option B.

## Measured (HEAD, after GDELT P)
Every person from baseline month_change index 20 down (190 people) was attacked in turn with the
three-day all-platform pump (`/tmp` sweep; same numbers come from the tail of `scripts/measure_month_end_floor.py`):
- Largest gain is +0.0836 (< 3/30 = 0.1). A person enters the top 20 only when gain > their gap to #20.
- Median `_mid_table()` (Q317343, idx 105, gap 0.0575): +0.0525, rank0 **#22**.
- Band beyond the design bound (gap > 3/30, idx 181–209, 29 people): best rank0 **#46**. Hardest member
  Q55400 (idx 181, gap 0.1002): +0.0505, rank0 **#87**.
- Bottom half: no one in the top 10 (best #11). 11 of 105 reach #11–#19, all within 3/30 of #20.
  Neighbours of the median at idx 95, 108 and 115 reach #11.
- Index 130 (Q43252, idx 42): +0.0602, rank0 #8, unchanged.

## Can option B be tightened? (route i)
No. Option B is a fixed formula (decisions/redteam-fixes.md item 3), and its guarantee for k pumped
days is gain ≤ Σ(1 − s_d)/30 ≤ k/30, which is already asserted. Any tighter cap (per-day cap, median of
days) would change the method, which a delegated decision cannot do. It is also not needed: the floors
hold on rule-chosen targets.

## Change
- `test_all_platform_last_three_days_period_bound`: on `_mid_table()` AND `_beyond_three_day_reach()[0]`
  asserts every `_three_day_bounds` + `rank0 >= 20` + `_a3_floor`; on index 130, every `_three_day_bounds`.
  No `>= 8` remains in it.
- New helper `_beyond_three_day_reach()`: people whose baseline month_change is more than 3/30 below
  #20's (option B's design bound, so they cannot reach the top 20 whatever the data).
- `test_all_platform_last_three_days_bottom_half_sweep`: keeps 3/30 + A3 for all 105 and **adds**
  `rank0 >= 20` for each bottom-half person in the band (strengthened).
- Index 130's `rank0 >= 8` moved to a separate regression pin
  `test_all_platform_last_three_days_index130_rank_regression` (added to SLOW in tests/conftest.py).
- No other assertion changed. popindex/, tests/acceptance and popindex/types.py are untouched.

## Decision
decisions/month-end-floor.md, section "Revision: three-day floors restored" (delegated, owner standing
rule 2026-11-09). Its attempt-3 three-day choice is marked superseded.

## Docs
redteam/REPORT.md R2-3, research/v2/final-gaps.md (§4 notes + §6 rows for 9182f37 and this task),
METHOD.md, research/v2/SUMMARY.md, docs/v2-tools.md, scripts/measure_month_end_floor.py.

## Tests
- `uv run pytest tests/redteam/test_r2_month_end_pump.py -q`: **40 passed** (100 s).
- `uv run pytest -m 'not slow' -q`: **623 passed**, 74 deselected (125 s).
- `uv run python scripts/measure_month_end_floor.py`: band of 29 from idx 181, best #46; targets #22 and #87.
- Frozen contract: `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` exits 0.
- Full suite not run (it runs at acceptance).
