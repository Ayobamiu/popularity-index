# Decision: what "v2 done" means

**Date recorded:** 2026-11-14  
**Task:** `d-owner-1114` (escalation `human-mwa2to11`)  
**Status:** Owner answer, recorded verbatim below.

## Question

What counts as Popularity Index v2 being done, given that several pre-registered W7 checks
report FAIL and the frozen YouGov Spearman sits at 0.598 under W4?

## Wording offered (written by the assistant)

v2 is done when everything is built and measured honestly, with every failing pre-registered
check disclosed in METHOD.md and in the summary. A failing check is a finding, not a blocker.
Never tune weights or the method to a benchmark to make a check pass.

## Owner answer (verbatim)

> go

The wording above was written by the assistant and accepted by the owner with "go".

## Consequences

- Ship with honest measurement and disclosure; do not block release on a pre-registered FAIL.
- Disclose every failing pre-registered check in METHOD.md and in the release summary.
- Do not retune weights, thresholds, or method choices to make a benchmark or check pass.
- The frozen v1 contract (`tests/acceptance/`, `popindex/types.py`) stays unedited; the accepted
  YouGov shortfall under W4 remains disclosed (`decisions/w4-yougov.md`).
