# Decision: W7 event check — E6 shortfall and recall computed before the freeze

**Date recorded:** 2026-11-08  
**Task:** `h-w7-events` (recorded by `d-w7-events`)  
**Workstream:** W7 (stronger checks)  
**Research / evidence:** `research/v2/W7-preregistration.md` (§0 no-looking rule, §1 E6, §2 M2),
`research/v2/W7-E6-shortfall.md` and `logbook/2026-11-07-b-w7-events.md` on branch
`cortex/popularity-index-v2/t/b-w7-events-v3-3` (commit `2117ed8`, not yet merged to main).

## Question asked (restated briefly, not owner words)

The builder (`b-w7-events-v3`) merged the pre-registered event set into
`data/reference/events_v2.csv` (200 rows, sha256
`d13c32ca8b08890eec4c7feb9898ce5d116a865568f1b1ddf0f497303245495b`) and hit two problems:

1. **E6 shortfall.** E6 requires ≥10 events in every quarter 2025-Q1…2026-Q4. The window
   ends 2026-10-31, so 2026-Q4 is October only. All the inputs together hold only **9** October-2026 events,
   and all 9 are in the merged file. No row may be invented.
2. **Recall computed before the freeze.** Attempt 1 (`8277829`) computed M2 event recall in the
   same commit as the first freeze, so the §0 rule (commit the freeze *before* any metric) was not cleanly
   followed. Attempt 2 (`ce46d64`) froze the same file, byte for byte, with no metrics. Attempt 3
   (`2117ed8`) measured M2 once on it: recall **0.92 (184/200)**, against the ≥0.80 bar. This
   matches attempt 1 to the last digit. The overall check was still reported as FAIL because of E6.

Options in `research/v2/W7-E6-shortfall.md` (numbered 1–4 there):
waive E6 for the truncated 2026-Q4 only; extend discovery to find ≥1 more October-2026 event;
shorten the window to end 2026-09-30; or lower E6 to ≥9 for every quarter. The researcher
recommended option 2 if a documented event exists, else option 1.

## Owner answer (verbatim)

> A

## Context recorded with the answer (not owner words)

- The answer was received as the single letter "A". The exact wording of the lettered options
  in the `h-w7-events` human task was **not available** in this worktree (Cortex task state could
  not be read). The only option list in the repo is the numbered list in
  `research/v2/W7-E6-shortfall.md`, whose first option is the E6 waiver.
- **Assumption (recorder's interpretation, unverified):** option A is the first option. It accepts the
  frozen 200-row file as it stands, waives E6 for the truncated quarter 2026-Q4 only (9 < 10
  because the window cuts that quarter to one month), and accepts the single attempt-3 M2
  measurement (0.92) as the measurement of record, even though attempt 1 computed recall before a clean
  freeze. The file is byte-identical, so nothing could have been tuned. Before building on
  this, a later task should check this reading against the original `h-w7-events` task text. If
  "A" meant something else, this file must be corrected and the lists below replaced.
- Recall figures above are from the unmerged `b-w7-events-v3` attempt 3. This file does not
  restate them as the owner's words.

## Allows (under the interpretation above)

- Treat E6 as satisfied by waiver for **2026-Q4 only**, with 9 events, because the window ends
  2026-10-31 and the quarter is truncated.
- Keep `data/reference/events_v2.csv` exactly as frozen (sha256 `d13c32ca…495b`): 200 rows, with no
  rows added, dropped or edited.
- Use the attempt-3 M2 result (overall recall 0.92, 184/200, from unchanged v1 `is_spike` and
  `popindex/index.py`) as the one measurement of record. Report the W7 event check as
  **PASS** on that figure, together with the E6 waiver and the disclosure that attempt 1
  computed recall in the same commit as its freeze.
- Update `popindex/check_events.py` and its results (`research/v2/results/events.{json,md}`) so
  that the recorded 2026-Q4 waiver no longer blocks `passed`.

## Does not allow

- Re-running M2, or measuring recall again on a changed file, to get a different number
  (preregistration §0.3: measured once).
- Inventing, adding, dropping or swapping event rows to reach 10 in 2026-Q4, or re-balancing
  any other quarter.
- Extending discovery beyond `events_v2/part1.csv` and `part2.csv` for this check (option 2).
- Shortening the window `data/reference/WINDOW` (option 3).
- Lowering E6 to ≥9 for every quarter, or changing any other pre-registered threshold
  (E3–E7, the 0.80 recall bar, or M1/M3–M5 bars) (option 4).
- Waiving E6 for any quarter other than the truncated 2026-Q4.
- Changing `data/reference/events.csv`, `tests/acceptance/`, or `popindex/types.py` (frozen v1
  contract).
