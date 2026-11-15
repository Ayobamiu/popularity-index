# Logbook: b-w3-escalate (W3: build decided escalation if any, and re-measure)

Date: 2026-11-14. Role: builder. Attempt 2 (this worktree).

## Decision basis

[`decisions/w3-escalation.md`](../decisions/w3-escalation.md) — **Delegated decision (owner
standing rule 2026-11-09):** **do not escalate to L. Policy P stays.**

Measured on the labelled sample (319 usable): L-style proxy lowered ambiguous recall on index
people (0.80 → 0.615) and recall_all (0.50 → 0.385). The 0.50 trigger is mostly other people who
share the name (39/104); recall_all is capped at 0.625 for every option. No pipeline change is
allowed by this decision.

## What changed (docs only; no code)

Assumption: "change no code" in the task brief means leave `popindex/`, parameters, scores and
red-team pins untouched. Disclosure and findings go in METHOD / eval / tools / logbook.

- **`METHOD.md`** ("W3 name matching", Recall floor 0.7): disclosed that relative recall is
  **0.50 < 0.7**; recorded that escalation was declined; added `recall_index` **0.80** [0.687,
  0.879] on the 65 index-person mentions; linked `decisions/w3-escalation.md` and
  `w3-escalation-eval.md`. Sealed-split re-test still owed.
- **`research/v2/results/w3-resolver-eval.md`:** new "Finding (2026-11-14)" under live policy P,
  with precision, recall_all and recall_index on the ambiguous stratum. Measured tables for R/P/B
  unchanged (still the live P numbers).
- **`docs/v2-tools.md`:** same disclosure; table still quotes the pinned CI strings tests check.
- **`research/v2/final-gaps.md`:** G-3 note updated (escalation settled; context-matching remains).

## What did not change

- No edits to `popindex/resolve.py`, `popindex/names/policy.py`, or any pipeline / scoring code.
- P `parameters_sha256` `08f55cd3a0a03ad2fc90eb2cdf3697a7423215e6dcf4bf64ac67c011cf495f37` unchanged.
- Scores, Wikipedia redirect wiring, frozen `tests/acceptance/` and `popindex/types.py` untouched.
- No red-team test re-pinned or weakened.
- Daily update still needs no human input.

## Re-measure

Under live policy P the labelled-sample numbers are the committed resolver-eval figures (no
parameter change, so no re-run was required to refresh them):

| slice (P) | precision | recall_all | recall_index |
|---|---|---|---|
| overall | 82.3% [76.9, 86.6] | 78.9% [73.4, 83.6] | 93.8% [89.6, 96.3] (from escalation eval) |
| stratum=ambiguous | 55.9% [45.8, 65.6] | **50.0% [40.6, 59.4]** | **80.0% [68.7, 87.9]** |

Side-by-side options: `research/v2/results/w3-escalation-eval.md` (research only).

## Checks

- Frozen v1 contract: `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py`
- Fast tests: `uv run pytest -m 'not slow' -q` (no `.py` / lockfile change in this task; check
  still run to confirm green).
- No slow tests touched.

## For later tasks

- Decision follow-up 1 (reporting only): add `recall_index` as a column in
  `popindex/resolve.py`'s eval report next to relative recall — not done here because this task
  forbade code changes when keeping P.
- Sealed test split: if P's `recall_index` < 0.70, reopen escalation.
- Apply P to non-Wikipedia sources per `research/v2/W3-context-matching.md` (G-3 remainder).
- Do not adopt M2 / P-C2 without a pre-registered sealed evaluation.
