# Logbook: record owner decision W4 (2026-11-07)

Task: `d-w4-v2` (code). Record only; no method or product code changed.

## What was done

- Created `decisions/w4-weights.md` from the `h-w4-v2` task result.
- Quoted the owner answer verbatim in a blockquote: `I share your view. I agree with every recommendation. To butress, how many platforms are there; i agree, adding new platform should be human reviewed.`
- Restated the question set from `research/v2/w4-weights.md` Q1–Q7 plus the Bpin / admission-review view put to the owner.
- Separated assistant context (mapping of "every recommendation" and "your view" to Q1–Q7 + Bpin + admission human-review, and deferred Sybil/noisy-split settlement) from owner words.
- Listed **What this allows** only as the approved options: taxonomy (b), following daily change (b), equal per populated kind (B), operator split with merge (a), prefer people counts (a), drop agreement / admission check, Definition (a), Bpin, human review of new platform/kind/operator at admission.
- Left `tests/acceptance/`, `popindex/types.py`, METHOD.md, and all product code untouched.

## Assumptions

- Decision date is 2026-11-07 (task / user_info date); the verbatim string comes from the `h-w4-v2` result supplied to this task (duplicated once in the task brief).
- "every recommendation" and "your view" are interpreted only via the task's supplied context block, not by re-deriving options from research.
- Spelling "butress" in the owner quote is kept as written.
- The owner's "how many platforms are there" is recorded as an unanswered clarifying question, not a method decision.

## For later tasks

- Build only what Q1=b / Q2=b / Q3=B / Q4=a / Q5=a / Q6=drop+admission / Q7=a / Bpin / admission human-review allow.
- Do not reopen equal-per-platform voting, data-derived type weights, or keeping v1's agreement factor in the daily score.
- Method/Definition edits and scoring code belong to later builder tasks gated by this file; this task must not change METHOD.md.
- Frozen v1 contract stays untouched; any Definition rewrite must still pass the ≤120-word contract test.
