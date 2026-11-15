# 2026-11-07 rt-late-data: red team R2 A7, late-data and backfill games

**Task.** Attack the daily update offline: withhold-then-backfill, post-publication revisions,
future-dated and duplicated rows, partial days, mid-run kills, and old-vintage replay. Measure the
effect on published scores and on as-of reproducibility.

**Did.**
- Built a scripted in-memory source (2 platforms, 6 people) and ran 13 attacks through
  `update.run`, fully offline.
- Found and fixed 3 update/storage holes:
  - E1: an orphan vintage after a kill made `verify_vintages` fail for good.
  - E2: stale derived partitions after a kill, so the published index disagreed with `--as-of`.
  - F2: a backdated `--date` rewrote as-of history.
- Confirmed that all 3 fixed tests fail on the old `update.py`.
- Wrote `redteam/round2/rt-late-data.md`, `tests/redteam/test_r2_late_data.py`,
  `research/v2/redteam-fixes/rt-late-data.md` (needs owner decision), the docs/daily-update.md
  resume notes, and a REPORT.md pointer.

**Open.** Q-LD1: should duplicated rows be summed? Q-LD2: should partial days count as 0? Both need
an owner decision. Scoring is untouched.

**Assumptions.** The attacker controls one source's responses, not the repo. Hand-planted files
(F3) are only detected, and the E1 repair adopts them with `recovered: true`.
