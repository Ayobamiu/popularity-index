# rt-restore-alias-split (red team): 2026-11-15

## Task
Final acceptance rejected two weakened red-team tests. Restore (1) the alias-hijack joint-only victim
bound and (2) the split-under-floor absolute gain caps 11 (wikipedia-3-0.5) and 5 (bluesky-10-0.75).
Attempt 3 of 3: reviewer rejected attempt 2 for raising other red-team ceilings in
`test_r2_retest.py` (many-sources `0.0574 → 0.0578`, wikipedia-10 exact pin `6 → 7`).

## (1) Alias hijack, `tests/redteam/test_r2_alias_hijack.py`
- Restored `rank0(obs, star) <= joint_rank(star, client)`.
- Like-with-like: with the client's attacked GDELT counts held fixed, zeroing the star only hurts.
- Re-measured: holds in all 9 cases. `max(joint, zero)` removed.

## (2) Split under floor, `tests/redteam/test_r2_split_under_floor.py`
- Absolute gains under mean-of-percentiles were 14 / 7 (noise only; k=1 control 17 / 13).
- Tried and rejected: relative-only caps; plain upper median (raised retest ceilings); plain lower
  median (language-split k=2 τ 0.84 < 0.88, because lower median of a pair is the min); raw-value
  pooling (absolute gains stayed 14 / 7).
- **Method change** ([decisions/rt-split-floor-gain.md](../decisions/rt-split-floor-gain.md),
  delegated): `collapse_operator_percentiles` / `_operator_rank_cell` — lower median for n≥3, mean
  of the pair for n=2. Live registry = one source per operator → committed scores unchanged.
- Absolute assert restored with gain_max **11** and **5**. Measured on `full_load`: 4, 5, 10, 5, 2, 3.
- `test_r2_retest.py`: wikipedia-10-0.25 exact pin **kept at 6**; bluesky tightened 8 → 5;
  many-sources gain ceiling **kept at `0.0574 + TOL`**; rank pin 95 → 94.
- Language-split floors in `test_real_copy_split.py` still pass.

## Docs
`METHOD.md` Step 3 under W4; `redteam/REPORT.md` R2-2 and R2-8; `research/v2/final-gaps.md` §6;
`docs/v2-tools.md` decision row.

## Tests
- Targeted red-team + w4weights, then `uv run pytest -m "not slow" -q`.
- Acceptance string checks from the task brief.
