# Decision: admission keys on the exact registry name (G-9 / R2-10 C7–C9)

**Delegated decision (owner standing rule 2026-11-09)**

**Date:** 2026-11-14
**Task:** recorded after `b-r210-operator` (`e53bcd5`); cited by `fix-slow-redteam-regressions`
**Builds on:** [decisions/w4-weights.md](w4-weights.md) — Q4 (a) (within a kind, weight splits equally
per **declared** operator; exact copies merged) and the owner-approved admission rule (every new
platform, its declared kind, and its operator are human-reviewed at admission, never a daily step).
**Evidence:** R2-10 C7–C9 in [redteam/REPORT.md](../redteam/REPORT.md); build log
[logbook/b-r210-operator.md](../logbook/b-r210-operator.md).

## Why this is delegated, not an owner question

The owner already required human review at admission and equal split per declared operator. What was
left is how a source name is matched to an admitted registry row. None of the options below breaks
SPEC.md's three criteria, changes the frozen v1 contract, drops a W1–W11 workstream, or changes what
the index measures. So under the standing rule this is decided here, not asked.

## Problem (measured)

Before G-9, `popindex/w4weights._declared` treated any name `<admitted>_<suffix>` as a route of that
platform and inherited its kind and operator. Unreviewed feeds (`wikipedia_s0`, `gdelt_mirror`,
`wikipedia_0..k-1`) therefore shared an admitted operator's weight slot with no human review.
R2-10 C7–C9 measured the hole: suffix-named Sybils split Wikipedia's 0.25 slot and lifted a mid-table
target; a pumped `gdelt_mirror` took 0.125. That contradicts the owner's admission rule.

Q4 (a) alone does not settle matching: it says how weight splits **once** kind and operator are
declared; it does not say whether a suffix name may claim that declaration without a registry row.

## Options

| Option | Trade-offs |
|---|---|
| **1. Keep prefix inheritance** (`<admitted>_<suffix>` inherits kind/operator) | Convenient for test harnesses and edition/route names. But any unreviewed suffix steals a share of an admitted operator's slot (R2-10 C7–C9), so admission review is bypassed by naming. |
| **2. Exact registry name only** (unreviewed → weight 0) | A source nobody admitted never carries weight, whatever its name. Honest multi-piece routes (editions, noisy splits under one operator) still work when each piece is **explicitly admitted** under the same declared operator — that is Q4 (a) as written. Cost: harnesses and future multi-feed plugins must register each feed name. |
| **3. Allowlist of route suffixes in `sources.toml`** | More flexible than (2) for known editions. Adds a second admission path and a maintenance surface; a typo or overly broad pattern reopens the hole. |

## Choice

**Option 2.** Built in `popindex/w4weights._declared` (exact `reg.get(source)` only) and
`popindex/update._scored_names` (drop store names with no plugin and no registry row). METHOD.md
states exact-name admission. R2-10 C7–C9 tests assert unreviewed suffixes get weight 0.

**The idea in one plain sentence:** a source nobody admitted never carries weight, whatever its name;
pieces that share one operator must each be admitted under that operator, not guessed from a suffix.

## What this allows

- Unreviewed or suffix-only names get declaration `None` and weight 0 next to admitted sources.
- Split / edition / mirror harnesses that model a same-operator attack must admit each piece name
  under the parent platform's declared `(kind, operator, measure)` (e.g. via `R.admitted`).
- Red-team pins that assumed prefix inheritance must be re-measured under the admitted same-operator
  model; bounds may tighten, never loosen without a further recorded method change.

## What this does not allow

- Reintroducing prefix inheritance as the production matching rule (option 1).
- Treating Q4 (a) alone as permission for unreviewed suffix names to inherit an operator slot.
- Changing the frozen v1 contract (`tests/acceptance/`, `popindex/types.py`).
- Changing how weight splits among **declared** operators (still Q4 a + lone-operator half share in
  [decisions/w4-single-operator-kind.md](w4-single-operator-kind.md)).
