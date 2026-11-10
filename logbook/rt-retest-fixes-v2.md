# Logbook: rt-retest-fixes-v2 — red team R2 re-attack of W4 weights, month-end and late-data fixes

**Date:** 2026-11-09. **Role:** red team. **Scoring code changed:** none.

## What I did
- Re-ran the existing R2 attack files on the live index (`WEIGHTING = "w4"`): sybil swarm, split under the
  floor, weight gaming G1-G4, month-end pump, late data. All pass unchanged; no test edited or weakened.
- Built read-only attack helpers `tests/redteam/_retest.py` (fake feeds, exact / near copies, and an
  `admitted(...)` context that serves the committed registry plus fake rows in memory to model an
  attacker who passed admission review).
- Measured every attack with `scripts/redteam_retest_measure.py` (W4) and
  `scripts/redteam_retest_month_end.py` (month_change); late-data numbers came from the offline World of
  `test_r2_late_data.py` (must run under pytest: `tests/conftest.py` sets the offline rule-D snapshot;
  outside pytest `update.run` tries the network and hits qlever 429).
- Wrote `redteam/round2/rt-retest-fixes.md`, a summary section in `redteam/REPORT.md`, and
  `tests/redteam/test_r2_retest.py` (65 tests asserting the measured behaviour, ~25 s total, each < 3 s,
  so nothing added to SLOW).

## Findings (numbers in the write-up)
- Closed: Sybil swarm, noisy split, one-operator source stuffing, unpinned-kind mislabel, exact copies,
  data-tuned weights, month-end arbitrage (gain = period gain), pumps before D-59, duplicate amplification.
- Open, admission-guarded: fake operators (up to the kind share), `people` measure claim under an existing
  operator, near copies / cross-kind copies, first fake in a lone-operator kind (0.2).
- Open, no admission needed: suffix-named sources (`wikipedia_x`) inherit an operator slot.
- Open: withholding over the previous window lifts month_change (a trade against the earlier month).
- Open (new): second consecutive partial day writes no missing rows and is never retried after 7 days.

## Notes for later tasks
- `test_r2_split_under_floor.py`'s `platform_share` uses v1 `_source_weights`, not live W4 weights; its
  share bounds describe v1. `test_r2_weight_gaming.py` tests prototypes. Live numbers: `test_r2_retest.py`.
- If an owner decision closes an open item, the matching test in `test_r2_retest.py` will fail on
  purpose; tighten it to the new measured numbers, never loosen.

## Checks
- `uv run pytest tests/redteam -q`: 298 passed.
- Frozen contract untouched (`git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py`).

## Attempt 3 (2026-11-09): re-verification after merging main
- Merged main (b-docs-v11: docs and doc-command tests only; no scoring change). Re-ran everything with no edits:
  `tests/redteam` 298 passed (110 s); fast set 571 passed, 71 deselected; `test_r2_retest.py` 65 passed,
  slowest test 1.64 s, so SLOW is unchanged. Frozen contract matches `contract-v1`. The branch diff against
  main touches only logbook/, redteam/, scripts/ (measurement scripts) and tests/redteam/; nothing under `popindex/` changed.
