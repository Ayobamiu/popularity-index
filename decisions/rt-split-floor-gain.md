# Decision: operator rank signal (restore split-under-floor absolute gain caps)

**Date:** 2026-11-15
**Task:** `rt-restore-alias-split` (attempts 3–4), rule replaced by `rt-restore-alias-split-v2` (salvage of attempt 4)
**Status:** Delegated decision (owner standing rule 2026-11-09). Refines W4 Q4 a scoring for
multi-source operators; no change to kind shares, admission, or the Definition's plain-language idea.
**Builds on:** [w4-weights.md](w4-weights.md) Q4 a (split per declared operator),
[exact-name-admission.md](exact-name-admission.md), [w4-single-operator-kind.md](w4-single-operator-kind.md)
(each operator 0.25 today), [w3-names.md](w3-names.md) / [w3-context-gdelt.md](w3-context-gdelt.md)
(GDELT under P, which moved mid-table density).

## Problem (measured)

`tests/redteam/test_r2_split_under_floor.py` caps the largest absolute rank gain of anyone after an
admitted same-operator noisy split vs the honest baseline (`max(base.index − after.index)`). After
GDELT went to policy P (`b-g3-gdelt`, `cdb53de`) two caps were raised: wikipedia k=3 σ=0.5 from 11 to
14, bluesky k=10 σ=0.75 from 5 to 7. Final acceptance rejected that as a weakening.

Earlier attempts on this task:

1. Cap only split-vs-unsplit-same-noise (relative) while absolute gains stayed 14 / 7 — rejected:
   not strictly tighter than absolute ≤11 / ≤5.
2. Plain upper median of same-operator percentiles restored absolute caps but raised other red-team
   ceilings (retest wikipedia-10-0.25 exact pin 6 → 7; many-sources gain ceiling 0.0574 → 0.0578) —
   rejected.
3. Plain lower median keeps the wikipedia-10 fingerprint at 6 and the absolute caps, but makes the
   lower median of a two-source operator equal the **min**, which drops language-edition Kendall τ
   for k=2 below the existing `>= 0.88` floor in `test_real_copy_split.py` — not acceptable.

Re-measured on today's data (seed 1), **mean** of same-operator percentiles (the then-live blend):

| case | abs gain (mean blend) | k=1 same-σ abs gain |
|---|---|---|
| wikipedia 3 0.5 | **14** | 17 |
| bluesky 10 0.75 | **7** | 13 |
| wikipedia 5 / 10 0.25 | 4 / 7 | 8 / 8 |
| wikipedia 10 0.1 / 0.15 | 2 / 3 | 3 / 5 |

Root cause: **noise inside one operator slot, not an extra-weight exploit.** Pieces already share one
0.25 slot. Averaging k independent noisy percentiles moves people in the dense mid-table GDELT-P left
behind; the same noise without splitting (k=1) moves someone further.

## Options

1. **Keep absolute caps at 14 / 7.** Raised ceiling. Rejected by acceptance.
2. **Relative-only caps (attempt 1).** Rejected by reviewer.
3. **Upper median of percentiles (attempt 2).** Absolute caps met; other red-team ceilings rose.
   Rejected.
4. **Plain lower median.** Absolute caps and wikipedia-10 pin met; language-split k=2 τ floor
   broken (min-of-pair). Rejected.
5. **Pool raw values before percentiles (sum / mean / geomean).** Language split fine; absolute
   gains stay 14 / 7. Rejected.
6. **Lower median for n≥3, mean of the pair for n=2 (attempt 4).** Caps met (4, 5, 10, 5, 2, 3),
   wikipedia-10 retest pin 6, but the k=10 split target lands at index **71**, so `TARGET_BEST[10]`
   had to drop 72 → 71, and the many-sources rank pin moved 95 → 94 (one place better for the
   attacker). Rejected by the reviewer as a loosening.
7. **Trimmed mean: drop `n // 3` from each end, average the rest (chosen).** One rule with no
   special case: n=1 itself, n=2 the mean of the pair, n=3 the median, n=5 the mean of the middle
   three, n=10 the mean of the middle four.

### Every rule tried on today's data (`full_load`, seed 1; measured 2026-11-15)

Split-under-floor caps in the test's dict order (wiki 5 0.25 / wiki 10 0.25 / wiki 3 0.5 /
bluesky 10 0.75 / wiki 10 0.1 / wiki 10 0.15) are **6 / 8 / 11 / 5 / 4 / 5**; `TARGET_BEST` must stay
≥ 72 for k = 5 and 10; the 41d712c retest pins are wiki-5 = 9, wiki-10 = 6, bluesky = 8, many-sources
r = 95 with gain ≤ 0.0574 + TOL (0.0594). For n=2 every rule except "mean" uses the mean of the pair.

| rule (n ≥ 3) | caps (abs gain) | TARGET k=5 / 10 | retest wiki-5 / wiki-10 / bluesky | many-sources r / gain | all hold? |
|---|---|---|---|---|---|
| mean (pre-task live) | 4, 5, **14**, **7**, 2, 3 | 72 / 72 | 9 / 6 / **8** | 95 / 0.0574 | no (caps 11, 5) |
| lower median | 4, 5, 10, 5, 2, 3 | 72 / **71** | 9 / 6 / 5 | **94** / 0.0577 | no (TARGET, r) |
| upper median | 4, 4, 10, 4, 3, 3 | 72 / 73 | 9 / **7** / 5 | 96 / 0.0577 | no (wiki-10 pin) |
| median (mean of middle pair for even n) | 4, 3, 10, 4, 2, 3 | 72 / 72 | 9 / **7** / 4 | 95 / 0.0577 | no (wiki-10 pin) |
| mean of middle 2–3 values | 4, 3, **14**, 4, 2, 3 | 72 / 72 | 8 / **7** / 4 | 95 / 0.0577 | no |
| trimmed mean, `int(0.1 n)` per end | 4, 7, **14**, **7**, 2, 3 | 72 / 72 | 9 / 5 / 5 | 95 / 0.0576 | no |
| trimmed mean, `int(0.2 n)` or `n // 4` per end | 4, 6, **14**, 5, 2, 3 | 72 / 72 | 8 / 5 / 5 | 95 / 0.0577 | no (wiki-3 14) |
| winsorized mean, 20 % or 25 % | 4, 7, **14**, **6**, 2, 3 | 72 / 72 | 8 / 5 / 6 | 95 / 0.0576 | no |
| **trimmed mean, `n // 3` per end** | **4, 4, 10, 4, 2, 3** | **72 / 72** | **8 / 5 / 5** | **95 / 0.0577** | **yes** |

(Rows in the table are as measured by `/tmp` scripts that swap `_operator_rank_cell` and call the
same helpers the tests use; the chosen row is re-asserted by the tests themselves.)

Language-edition splits (`tests/redteam/test_real_copy_split.py`, k = 2..10, τ ≥ 0.88, top-10
overlap ≥ 8) still pass under the chosen rule (10 passed).

## Choice

Option 7, the trimmed mean that drops `n // 3` from each end. Absolute assert restored:
`max(_gains(base, after).values()) <= gain_max` with gain_max **11** and **5** (the other four caps
6, 8, 4, 5 unchanged); `TARGET_BEST = {5: 72, 10: 72}` as at 41d712c. Retest exact pins re-measured
and every one equal or tighter than 41d712c: wikipedia-5 9 → 8, wikipedia-10 6 → 5, bluesky 8 → 5,
many-sources `r == 95` (unchanged) and gain `<= 0.0574 + TOL` (unchanged). Implemented in
`popindex/w4weights.collapse_operator_percentiles` / `_operator_rank_cell`, called from
`_day_scores` under W4. Live one-source operators are bit-identical, so committed scores do not move.

Trade-offs: the trimmed mean throws away the outer thirds of a multi-source operator's opinion
(fine: they are pieces of one measurement, and any honest multi-source operator's middle still
carries its signal); the `n // 3` cut is a tuning choice measured against today's attack cells,
not derived from theory, and a future multi-source operator may need it re-checked.

**In one sentence:** an operator with several sources speaks with one rank — the average of its
sources' middle third or so of percentiles — so splitting a platform into noisy pieces cannot move
anyone further than the original caps allow.
