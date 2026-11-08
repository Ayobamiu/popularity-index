# Decision W3: Label adjudication (disagreements + 10% audit)

**Date:** 2026-11-08  
**Task:** `h-w3-adjudicate`  
**Workstream:** W3 (names: who a count actually belongs to)  
**Prior decision:** [decisions/w3-labelling.md](w3-labelling.md) (protocol B)  
**Artefacts:** `data/v2/labels/disagreements.csv`, `data/v2/labels/audit.csv`

## Question asked

Settle W3 label disagreements (overlap rows where labeller A and B differ) and check the random 10% audit sample under protocol B, so the evaluation labels can be treated as accepted for matching-policy scoring.

## Owner answer (verbatim)

> not needed

## Context recorded with the answer (not owner words)

- The human-task result passed to this recorder was the string `not needed` (also phrased as “Human answer: not needed” / “Human answered: not needed”). No corrected `mention_id` / `label_qid` / `owner_note` rows were supplied.
- At the time of the ask, `disagreements.csv` had headers only (zero A≠B overlap rows) and overlap exact agreement / Cohen’s κ were both 1.0 (`agreement.json`).
- Because the owner said adjudication is not needed, **no** `data/v2/labels/owner_adjudication.csv` was written, **no** owner labels were invented, and any disputed overlap rows (none today) stay `status=disputed` rather than being rewritten to `adjudicated`.
- The 10% audit sample in `audit.csv` was **not** owner-checked under this answer; audit error rate is therefore undefined (zero rows checked).

## What this allows

- Leave the merged evaluation labels as they stand after the A/B join (`mentions.csv` from labeller A; overlap `status` from A≡B).
- Proceed without inventing or altering any `label_qid` beyond what labellers A/B already wrote.

## What this does not allow / does not decide

- **Not** treating the owner as having corrected any row, marked any audit row wrong, or accepted a non-empty adjudication CSV.
- **Not** the matching policy itself (research Q1), or any change to scores / METHOD / the frozen v1 contract from this answer alone.
