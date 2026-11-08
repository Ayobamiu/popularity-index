# Event set + event recall (W7 M2)

**Overall W7 event check: PASS**

Status: **decided** — see [`decisions/w7-events.md`](../../../decisions/w7-events.md) (owner answer: `A`). Owner answer 'A' (decisions/w7-events.md): waive E6 for the truncated 2026-Q4 only; keep the frozen 200-row file unchanged; accept the single attempt-3 M2 measurement as the measurement of record without re-running it. The mapping of 'A' to this option is the recorder's reading, flagged as unverified in the decision file.

**Blindness:** Recall was NOT computed blind. It was first seen on 2026-11-07 at 18:10:55 -08:00 in commit 8277829 (attempt 1), which computed M2 in the same commit as the first freeze, contrary to preregistration section 0.1. Commit ce46d64 (attempt 2) then froze the same bytes with no metrics, and commit 2117ed8 (attempt 3) measured M2 once on that file with the same result (0.92, 184/200). The file is byte-identical across all three commits, so no row was tuned after recall was seen; the owner accepted this measurement as the one of record.

Check per `research/v2/W7-preregistration.md` (rules and thresholds fixed before
measuring; this report never moves them). Spike rule: unchanged v1 `is_spike`
(±3-day max clears trailing-30-day median by more than 0.03; missing days = 0).
Index: unchanged v1 `popindex.index.daily_scores`.

Window: 2025-01-01..2026-10-31.
Sources: bluesky, ccnews, gdelt, hackernews, mastodon, wikipedia; observations: 558180.
Events file: `data/reference/events_v2.csv` (200 rows, SHA-256 `d13c32ca8b08890eec4c7feb9898ce5d116a865568f1b1ddf0f497303245495b`).

## Selection rules (E1–E8, E11, E14)

**PASS** (with recorded waiver) — n=200 (bar 150–200); countries=40 (bar ≥20); max per person=5 (bar ≤5).

Field counts: business=13, film_tv=27, internet=12, literature=12, music=33, politics=47, religion=11, sport=34, tech=11 (bar ≥10 each).

Quarter counts: 2025-Q1=46, 2025-Q2=41, 2025-Q3=31, 2025-Q4=22, 2026-Q1=16, 2026-Q2=14, 2026-Q3=21, 2026-Q4=9 (bar ≥10 each, unchanged).

Waived by owner decision (still a shortfall; reported, not hidden):
* E6: 2026-Q4=9 < 10 (waived: decisions/w7-events.md)

## M2 event recall

M2 status: recorded (measured once in commit 2117ed8; not re-run per decisions/w7-events.md).

Recall vs bar: **PASS** — recall 0.9200 (184/200; bar ≥0.80, unchanged).

### Diagnostics (no thresholds)

* Primary-only recall: 0.9209 (163/177).
* Per-field recall: business=0.6923 (9/13), film_tv=1.0000 (27/27), internet=1.0000 (12/12), literature=0.9167 (11/12), music=0.9697 (32/33), politics=0.8298 (39/47), religion=0.8182 (9/11), sport=1.0000 (34/34), tech=1.0000 (11/11).

Misses:

| person_id | name | date | field | role |
|---|---|---|---|---|
| Q6279 | Joe Biden | 2025-01-17 | politics | secondary |
| Q22686 | Donald Trump | 2025-01-20 | politics | primary |
| Q317521 | Elon Musk | 2025-01-20 | business | primary |
| Q450675 | Pope Francis | 2025-01-21 | religion | primary |
| Q3874799 | Volodymyr Zelenskyy | 2025-02-04 | politics | primary |
| Q43723 | Benjamin Netanyahu | 2026-04-16 | politics | secondary |
| Q834621 | Bono | 2025-01-04 | music | primary |
| Q450675 | Pope Francis | 2025-01-06 | religion | primary |
| Q317521 | Elon Musk | 2025-06-14 | business | primary |
| Q3052772 | Emmanuel Macron | 2025-07-24 | politics | primary |
| Q134798 | Haruki Murakami | 2025-12-09 | literature | primary |
| Q317521 | Elon Musk | 2026-03-20 | business | primary |
| Q56226 | Kim Jong-un | 2026-03-22 | politics | primary |
| Q317521 | Elon Musk | 2026-06-12 | business | primary |
| Q22686 | Donald Trump | 2026-07-13 | politics | primary |
| Q22686 | Donald Trump | 2026-10-15 | politics | primary |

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
