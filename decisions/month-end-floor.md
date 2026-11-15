# Month-end pump: the top-20 floor after policy P

**Delegated decision (owner standing rule 2026-11-09)**: task `fix-month-end-floor`, 2026-11-15 (attempt 2).
Logbook: `logbook/fix-month-end-floor.md`. Red-team entry: `redteam/REPORT.md` R2-3.
Measurement script: `scripts/measure_month_end_floor.py`.

## Question

After policy P went live on GDELT, two slow tests in `tests/redteam/test_r2_month_end_pump.py`
failed their "no top-20 entry by month_change" floor: `test_pump_d_and_withhold_baseline_all_platforms`
(rank 15) and `test_all_platform_last_three_days_period_bound` (rank 8, also under the A3 bar of 10).
Which person should these floors be checked on, so that they protect what they were written to protect,
without changing option B (decisions/redteam-fixes.md item 3) or loosening any bound?

## Root cause (measured): a target-selection artifact

- The target was `month_rank()[130]`, index 130 of the September **period-score** ranking, used as a
  stand-in for "a mid-table person". Before P (commit `2fd095c`) that was Q2388576, at baseline
  month_change **#181** of 210. After P, Q2388576's GDELT September total fell from 203 to 184 and a
  near-tie, Q43252, moved to index 130. Q43252 is at month_change **#42**, 0.024 below #20, and was
  at #43 before P as well. So the test silently swapped from a bottom-of-table person to a near-top person.
- The attack did not get stronger: pump-D + withhold-B +0.034 → +0.031; three days +0.0608 → +0.0602.
- The cross-section did not compress: month_change std 0.0455 → 0.0465.
- No P bug: treating zero rows differently from missing rows is the documented "report 0" rule and has
  the same effect before and after P (max 0.037).

## Sweep (every person from month_change #20 down, attacked in turn)

| attack | start index ≥ 60 | bottom half (≥ 105) | ≥ 160 | anywhere ≥ 20 |
|---|---|---|---|---|
| pump-D + withhold-B, best rank | #20 (0 in top 20) | #31 | #86 | #10 (0 in top 10) |
| three-day pump, best rank | #8 (41 in top 20) | #11 (11 in top 20, 0 in top 10) | #27 | #7 |

## Options

1. **Re-select by period-score index again (e.g. a different index).** Trade-off: the same accident can
   happen again whenever data move; period rank says nothing about month_change position.
2. **Re-select by a rule on the metric under attack: the median person by baseline month_change.**
   Keeps every original assertion (rank ≥ 20, A3, every gain bound) unchanged on that person. Trade-off:
   one person is still one sample. Mitigated by adding sweeps over the whole bottom half.
3. **Tighten the defence** (median of days, per-day cap below 1/30). Trade-off: it changes option B's
   formula, which the owner approved, and breaks "the month is the mean of its days". Not open to a delegated decision.
4. **Pin the breached ranks (≥ 15, ≥ 8) on the index-130 person.** Rejected: it ratifies the accident
   and is the weakening rejected in b-g3-gdelt attempt 1 and in this task's attempt 1.

## Choice

Option 2, plus sweeps:
- Both tests pick `_mid_table()` (median by baseline month_change; Q317343, #105 of 210) and run the
  original assertions on it unchanged: rank0 ≥ 20 and the A3 floor, and every gain, period, W4-pin
  and mechanism bound. Measured: #45 (pump-D + withhold-B) and #22 (three days).
- The index-130 person keeps every gain, period and mechanism bound (and A3 for pump-D + withhold-B).
  Its rank is not pinned.
- New: `test_pump_d_and_withhold_baseline_bottom_half_sweep` asserts, for all 105 bottom-half people,
  gain ≤ 2/30, period ≤ 1/30, no top-20 entry and the A3 floor.
  `test_all_platform_last_three_days_bottom_half_sweep` asserts, for all 105, gain and period ≤ 3/30
  and the A3 floor (no top-10).
- Disclosed, not asserted (it is false under option B): a three-day pump lifts 11 of the 105
  bottom-half people to #11–#19. A day is worth up to (1 − that day's score)/30, so people with low
  daily scores have the most headroom. METHOD.md "Known limits" states this.

No exact pin, xfail or skip was added, no gain bound was loosened, option B and popindex/ are unchanged.

**In one plain sentence:** the test meant to attack a mid-table person, P silently swapped in a near-top
one, so the test now picks the mid-table person by the metric it attacks and also checks the whole
bottom half.
