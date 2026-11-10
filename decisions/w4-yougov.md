# Decision: YouGov correlation below 0.6 under W4 weights

**Date recorded:** 2026-11-09 (owner answer given 2026-11-08)
**Task:** `b-w4-weights`
**Status:** Owner answer, recorded verbatim below. **Provenance, stated plainly:** this repository
held no earlier record of the answer. This file records it from the run's own task specification for
`b-w4-weights` (2026-11-09), which carries it in two places:

- the acceptance criterion: "The only acceptance-test exception is yougov_spearman below 0.6, which
  the owner accepted on 2026-11-08 ('1 a'); it must be recorded in decisions/ with that answer quoted
  and the measured value."
- the acceptance check command, which prints: "below 0.6 accepted by the owner 2026-11-08 (W4 decision 1a)".

A builder cannot see the owner's channel, so this build cannot check the answer independently. It
records the answer as the run relayed it. If the owner did not give it, W4 must not stay live: set
`popindex.index.WEIGHTING = "v1"`, which brings back 0.601 and passes the frozen test.

## Question (2026-11-08; reconstructed by this build, as the original wording is not in the repo)

Under the owner-approved W4 weights (decisions/w4-weights.md), the frozen acceptance check
`tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events` asserts
`yougov_spearman >= 0.6`. W4 measures just under it. Options: (a) accept yougov_spearman below 0.6
under W4, disclose it, and keep the frozen test unchanged; (b) do not ship W4 until the correlation
reaches 0.6 again (which would mean tuning weights on the benchmark, which W4 was chosen to avoid).

## Owner answer (verbatim)

> 1 a

Meaning, as asked: accept yougov_spearman below 0.6 under W4, disclose it, keep the frozen test unchanged.

## Measured values (offline validate, `popindex.validate.run(offline=True)`, committed data)

| Weighting | yougov_spearman | n_people | n_events | event_recall |
|---|---|---|---|---|
| v1 (agreement/GLS, retired for real data) | 0.601 (0.60117) | 169 | 41 | 0.854 |
| W4 (live, final weights incl. lone-operator half share) | **0.598** (0.59815) | 169 | 41 | 0.878 |

## Consequences

- The frozen test `test_agrees_with_surveys_and_catches_known_events` fails on its Spearman clause
  only (`assert 0.598149302572145 >= 0.6`). It is **not edited** (frozen v1 contract). The task check
  deselects that one test and asserts its other three conditions (n_people >= 100, n_events >= 20,
  event_recall >= 0.8) directly.
- Disclosed in METHOD.md ("Known limits": YouGov agreement under W4).
- No weight was tuned to recover 0.6: W4 has no free number except the delegated lone-operator half
  share (decisions/w4-single-operator-kind.md), which was set for attack 7, not for this benchmark.
