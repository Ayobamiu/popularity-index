# Logbook: fix-slow-redteam-regressions

Date: 2026-11-14. Role: redteam.

## Failures found (full suite)

Command: `uv run pytest tests -q --deselect tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events`

Result before fix: **3 failed, 659 passed, 1 deselected** (~5.3 min). Only failures:

1. `tests/redteam/test_r2_split_under_floor.py::test_split_gain_does_not_exceed_measured_bound[wikipedia-3-0.5]` — max rank gain 59 > 53
2. `...[wikipedia-10-0.1]` — Kendall τ 0.823 < 0.980
3. `...[wikipedia-10-0.15]` — Kendall τ 0.823 < 0.929

No other slow or fast failures.

## Cause commit

**`e53bcd5` / merge `1d84343` (`b-r210-operator`, G-9 part 1).**

`popindex/w4weights._declared` stopped inheriting kind/operator from name prefixes. Unreviewed `wikipedia_0..k-1` get weight 0. The old harness replaced Wikipedia with those suffixes *without* `R.admitted`, so every cell became “delete Wikipedia” (τ ≈ 0.823, max gain 59). Cells with loose v1 pins (e.g. wikipedia-10-0.25 τ ≥ 0.703) still passed; the tight above-floor cells failed.

Recorded method: [decisions/w4-weights.md](../decisions/w4-weights.md) Q4 a + admission; [logbook/b-r210-operator.md](b-r210-operator.md). Not a scoring bug — the test still modeled the pre-G-9 attack.

## What changed

- `tests/redteam/test_r2_split_under_floor.py`: model the live attack (pieces admitted under the same declared operator); assert unadmitted suffixes get W4 share 0; re-measure and **tighten** BOUND / TARGET_BEST (old numbers kept in comments). No skip/xfail/deleted cells.
- `redteam/REPORT.md` R2-2: old → new table and G-9 harness note.
- No changes to `popindex/`, `tests/acceptance/`, or `popindex/types.py`.

## Final acceptance (tail)

```
........................................................................ [ 97%]
....................                                                     [100%]
668 passed, 1 deselected in 305.32s (0:05:05)
PYTEST_EXIT:0
yougov_spearman 0.598149302572145
VALIDATE_EXIT:0
FROZEN_OK2
LOGBOOK_OK
```

Frozen v1 contract untouched. Fast set: 598 passed, 71 deselected.

## Later tasks must know

- R2-2 harness now requires `R.admitted` under the parent operator for any `source_0..k-1` split; unadmitted suffixes are a separate zero-weight assertion.
- `test_r2_retest.test_noisy_split_keeps_one_operator_slot` still pins exact max gains on September-only `load()` (5/7/6); split-under-floor pins use `full_load` (6/8/5 etc.) because RNG order differs with the co-movement trail.
