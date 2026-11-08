# Notes on W7 events_v2 freeze and M2

- Frozen file `data/reference/events_v2.csv`, SHA-256
  `d13c32ca8b08890eec4c7feb9898ce5d116a865568f1b1ddf0f497303245495b`, committed with no
  metrics in `ce46d64` (attempt 2). Re-hashed when this report was rendered: unchanged.
- **Not blind.** Recall on this file was first seen on 2026-11-07 18:10:55 -08:00 in commit
  `8277829` (attempt 1), which computed M2 in the same commit as its first freeze (against
  preregistration §0.1). Attempt 3 (`2117ed8`) measured M2 once on the cleanly frozen,
  byte-identical file: 0.92 (184/200), the same figure.
- **E6 status: decided** ([`decisions/w7-events.md`](../../../decisions/w7-events.md), owner
  answer "A"). 2026-Q4 holds 9 events (< 10) because the window ends 2026-10-31; E6 is waived
  for 2026-Q4 only. The ≥10 bar and every other quarter are unchanged. No row was added,
  dropped or edited.
- The attempt-3 measurement is the measurement of record. It was **not** re-run for this
  report: `python -m popindex.check_events` copies the recorded recall section and re-checks
  only the selection rules (not a metric) with the recorded waiver.
- `validate.run()`: the four v1 keys are still computed on `events.csv` only.
  `event_recall_primary` / `event_recall_per_field` (preregistration §3 reporting keys) are
  computed on `events_v2.csv` with the same deterministic code, so they reproduce the recorded
  diagnostics; they are not a new measurement and change no threshold.
