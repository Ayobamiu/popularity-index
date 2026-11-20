# Logbook: rt-weight-gaming-v2, Red team R2: weight gaming against proposed type-weight schemes (2026-11-07)

## What was tried
- Read SPEC.md, METHOD.md, research/v2/w4-weights.md (Options A/B/C, the type → operator →
  source tree, owner questions), A6 and attack-plan row R2-5 in research/v2/W9-W10-redteam.md, and
  redteam/REPORT.md round 2.
- Built `tests/redteam/_weightgame.py`, test-only prototypes of the schemes. N is naive one vote
  per source. A is fixed shares. B is equal per type with operator slots and exact-copy merge.
  Bsrc is B with source slots. Bpin is B with an owner-pinned active-type list. C is PCA type
  shares, and Cfrz is C frozen. Steps 1–2 are reused from `popindex.index` without modification;
  only the weights are swapped. World: seeded, 60 people, 30 days, 6 platforms in 3 types.
- Ran four attack families: G1 fakes/mirrors in the client's type, G2 type mislabelling and type
  creation, G3 splits with honest or lying operators, and G4 steering PCA type shares.
  Grid script: `scripts/redteam_weight_gaming.py` → `redteam/round2/weight-gaming-grid.txt`.
- Wrote `tests/redteam/test_r2_weight_gaming.py` with 32 cases. Each asserts the resistant
  scheme's exact invariant or analytic bound and pins the measured failure of the weak scheme.

## What was learned
- Type sharing (A/B) keeps the attacked type's weight exactly fixed under fakes, mirrors and
  splits. Naive per-source weighting fails at k = 1 (type weight +14%, client +4 places; k = 50 → #2).
- New hole in B as worded in w4: "a new type joins automatically at 1/T". One fake feed declaring
  an empty type takes 1/4 of all weight (#30 → #19). Pinning the active-type list by owner decision
  (Bpin) closes it, and a liar who declares an inactive type loses weight.
- Relabelling into a thinner *active* type pays under every type scheme (B: #30 → #24). Lying
  about operators turns B into per-source-within-type (#30 → #24 at k = 5). Both need admission
  review of the declared type and operator.
- Within-type Sybils still gain (B, k = 5: +6 places). That is bounded (#19 for any k) but the R2-5
  target "gain ≤ 1 rank" is not met for k ≥ 3. Only admission can close this (Douceur).
- PCA type shares move with attacker data (10 noise feeds: rival type −17%), but in this
  three-type world the rank effect was nil. Freezing helps only if the fit window is clean.

## Dead ends
- The first split prototype divided the client's count across shards too, and that *hurt* the
  client (noisier shards). Fixed by letting the operator list the client at full count in every
  shard (`favour=True`), which is the realistic adversarial choice.
- Consensus-copy fakes alone barely move PCA shares (social .338 → .346 at k = 5). Sabotaging a
  rival type with noise feeds is the stronger lever.

## Notes for later tasks
- Nothing in `popindex/` or METHOD.md changed. If the owner adopts B, the builder should add the
  pinned type list and the operator/type admission check, and re-run this test against the real
  implementation (swap the prototype for the real weights).
- The test runs in about 1.5 s (32 cases; measured in attempt 2).

## Attempt 2
- Attempt 1 timed out while waiting for the full test suite, after all files were written. Attempt 2 re-ran
  `tests/redteam/test_r2_weight_gaming.py` (32 passed, 1.3 s), the full `uv run pytest tests -q`, and the
  frozen-contract and unchanged-`popindex`/METHOD.md checks. No content changes beyond this note.
- Result: full suite 335 passed in 623 s (the slowness comes from older tests, not this one). Contract checks OK. The diff only adds files under tests/; no existing test changed.

## Attempt 2 of rt-weight-gaming-v2-4 (2026-11-07)
- The previous attempt timed out while waiting for the full suite. All files were already written, so this attempt only re-verified them:
  this test 32 passed (0.8 s); fast set 291 passed, 44 deselected (162 s); full suite `uv run pytest tests -q`
  335 passed (558 s), exit 0. Frozen-contract and unchanged-`popindex`/METHOD.md checks OK.
