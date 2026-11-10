# Logbook: rv-final-gaps-v7 (review — v2 final acceptance audit)

**Date:** 2026-11-09. **Role:** review.

## What I did
- Audited the branch against the v2 final acceptance criteria; result in
  `research/v2/final-gaps.md` (pass/gap per criterion, with file paths and commands).
- Checked research proposals (W1–W11), verbatim owner answers, method changes vs records,
  no-decision builds, red-team R2 coverage, test history since `contract-v1`, logbook coverage.

## Small gaps fixed
- New delegated decisions: `decisions/w5-update.md` (W5 Q1–Q4) and `decisions/w8-bias.md`
  (W8 Q1–Q3, Q6–Q8). Built behaviour was running on undecided defaults.
- `decisions/w4-single-operator-kind.md`: stale "not live" status corrected (W4 is live).
- `popindex/update.py` docstring and `docs/daily-update.md`: revision policy now points to the
  decision record (comment only).
- `docs/v2-tools.md`: table rows linking the two new decision files (required by
  `tests/test_docs_v2_commands.py`).

## Gaps named for follow-up (details in final-gaps.md)
G-1 W1 pool not in `index.py` Step 2; G-2 W7 answer "A" reading unverified; G-3 policy P not
applied to non-Wikipedia sources, recall floor not enforced; G-4 W6 Q1–Q8 covered only via §3;
G-5 `data/raw/` still tracked; G-6 headline publishes newest partial day; G-7 no `contract-v2`
tag; G-8 W7/W8 checks not re-run under W4+W3, several FAIL; G-9 open red-team holes (R2-10 ×6,
R2-7, R2-8 a/c, G7, G8r).

## Checks
- `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` → exit 0.
- Full suite `uv run pytest tests -q`: **641 passed, 1 failed** (275 s, exit 1). The failure is the frozen
  `test_agrees_with_surveys_and_catches_known_events` (YouGov 0.598 < 0.6 under W4), which the owner
  accepted in `decisions/w4-yougov.md` ("1 a"); it is not caused by this task. Recorded as G-10.
