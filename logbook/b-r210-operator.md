# Logbook: b-r210-operator (G-9 part 1: close R2-10 suffix-feed hole)

Date: 2026-11-14. Role: builder.

## Decision basis

- Owner-approved W4 ([decisions/w4-weights.md](../decisions/w4-weights.md)): weight splits equally per **declared operator**; every new platform, kind, and operator is human-reviewed at admission.
- R2-10 C7-C9 showed the hole: `w4weights._declared` inherited kind/operator from any name `<admitted>_<suffix>`, so unreviewed feeds (`wikipedia_s0`, `gdelt_mirror`) shared an operator slot with no admission. `update._scored_names` also scored any store manifest name with no plugin/registry row.
- No new owner decision: closing the hole implements the existing admission rule. Idea: a source nobody admitted never carries weight, whatever its name.

## What changed

- `popindex/w4weights.py`: `_declared` looks up the **exact** registry name only. Weight units still split on the declared operator (Q4 a). Unreviewed → `None` → weight 0.
- `popindex/update.py`: `_scored_names` drops store names with no plugin and no registry row.
- `METHOD.md`: dropped the suffix-inheritance sentence; noted exact-name admission and per-operator split.
- Red-team R2-10 C7-C9 tests flipped from "attack works" to "attack fails" (`test_r2_retest.py`); `redteam/REPORT.md` marked C7-C9 **fixed**.
- Harness adjustments (not weakened bounds): noisy-split and Wikipedia language-edition tests admit pieces under the same declared operator via `R.admitted` (the W4 defence, not name-prefix inheritance). `test_w4weights` asserts unreviewed suffixes get no declaration; same-operator Sybil declares the operator explicitly. CLI as-of harness passes `demo-gap` in the sources map so store-only orphans stay out of production scoring.

## Verification

- `uv run pytest -m 'not slow' -q` → 580 passed.
- `uv run pytest tests/redteam -m 'not slow' -q` → 245 passed.
- Frozen v1 contract untouched (`tests/acceptance/`, `popindex/types.py`).
- Worker could not write the shared git refs from this sandbox; Cortex lands the commit. `redteam/REPORT.md` C7-C9 points at the commit that includes this logbook file.

## Later tasks must know

- C7-C9 closed. Remaining R2-10 opens: F1 / F1c / C2-C5 (admission checklist), M3/M4 (withhold previous window), L3/L4 (partial days / backfill).
- Edition / split harnesses that replace a platform with `name_0..` must admit those names under the same operator; unreviewed suffix names get zero by design.
