# R2 / A3: last-day-of-month pump on `month_change`

**Verdict: the attack succeeds against `month_change`. The period score holds.** On committed real
data (Aug–Sep 2026, 210 people, 4 platforms), pumping a mid-table person on **one platform for one
day** (day D) lifts their `month_change` by as much as **+0.297**, taking them from #175 to **#8** when
people are ranked by `month_change`. Withholding them from one platform on day D−30 works the same way
(up to +0.221, #107 → #7) and adds nothing to any score. Both together on all platforms push
`month_change` to +0.995, the top of the scale. The research plan set success at a gain above 0.15
(research/v2/W9-W10-redteam.md, A3), and the attack clears that on its cheapest budget. The September
period score barely moves: one platform-day is worth at most +0.0099 and 0–8 ranks.

A fix needs an owner decision. See
[research/v2/redteam-fixes/rt-month-end.md](../../research/v2/redteam-fixes/rt-month-end.md).
`popindex/index.py` and the `rank` CLI are unchanged.

Regression test: [tests/redteam/test_r2_month_end_pump.py](../../tests/redteam/test_r2_month_end_pump.py)
(37 cases, passing, ~65 s). It asserts the measured worst cases, so it fails if the attack gets stronger.
It also asserts the bounds of the proposed defense.

## Why it works

`popindex/__main__.py::rank_rows` sets `month_change = score(D) − score(D−30)`, and a missing day
counts as 0. The trend depends on **two days only**, so:

* **Pump D.** A 1e6× pump on one platform puts the target at percentile ≈ 1 in that platform's cell
  on day D. Their daily score on D rises by that platform's weight share × (1 − their old percentile).
  For a mid-table person that is 0.03–0.30. The whole gain goes into `month_change` undiluted.
* **Withhold D−30.** A platform that does not report a person gives them 0 there (METHOD.md step 4,
  "deleting yourself from a weak platform cannot help"). That rule protects the score of D−30. It does
  nothing for the *difference*: a lower baseline raises the trend by the same amount. Nothing ranks by
  the score of D−30, so withholding costs the attacker nothing.
* **More days don't help.** Days D−2 and D−1 are not part of `month_change`. Pumping the last 2–3 days
  gives exactly the same trend gain (asserted to 1e-9), while the period score pays for each day. The
  best attack is the cheapest one: one platform, one day.

## Setup

* Data: every registered source, offline (`tests/redteam/_real.py`), from 2026-07-01 to 2026-09-30.
  D = 2026-09-30, D−30 = 2026-08-31. Scores of D and D−30 depend only on their trailing 30 days of
  data (METHOD.md step 3), so the extra July history changes nothing. It only feeds the defense's
  earlier window.
* Targets: September period ranks 80, 105 and 130 (0-based), the same as `test_real_platform_pump.py`.
* Pump: `value × 1e6 + 1e6` on the chosen (platform, day) cells. Withhold: the target's observation
  is deleted from that (platform, day).
* Budget = platform-days touched (a pumped day and a withheld day each count 1).
* The `month_change` rank is out of 210 people, sorted by `month_change`. Baseline: the top-20 cutoff
  is +0.123, the maximum is +0.456.

## Results (measured worst case of 3 targets)

| Attack | Budget | `month_change` gain | best `month_change` rank | daily rank on D | Sept. period gain (rank) |
|---|---|---|---|---|---|
| Pump D, bluesky | 1 | +0.297 (#130) | #8 (#130, from #175) | #48 | +0.0099 (130→122) |
| Pump D, gdelt | 1 | +0.226 (#105) | #5 (#105, from #85) | #27 | +0.0075 |
| Pump D, hackernews | 1 | +0.076 | #34 | #76 | +0.0025 |
| Pump D, wikipedia | 1 | +0.195 (#80) | #9 (#80, from #107) | #38 | +0.0065 |
| Pump last 2 / 3 days, one platform | 2 / 3 | = same as D only | same | same | ×2 / ×3 |
| Pump D, all 4 platforms | 4 | +0.619 | #0 | #0 | +0.0206 (≤ 1/30) |
| Pump last 3 days, all platforms | 12 | +0.619 | #0 | #0 | +0.0594 (130→108) |
| Withhold D−30, gdelt | 1 | +0.221 (#80) | #7 (#80) | unchanged | 0 exactly |
| Withhold D−30, bluesky | 1 | +0.217 (#105) | #6 (#105) | unchanged | 0 |
| Withhold D−30, wikipedia | 1 | +0.194 (#130) | #8 (#105) | unchanged | 0 |
| Withhold D−30, hackernews | 1 | +0.061 | #38 | unchanged | 0 |
| Withhold D−30, all platforms | 4 | +0.530 | #0 | unchanged | 0 |
| Pump D + withhold D−30, all | 8 | +1.093 (→ +0.995) | #0 | #0 | +0.0206 |

Gain per platform-day is best at budget 1: up to 0.297 for a pump and 0.221 for withholding. Extra
days only dilute it (e.g. 0.099 per platform-day for 3 days on bluesky). Which platform works best
depends on the person: it is the one where they rank lowest and which carries the most weight that day.

**Period score of the month.** Bounded as in v1 attack 7 and `test_day_spike.py`: one platform-day
adds ≤ 1/90 (measured ≤ 0.0099), and one all-platform day adds ≤ 1/30. Withholding on D−30 changes
the September period score and the daily score of D by exactly 0 (asserted to 1e-12). Only the trend
is exposed.

**Daily rank on D.** A single-platform pump never enters that day's top 20 (best #27), which meets
A3's second criterion. An all-platform pump makes the target daily #1. As in v1 attack (b), that
looks the same as real news.

## Defense idea (cutoff-free): trend = difference of 30-day window means

Replace the two-point difference with

    month_change(D) = period_score(D−29 … D) − period_score(D−59 … D−30)

This is the mean daily score over the last 30 days minus the mean over the 30 days before. It adds no
threshold, no outlier rule and no randomness. It reuses `period_score`, so it follows the existing
route-consistency guarantee (attack 10): a trend is the same number whether you compute it from the
days or from the two windows. Each day carries weight 1/30, so the gain from any day-level
manipulation shrinks by a factor of 30. Measured under the same attacks:

| Attack | point `month_change` gain | 30-day-mean gain | 30-day-mean rank of the target |
|---|---|---|---|
| Pump D, one platform (worst) | +0.297 | +0.010 | stays ≥ #161 (no top-20 entry) |
| Withhold D−30, one platform (worst) | +0.221 | +0.007 | stays ≥ #161 |
| Pump D, all platforms | +0.619 | +0.021 | ≥ #150 |
| Pump D + withhold D−30, all | +1.093 | +0.036 | ≥ #119 |
| Pump last 3 days, all | +0.619 | +0.059 | #153 / #104 / #85 |

A 7-day-mean variant (`mean(D−6…D) − mean(D−36…D−30)`) was measured too. It is 4–5× more sensitive
(e.g. last-3-day all-platform pump: #191 → #7). It reacts faster to real news, but it opens most of
the same hole again.

Trade-offs, for the owner:

* The 30-day mean reacts slowly. A real breakout in the last week shows about a quarter of its
  size. Sharp news stays visible in `day_change` and in the daily score itself.
* The definition changes the meaning of `month_change` from "today vs. a month ago" to "this month
  vs. last month". METHOD.md "CLI trends" and the rank output contract would need updating.
  The v1 acceptance tests only require the field to exist
  (`tests/acceptance/test_real_world.py:37`), but this is still a method change.

## Residual risk

* **The current CLI stays exposed** until the owner decides. Any third party can buy a top-10
  `month_change` row for one platform-day. Ranking by `month_change` is not a CLI option today: the
  table sorts by score. But a reader sorting the JSON, or a "biggest risers" view, would get it.
* **Withholding has a natural counterpart.** A source gap for one person on day D−30 lowers the
  baseline the same way. No such gap exists in this window, since all four platforms report all
  210 people on Aug 31 and Sep 30. GDELT does have fewer rows overall (136,710 vs. 140,490 on the
  other three, 2025-01 to 2026-10), so gaps occur elsewhere. W5's gap tracking (`update --gaps`)
  should flag D−30 gaps until the trend is fixed.
* **The defense still lets an all-platform pump through at ≤ 1/30 per day.** Like v1 attack (b),
  that is bounded and saturating, and a pump on every platform looks like real news anyway.
* **Not attacked here:** D itself moving (a pump timed to `update --date`). Late-arriving backfills
  that rewrite day D−30 after the fact fall under A7 / R2-6.
