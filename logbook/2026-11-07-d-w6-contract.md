# Logbook: record owner decision W6 v2 contract (2026-11-07)

Task: `d-w6-contract` (code). Record only; no method or product code changed.

## What was done

- Appended a **v2 contract text** section to `decisions/W6-location.md` from the `h-w6-contract` result.
- Quoted the owner answer verbatim in a blockquote: `W6: a.`
- Recorded the question (approve the proposed v2 contract in `research/v2/W6-location.md` exactly as written; option (a)).
- Separated assistant context (option (a) = approve that text) from owner words.
- Listed **What this allows** as implementing the approved §3 contract alongside frozen v1, and **What this does not allow** as editing v1, rewriting the approved text, or treating Q1–Q4 / Q6–Q8 as decided by this answer alone.
- Left `tests/acceptance/`, `popindex/types.py`, and all product code untouched.

## Assumptions

- Decision date is 2026-11-07 (task / user_info date); the verbatim string comes from the `h-w6-contract` result supplied to this task (duplicated once in the task brief).
- "a." maps only via the task's supplied context block to approving the v2 contract exactly as written in `research/v2/W6-location.md`, not by re-deriving options from Q1–Q8.
- The contract body approved is §3 ("What a v2 contract needs") of that research file; earlier PIndex #6 direction approval in this same decisions file remains as the prior record.

## For later tasks

- Builders may add `types_v2.py`, `geo.py`, `tests/acceptance_v2/`, `geo_registry()`, and the §3 CLI / METHOD / red-team hooks — matching the approved text, not a variant.
- Do not edit `tests/acceptance/` or `popindex/types.py`.
- Do not treat Q1–Q4 / Q6–Q8 as owner-settled from this file alone; ask or wait for those decisions before locking scoring/source method choices beyond what §3 already freezes.
