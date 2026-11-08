# Logbook: record owner decision W3 labeller (2026-11-07)

Task: `d-w3-labeller-1` (code). Record only; no method or product code changed.

## What was done

- Created `decisions/w3-labelling.md` from the `h-w3-labeller` task result.
- Quoted the owner answer verbatim in a blockquote: `W3 labeller: B.`
- Restated the question (who labels the W3 name-mention evaluation set) and recorded option **B** from the assistant context supplied with that result (AI primary labeller under the fixed guide; second independent AI on the 80-row overlap for Cohen's κ; owner settles disagreements and checks a random 10%; files list the AI as labeller; keyword-rule labelling forbidden).
- Noted that other lettered option bodies were not in the result passed to this recorder; pointed at research Q4 only as background for the ask, not as invented option text.
- Listed **What this allows** / **does not allow** strictly from B; did not grant matching-policy or scoring permissions.
- Left `tests/acceptance/`, `popindex/types.py`, METHOD.md, labelling data, and all product code untouched.

## Assumptions

- Decision date is 2026-11-07 (task / user_info date); the verbatim string and option-B context come from the `h-w3-labeller` result supplied to this task (duplicated once in the task brief).
- Owner words are only `W3 labeller: B.`; the expansion of B is assistant context, recorded as such.
- Unexpanded letter options are not reconstructed from research Q4.

## For later tasks

- Build labelling only under protocol B (AI primary + independent AI overlap + owner disagreement settlement + 10% owner sample; AI named as labeller).
- Do not restore keyword-rule / `build_labels.py`-style labelling.
- Matching policy (Q1), recall floor (Q2), and redirect pageviews (Q3) still need their own owner decisions before they change scores.
- Frozen v1 contract stays untouched.
