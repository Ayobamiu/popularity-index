# Rank stability (W7 M5)

Check per `research/v2/W7-preregistration.md` (thresholds fixed before measuring;
this report never moves them). Daily ranks of all universe people (missing days = 0,
ties by ascending `person_id`, `popindex.index.rank`); person-day delta =
|rank(d) − rank(d−1)| for every day after the window's first.

Window: 2025-01-01..2026-10-31 (669 days); people: 210; person-days: 140280; sources: bluesky, gdelt, hackernews, wikipedia; observations: 558180.
Events file: `data/reference/events.csv` (41 rows, SHA-256 `132a14f892b5535c118f14c99ee1b59a3add4af4dffbb6f20ba096b201ce6afc`).

## Verdict

**FAIL** (both S1 and S2 must pass).

| check | measured | bar | verdict |
|---|---|---|---|
| S1 jitter: median person-day abs(Δrank) | 9.0 | ≤ 5 | FAIL |
| S2 unexplained jumps: share of person-days with abs(Δrank) > 20 and no event within ±7 d | 0.2050 (28753/140280) | ≤ 0.02 | FAIL |

## Diagnostics (no thresholds)

* Mean |Δrank|: 13.052.
* |Δrank| histogram: 0: 6241, 1-5: 40739, 6-20: 64451, >20: 28849.
* Jumps > 20: 28849 total, 96 within ±7 d of an event row, 28753 unexplained.
* People with the most unexplained jumps: Q7426870 (281), Q28967995 (277), Q24451685 (276), Q1354960 (269), Q213854 (269), Q209518 (266), Q42402 (259), Q9488 (252), Q8991894 (247), Q1426 (245), Q19844712 (245), Q3503829 (244), Q11459 (243), Q265852 (242), Q5162259 (242).

Largest unexplained jumps:

| person_id | date | rank d−1 → d | Δ |
|---|---|---|---|
| Q106508 | 2025-09-02 | 187 → 18 | 169 |
| Q9124 | 2026-04-26 | 181 → 14 | 167 |
| Q106275 | 2025-02-04 | 196 → 30 | 166 |
| Q717038 | 2025-01-21 | 180 → 19 | 161 |
| Q717038 | 2025-11-11 | 193 → 34 | 159 |
| Q194419 | 2025-11-25 | 164 → 6 | 158 |
| Q5878 | 2025-04-14 | 165 → 8 | 157 |
| Q122003 | 2026-01-13 | 166 → 10 | 156 |
| Q483382 | 2025-10-22 | 183 → 36 | 147 |
| Q9124 | 2026-10-11 | 172 → 26 | 146 |
| Q63349606 | 2026-05-04 | 175 → 31 | 144 |
| Q132345 | 2025-03-25 | 155 → 14 | 141 |
| Q44306 | 2025-05-16 | 146 → 6 | 140 |
| Q194419 | 2025-12-12 | 162 → 24 | 138 |
| Q80 | 2025-08-06 | 195 → 58 | 137 |
| Q83566 | 2026-10-15 | 192 → 60 | 132 |
| Q3606816 | 2026-02-26 | 172 → 41 | 131 |
| Q22001324 | 2026-02-09 | 170 → 42 | 128 |
| Q22001324 | 2026-05-26 | 177 → 49 | 128 |
| Q7520267 | 2025-08-29 | 172 → 46 | 126 |


## Notes (b-w7-surveys, 2026-11-07)

* **Measured once, thresholds unchanged.** Metric and bars are copied verbatim from
  `research/v2/W7-preregistration.md` M5 (`JITTER_THRESHOLD = 5`, `JUMP_SIZE = 20`,
  `EVENT_RADIUS_DAYS = 7`, `JUMP_RATE_THRESHOLD = 0.02` in `popindex/check_stability.py`,
  pinned by `tests/test_check_stability.py::test_thresholds_match_preregistration`).
  Per the pre-registration's failure rule (§4) a FAIL is a finding about the method or data,
  not a reason to move a bar.
* **Events file.** The pre-registered S2 uses "event rows"; the expanded, frozen ≥150-row event
  file (§1, E3) has not been built yet, so this run uses the committed v1 file (row count and
  SHA-256 above). This cannot change the S2 verdict: even if a 200-row file (the E10 cap)
  exempted a full ±7-day span (15 person-days) for every row, at most 3,000 person-days could
  become "explained", leaving the unexplained rate ≥ (28,753 − 3,000) / 140,280 ≈ 0.18, far
  above 0.02. S1 (median jitter) does not use events at all. Re-run
  `uv run python -m popindex.check_stability` once the frozen file lands.
* **Reading the result (diagnostic, not a threshold).** The day-to-day order of the 210-person
  universe moves a lot: the median person moves 9 ranks a day and about one person-day in five
  moves more than 20 ranks with no documented event nearby. The largest moves are low-ranked
  people jumping into the top 20–60 for a single day (e.g. rank 187 → 18), i.e. single-day
  daily-score swings in the long tail rather than reshuffles at the top. This points at daily
  score noise for sparsely observed people (for the owner/method workstreams to weigh, e.g.
  smoothing or minimum-evidence rules); it is reported here, not fixed here.
