# 2026-11-14 — d-owner-1114: record owner answers (YouGov 1a, W7 A, v2 done)

## Output
- `decisions/w4-yougov.md`: added section **Owner confirmation 2026-11-14** quoting
  `"yes 1a confirmed"`; removed the unverified-provenance caveat. G-10 settled for release.
- `decisions/w7-events.md`: quoted option A from Cortex task `h-w7-events` verbatim; listed
  B/C/D as offered; removed the recorder's-assumption caveat. G-2 settled.
- `decisions/v2-done.md` (new): owner said `"go"` to the assistant-written definition of done
  (honest build + disclose FAILs; FAIL is a finding, not a blocker; never tune to a benchmark).
- `research/v2/final-gaps.md`: G-2 and G-10 marked settled.
- `METHOD.md`: YouGov disclosure already present; updated to cite the 2026-11-14 confirmation.
- `docs/v2-tools.md`: linked `decisions/v2-done.md` (docs test requires every decisions file linked).
- Docs only; no code or tests changed.

## Key decisions / assumptions
- None open: all three answers are owner words from escalation `human-mwa2to11`.

## Things later tasks must know
- YouGov 0.598 < 0.6 under W4 is accepted for release; leave the frozen test unchanged.
- W7: waive E6 for 2026-Q4 only; publish recall 0.92 labelled not-blind; both points stay in decisions/.
- v2 done = built + measured honestly + every FAIL disclosed; do not tune method to pass checks.
