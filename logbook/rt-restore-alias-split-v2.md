# rt-restore-alias-split-v2 (red team): 2026-11-15

## Task
Salvage attempt 4 of `rt-restore-alias-split` (branch `cortex/popularity-index-v2/t/rt-restore-alias-split-4`),
which the reviewer rejected for two loosenings: (1) `TARGET_BEST[10]` lowered 72 → 71 in
`tests/redteam/test_r2_split_under_floor.py`; (2) the METHOD.md month-end three-day Known-limits
text rewritten back to the rejected "index-130, rank >= 8" story.

## What I did
1. Took attempt 4's tree onto 41d712c (it is a direct child of 41d712c; files checked out, no redo).
2. **METHOD.md:** restored the 41d712c version, then re-applied only attempt 4's operator-rank-signal
   hunk (Step 3 under W4). `git diff 41d712c -- METHOD.md` now shows only that hunk; the month-end
   three-day text (rank >= 20 + A3 on the hardest bottom-quartile person) is byte-identical to 41d712c.
   `tests/redteam/test_r2_month_end_pump.py` untouched.
3. **Pooling rule:** measured nine rules for a multi-source operator's rank signal against every
   constraint at once (table in [decisions/rt-split-floor-gain.md](../decisions/rt-split-floor-gain.md)).
   Only the trimmed mean that drops `n // 3` from each end satisfies all of them. Shipped it in
   `popindex/w4weights._operator_rank_cell` (no n=2 special case needed: n // 3 = 0 → mean of the pair).
   Decision file rewritten (delegated decision, options, trade-offs, choice, one sentence).
4. `TARGET_BEST = {5: 72, 10: 72}` (measured 72 / 72).
5. Docs: METHOD.md, redteam/REPORT.md (R2 split-floor entry), docs/v2-tools.md, research/v2/final-gaps.md.

## Every numeric red-team bound changed vs 41d712c (`git diff 41d712c -- tests/`)
| file / cell | 41d712c | now | direction |
|---|---|---|---|
| split_under_floor BOUND wikipedia-3-0.5 gain | 14 | 11 | tighter |
| split_under_floor BOUND bluesky-10-0.75 gain | 7 | 5 | tighter |
| split_under_floor (new) score-space move ≤ share_max + SLACK | — | added | new assertion |
| split_under_floor TARGET_BEST | {5: 72, 10: 72} | {5: 72, 10: 72} | equal |
| retest noisy split wikipedia-5-0.25 exact gain | 9 | 8 | tighter |
| retest noisy split wikipedia-10-0.25 exact gain | 6 | 5 | tighter |
| retest noisy split bluesky-10-0.75 exact gain | 8 | 5 | tighter |
| retest many-sources `r == 95`, gain ≤ 0.0574 + TOL | 95 / 0.0574 | 95 / 0.0574 | equal |
| alias_hijack victim bound | ≤ max(joint, zero) | ≤ joint, and ≤ same-client star-at-zero | tighter |
| test_w4weights | — | new unit test for the rule | new |

Other four split caps (6, 8, 4, 5) unchanged. Measured split gains under the shipped rule (dict
order): 4, 4, 10, 4, 2, 3.

## Tests
- `uv run pytest -q` on test_r2_split_under_floor, test_r2_alias_hijack, test_r2_retest,
  test_r2_month_end_pump, test_w4weights; test_real_copy_split (10 passed).
- `uv run pytest -m 'not slow' -q`.
