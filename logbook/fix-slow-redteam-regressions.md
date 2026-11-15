# Logbook: fix-slow-redteam-regressions

Date: 2026-11-14. Role: redteam. Attempt 2 (addresses reviewer reject of attempt 1).

## Failures found (full suite, attempt 1)

Command: `uv run pytest tests -q --deselect tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events`

Result before fix: **3 failed, 659 passed, 1 deselected** (~5.3 min). Only failures:

1. `tests/redteam/test_r2_split_under_floor.py::test_split_gain_does_not_exceed_measured_bound[wikipedia-3-0.5]` — max rank gain 59 > 53
2. `...[wikipedia-10-0.1]` — Kendall τ 0.823 < 0.980
3. `...[wikipedia-10-0.15]` — Kendall τ 0.823 < 0.929

No other slow or fast failures.

## Cause commit

**`e53bcd5` / merge `1d84343` (`b-r210-operator`, G-9 part 1).**

`popindex/w4weights._declared` stopped inheriting kind/operator from name prefixes. Unreviewed
`wikipedia_0..k-1` get weight 0. The old harness replaced Wikipedia with those suffixes *without*
`R.admitted`, so every cell became “delete Wikipedia” (τ ≈ 0.823, max gain 59).

## Attempt 1 (rejected by reviewer)

Re-measured BOUND under an admitted same-operator harness; tightened pins; all 18 split-floor
tests passed; full acceptance green. Reviewer rejected on documentation, not on numbers:

1. Method change was cited as `logbook/b-r210-operator.md` + `w4-weights.md` Q4 (a). Q4 (a) does
   not cover exact-name vs suffix inheritance; a logbook is not a recorded decision.
2. `test_sparse_platform_cannot_be_split_this_way` share pin `<= 0.129` → `<= 0.25` had no cited
   decision; control-test baseline shift was not recorded in REPORT.md.

## Attempt 2 changes

- **New** [decisions/exact-name-admission.md](../decisions/exact-name-admission.md): Delegated
  decision (owner standing rule 2026-11-09). Options (prefix inherit / exact name / suffix
  allowlist), trade-offs, choice = exact registry name only. Idea: a source nobody admitted never
  carries weight, whatever its name.
- `tests/redteam/test_r2_split_under_floor.py`: cite that decision (and w4-weights Q4 a /
  w4-single-operator-kind for the 0.25 share). Sparse/control comments record old → new numbers;
  assert live HN and Wikipedia baseline shares are exactly 0.25 (the pin is the baseline, not a
  looser cap).
- `redteam/REPORT.md` R2-2: cite `exact-name-admission.md`; table for sparse + control old → new
  with decision paths.
- No `popindex/` code changes; frozen v1 contract untouched; no skip/xfail/deleted cells.

## Final acceptance (tail)

```
........................................................................ [ 97%]
....................                                                     [100%]
668 passed, 1 deselected in 312.99s (0:05:12)
PYTEST_EXIT:0
yougov_spearman 0.598149302572145
VALIDATE_EXIT:0
FROZEN_OK2
LOGBOOK_OK
```

Frozen v1 contract untouched. Fast set: 598 passed, 71 deselected. Split-under-floor: 18 passed.

## Later tasks must know

- Cite [decisions/exact-name-admission.md](../decisions/exact-name-admission.md) for exact-name
  vs suffix inheritance; do not treat Q4 (a) alone as covering matching.
- R2-2 harness requires `R.admitted` under the parent operator for any `source_0..k-1` split;
  unadmitted suffixes are a separate zero-weight assertion.
- Sparse HN share pin `<= 0.25` is the live W4 baseline (exactly 0.250000), justified by
  w4-weights Q4 a + w4-single-operator-kind; old v1 pin was `<= 0.129`.
