# Month-end pump fix for `month_change` (needs owner decision)

**Status: proposal only. Nothing has been built. `popindex/index.py` and the `rank` CLI are
unchanged.** The owner must choose an option before anyone implements it. The answer goes in
`decisions/month-change.md`.

**In one plain sentence:** today the 30-day trend compares only two single days, so pumping a person
on one platform for one day (or keeping them off a platform 30 days earlier) fakes a big rise. Should
the trend compare this 30-day period with the previous one instead?

## Problem (measured, redteam/round2/rt-month-end.md)

`month_change = score(D) − score(D−30)` (popindex/__main__.py::rank_rows; METHOD.md "CLI trends").
On committed real data (D = 2026-09-30, 210 people, 4 platforms), across mid-table targets ranked
#80, #105 and #130:

| Attack (budget) | `month_change` gain | rank by `month_change` |
|---|---|---|
| 1e6× pump, one platform, day D only (1 platform-day) | up to +0.297 | #175 → #8 |
| Withhold from one platform on D−30 (1 platform-day, free) | up to +0.221 | #107 → #7 |
| Both, all four platforms (8) | +1.093 | → #0 (+0.995, scale maximum) |

The research plan's success threshold was +0.15 (research/v2/W9-W10-redteam.md, A3). The period
score is safe: one platform-day adds ≤ 1/90 to it, and withholding on D−30 changes it by exactly 0.

## Options

| | Option | Cutoff? | One-platform-day gain (measured) | Cost / risk |
|---|---|---|---|---|
| A | **Keep the two-point trend**, and document it as "not manipulation-resistant". | none | +0.297 | No work. Breaks SPEC criterion 3 for the trend column. |
| B | **30-day window means (recommended):** `period_score(D−29…D) − period_score(D−59…D−30)` | none | +0.010; withholding +0.007; no target enters the top 20 | Slower: a breakout in the last week shows about 1/4 of its size. Changes the meaning to "this month vs. last month". Reuses `period_score`, so routes stay consistent. |
| C | **7-day window means:** `mean(D−6…D) − mean(D−36…D−30)` | none | +0.042; a 3-day all-platform pump still reaches #7 | Faster, but much of the hole stays open. |
| D | **Robust two-point trend**, e.g. a median over the last k days vs. a median k days around D−30 | none, but k is a tuning choice | not measured | Median reacts more slowly to real one-day news. More complex to explain. |

In every option, `day_change` stays as it is. A one-day move is meant to show one day.

## Recommendation

**B.** It is the simplest of the four, since it is one existing function called twice. It needs no
threshold, which keeps SPEC criterion 3 and the "no cutoffs" rule. It turns a one-day manipulation
into 1/30 of its effect, and that is the same bound the period score already has. Real news still
shows at once in `score` and `day_change`.

## If B is chosen: what changes

* `popindex/__main__.py::rank_rows`: `month_change` = difference of the two 30-day `period_score`s.
  This needs observations from D−88 (59 days plus a 29-day memory), and today's data already covers that.
* METHOD.md "CLI trends": new definition.
* `tests/redteam/test_r2_month_end_pump.py` already asserts B's bounds (the third metric). Its
  point-difference assertions keep passing, because they measure `score(D) − score(D−30)` directly.
* `tests/redteam/test_real_platform_pump.py` bounds a full-month pump at ≤ 0.4. Check that it still holds.
