# Month-end pump: the top-20 floor after policy P

> **Superseded in part (rt-restore-month-end, 2026-11-15):** the three-day choice below (a
> `rank0 >= 8` pin as the only rank assertion) was rejected at final acceptance as a weakening.
> The three-day top-20 and A3 not-top-10 floors are restored on the bottom-quartile population
> rule; see "Revision: three-day floors restored" at the end. The pump-D + withhold part stands
> unchanged.

**Delegated decision (owner standing rule 2026-11-09)**: task `fix-month-end-floor`, 2026-11-15
(attempt 3; attempts 1–2 rejected). Logbook: `logbook/fix-month-end-floor.md`.
Red-team entry: `redteam/REPORT.md` R2-3. Measurement script: `scripts/measure_month_end_floor.py`.

## Question

After policy P went live on GDELT, two slow tests in `tests/redteam/test_r2_month_end_pump.py`
failed their "no top-20 entry by month_change" floor: `test_pump_d_and_withhold_baseline_all_platforms`
(rank 15) and `test_all_platform_last_three_days_period_bound` (rank 8, also under the A3 bar of 10).
What assertion replaces those floors so they stay at least as protective of what they guarded,
without changing option B (decisions/redteam-fixes.md item 3) or loosening any gain bound?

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

Three-day mid-table neighbours (index → attacked rank0): 95 → #11, 100 → #55, 105 → #22,
110 → #104, 115 → #11, 130 → #59. A single median at #22 with rank ≥ 20 would pass by headroom
luck while neighbours reach #11; the bottom-half sweep therefore cannot honestly assert top-20.

## Options

1. **Re-select by period-score index again (e.g. a different index).** Trade-off: the same accident can
   happen again whenever data move; period rank says nothing about month_change position.
2. **Re-select by a rule on the metric under attack (median by month_change) and put the original
   top-20 floor only on that person.** Works for pump-D + withhold (bottom-half sweep supports
   rank ≥ 20). Fails for the three-day path: neighbours of the median reach #11, so a single-median
   top-20 is not a population rule. Rejected for three-day (attempt 2).
3. **Tighten the defence** (median of days, per-day cap below 1/30). Trade-off: it changes option B's
   formula, which the owner approved, and breaks "the month is the mean of its days". Not open to a
   delegated decision.
4. **Pin the breached ranks on the index-130 person alone, and drop every population check.**
   Weakens the pump-D case where a mid-table / bottom-half top-20 still holds. Rejected as the sole fix.
5. **Split by attack (chosen).** Pump-D + withhold: re-select mid-table by month_change and keep
   rank ≥ 20, with a bottom-half sweep that the population supports. Three-day: on the live
   index-130 person keep every design / W4 / mechanism / A3-gain bound and replace the broken
   top-20 and A3-not-top-10 floors with a measured regression pin (`rank >= measured`, never exact
   equality), following decisions/w4-redteam-repins.md; bottom-half sweep asserts A3 only (no
   top-20), matching what option B actually guarantees.

## Choice

Option 5:

- **`test_pump_d_and_withhold_baseline_all_platforms`:** target `_mid_table()` (median by baseline
  month_change; Q317343, #105 of 210) keeps the original assertions unchanged: gain ≤ 2/30,
  period ≤ 1/30, **rank0 ≥ 20**, A3. Measured #45. The index-130 person keeps every gain bound and
  A3 (measured #15; A3's not-top-10 still holds). Bottom-half sweep asserts no top-20 + A3 for all
  105 (best #31).
- **`test_all_platform_last_three_days_period_bound`:** stays on the live index-130 person. Asserts
  design bound (≤ 3/30), W4 pin (≤ 0.061), mechanism headroom, A3 gain (< 0.15), then
  **`rank0 >= 8`** (measured #8 from baseline month_change #42 after P). No mid-table top-20.
  Bottom-half sweep asserts 3/30 + A3 (no top-10) for all 105; disclosed that 11 of 105 reach
  #11–#19 under option B (METHOD.md).

No gain bound was loosened, no exact-equality pin, xfail or skip was added, option B and
popindex/ are unchanged. Attempt 1's tautological "reachable places" check is not used.

**In one plain sentence:** P swapped a near-top month_change person into index 130, so pump-D keeps
its mid-table / bottom-half top-20 where the population still supports it, and the three-day path
pins the live target's measured rank instead of parking the hard floor on a lucky median.

## Revision: three-day floors restored (rt-restore-month-end, 2026-11-15)

> **Superseded in part (rt-restore-month-end attempt 2, 2026-11-15):** attempt 1 of this restore
> parked the three-day top-20 floor on `_mid_table()` (lucky: neighbours reach #11; same failure
> mode as fix-month-end-floor attempt 2) and on `_beyond_three_day_reach()` (design-bound band;
> same family as the tautological "reachable places" check rejected in fix-month-end-floor
> attempt 1). Attempt 2 replaces both with the bottom-quartile population rule below.

**Delegated decision (owner standing rule 2026-11-09)**: task `rt-restore-month-end` (attempt 2).
Logbook: `logbook/rt-restore-month-end.md`. Measurement: `scripts/measure_month_end_floor.py`.

**Question.** Which people must `test_all_platform_last_three_days_period_bound` hold to the
original floors (`rank0 >= 20` and A3: gain < 0.15, not top 10), chosen by a rule that does not
depend on which person happens to sit at a fixed index, without changing option B, and without
repeating the two rejected patterns (lucky median; design-bound tautology)?

**Measured (after P, HEAD; every person from month_change index 20 down attacked in turn with the
three-day all-platform pump).** Largest gain anywhere +0.0836 (< 3/30). Bottom half (index ≥ 105):
nobody in the top 10 (best #11); **11 of 105 reach #11–#19**. Median (`_mid_table()`, index 105):
+0.0525 → **#22**, but neighbours at 95/108/115 reach **#11**. Design-bound band (gap > 3/30,
index ≥ 181, 29 people): best **#46** — holds by the gain cap, so asserting top-20 there is the
reachable-places pattern. Bottom quartile (index ≥ 157, 53 people): best **#27**, **0 in top 20**,
0 in top 10; hardest member (Q142794, index 157): +0.0463 → **#59**. Shallowest start index with
0 in top 20 is 145. Index 130 (Q43252, month_change #42): +0.0602, #8.

**Can the defence be tightened inside option B?** No. Option B is fully specified
(`period_score(D−29…D) − period_score(D−59…D−30)`, decisions/redteam-fixes.md item 3); its only
guarantee for a k-day pump is gain ≤ Σ(1 − s_d)/30 ≤ k/30, already asserted. A per-day cap, a
median of days or a shorter memory would change the method, so they are not open to a delegated
decision (and are not needed to restore the floors).

**Options.**
1. *Median by month_change only.* Simple; trade-off: neighbours reach #11, so a single-median
   top-20 is luck (rejected as fix-month-end-floor attempt 2 and as restore attempt 1).
2. *Design-bound band only* (gap > 3/30 below #20). Holds by the gain cap; trade-off: asserting
   top-20 on people the gain cap already keeps out of the top 20 is the reachable-places pattern
   (rejected as fix-month-end-floor attempt 1 and as restore attempt 1).
3. *Bottom quartile by month_change (chosen).* A fixed fraction of the table on the attacked
   metric; the three-day sweep supports rank ≥ 20 for every member (best #27), so the floor is a
   population rule, not a lucky person and not a restatement of the 3/30 cap. A3 holds for the
   whole bottom half.
4. *Pin index 130's measured rank (#8) as the only rank check.* Rejected: that is the weakening
   final acceptance refused.

**Choice: option 3.** `test_all_platform_last_three_days_period_bound` asserts, on
`_bottom_quartile()[0]` (hardest person the rule covers), every `_three_day_bounds` (3/30, W4 pin
0.061, mechanism headroom, A3 gain) plus `rank0 >= 20` and `_a3_floor`; and every
`_three_day_bounds` on index 130. `test_all_platform_last_three_days_bottom_half_sweep` keeps
3/30 + A3 for all 105 and adds `rank0 >= 20` for each person in the bottom quartile. Index 130's
`rank0 >= 8` stays only as a separate regression pin
(`test_all_platform_last_three_days_index130_rank_regression`), not as a floor. Nothing was
loosened; option B and `popindex/` are unchanged.

**In one plain sentence:** the three-day top-20 floor sits on the bottom quartile by month_change
— a band the attack cannot push into the top 20 for anyone in it — instead of on a lucky median
or on people the 3/30 gain cap already forbids from reaching #20.
