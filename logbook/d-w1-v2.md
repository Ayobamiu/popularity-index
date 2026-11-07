# Logbook: record owner decision W1 (2026-11-07)

Task: `d-w1-v2` (code). Record only; no method or product code changed.

## What was done

- Created `decisions/w1-universe.md` from the `h-w1-v2` task result.
- Quoted both owner messages verbatim in blockquotes:
  - `q1: with my prior suggestions, i go with D (which you also recommended) q2: C (rec) q3: A, but it needs to be refreshed more frequently`
  - `on w1, i agree with your suggestion: yes, plus a published check on who it misses. quarterly check seems right`
- Linked to `research/v2/w1-universe.md` and dated the decision 2026-11-07.
- Separated assistant context (miss audit + quarterly refresh interpretation) from owner words.
- Listed **What this allows** as Q1=D, Q2=C, Q3=A with quarterly refresh, plus published miss audit; listed ruled-out options and undecided parameters (N, K, stratification detail).
- Left `tests/acceptance/`, `popindex/types.py`, METHOD.md, and all product code untouched.

## Assumptions

- Decision date is 2026-11-07 (task / user_info date); verbatim strings come from the `h-w1-v2` result supplied to this task.
- "quarterly check seems right" applies to reference-pool refresh cadence (as in the task's added context), not only to how often the miss audit runs — both are published checks tied to W1; later tasks should keep the pool on a quarterly schedule unless the owner clarifies otherwise.
- "with my prior suggestions" does not add extra options beyond D + miss audit; those suggestions are the context block, not additional owner text to quote.

## For later tasks

- Build only what D / C / A-quarterly + published miss audit allow; do not reopen A/B/E entry or live-universe percentiles.
- Pre-register concrete pool N, shortlist K, and stratification before changing scores.
- Do not edit the frozen v1 contract; any Step 2 change for the open universe is a method change gated by this decision and later builder tasks.
