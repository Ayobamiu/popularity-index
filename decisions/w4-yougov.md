# Decision: YouGov correlation below 0.6 under W4 weights

**Date recorded:** 2026-11-09 (owner answer given 2026-11-08; confirmed 2026-11-14)
**Task:** `b-w4-weights` (answer); `d-owner-1114` (confirmation)
**Status:** Owner answer, recorded verbatim below. Confirmed by the owner on 2026-11-14
(escalation `human-mwa2to11`).

## Question (2026-11-08)

Under the owner-approved W4 weights (decisions/w4-weights.md), the frozen acceptance check
`tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events` asserts
`yougov_spearman >= 0.6`. W4 measures just under it. Options: (a) accept yougov_spearman below 0.6
under W4, disclose it, and keep the frozen test unchanged; (b) do not ship W4 until the correlation
reaches 0.6 again (which would mean tuning weights on the benchmark, which W4 was chosen to avoid).

## Owner answer (verbatim, 2026-11-08)

> 1 a

Meaning, as asked: accept yougov_spearman below 0.6 under W4, disclose it, keep the frozen test unchanged.

## Owner confirmation 2026-11-14

Escalation `human-mwa2to11`. Owner's words, verbatim:

> yes 1a confirmed

Meaning: accept yougov_spearman below 0.6 under the W4 weights, disclose it, and keep the frozen
test unchanged. This settles `research/v2/final-gaps.md` **G-10**: the one frozen v1 test that
fails (`tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events`,
0.598 < 0.6) is accepted for release. The frozen test is not edited.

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
