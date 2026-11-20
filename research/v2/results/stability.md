# Rank stability (W7 M5)

Check per `research/v2/W7-preregistration.md` (thresholds fixed before measuring;
this report never moves them). Daily ranks of all universe people (missing days = 0,
ties by ascending `person_id`, `popindex.index.rank`); person-day delta =
|rank(d) − rank(d−1)| for every day after the window's first.

Window: 2025-01-01..2026-10-31 (669 days); people: 210; person-days: 140280; sources: bluesky, ccnews, gdelt, hackernews, mastodon, naver, wikipedia, yandex; observations: 558180.
Events file: `data/reference/events.csv` (41 rows, SHA-256 `132a14f892b5535c118f14c99ee1b59a3add4af4dffbb6f20ba096b201ce6afc`).

## Verdict

**FAIL** (both S1 and S2 must pass).

| check | measured | bar | verdict |
|---|---|---|---|
| S1 jitter: median person-day abs(Δrank) | 10.0 | ≤ 5 | FAIL |
| S2 unexplained jumps: share of person-days with abs(Δrank) > 20 and no event within ±7 d | 0.2358 (33082/140280) | ≤ 0.02 | FAIL |

## Diagnostics (no thresholds)

* Mean |Δrank|: 14.291.
* |Δrank| histogram: 0: 6092, 1-5: 39485, 6-20: 61506, >20: 33197.
* Jumps > 20: 33197 total, 115 within ±7 d of an event row, 33082 unexplained.
* People with the most unexplained jumps: Q7426870 (392), Q34253 (360), Q834621 (328), Q3503829 (326), Q50825725 (319), Q305177 (311), Q265852 (310), Q20150 (292), Q483382 (288), Q15031 (285), Q24451685 (285), Q57618112 (279), Q80 (276), Q209518 (274), Q9488 (274).

Largest unexplained jumps:

| person_id | date | rank d−1 → d | Δ |
|---|---|---|---|
| Q717038 | 2025-11-11 | 192 → 16 | 176 |
| Q9124 | 2026-04-26 | 179 → 5 | 174 |
| Q106275 | 2025-02-04 | 197 → 31 | 166 |
| Q106508 | 2025-09-02 | 187 → 21 | 166 |
| Q717038 | 2025-01-21 | 180 → 17 | 163 |
| Q483382 | 2025-10-22 | 187 → 28 | 159 |
| Q5878 | 2025-04-14 | 165 → 7 | 158 |
| Q80 | 2025-08-06 | 194 → 39 | 155 |
| Q194419 | 2025-11-25 | 163 → 11 | 152 |
| Q122003 | 2026-01-13 | 166 → 15 | 151 |
| Q132345 | 2025-03-25 | 153 → 6 | 147 |
| Q717038 | 2026-07-14 | 178 → 33 | 145 |
| Q9124 | 2026-10-11 | 173 → 30 | 143 |
| Q44306 | 2025-05-16 | 147 → 9 | 138 |
| Q63349606 | 2026-05-04 | 170 → 35 | 135 |
| Q194419 | 2025-12-12 | 154 → 20 | 134 |
| Q7426870 | 2025-07-02 | 186 → 53 | 133 |
| Q80 | 2026-01-28 | 199 → 66 | 133 |
| Q483382 | 2025-08-10 | 180 → 50 | 130 |
| Q7426870 | 2026-01-02 | 185 → 56 | 129 |


## Notes (b-w7-surveys, 2026-11-07; G-8 re-run 2026-11-14)

* **Thresholds unchanged.** Metric and bars are copied verbatim from
  `research/v2/W7-preregistration.md` M5 (`JITTER_THRESHOLD = 5`, `JUMP_SIZE = 20`,
  `EVENT_RADIUS_DAYS = 7`, `JUMP_RATE_THRESHOLD = 0.02` in `popindex/check_stability.py`,
  pinned by `tests/test_check_stability.py::test_thresholds_match_preregistration`).
  Per the pre-registration's failure rule (§4) and `decisions/v2-done.md`, a FAIL is a finding
  about the method or data, not a reason to move a bar or to tune scores.
* **G-8 re-measure (2026-11-14)** under the live method (W4 weights + W3 redirect views + W1
  reference-pool Step 2): **S1 FAIL** — median |Δrank| = **10.0** (was 9.0 on 2026-11-07);
  **S2 FAIL** — unexplained jump rate = **0.2358** (33 082 / 140 280; was 0.2050). Both still
  miss their bars by a wide margin. Nothing was tuned.
* **Events file.** S2 still uses the committed v1 file `data/reference/events.csv` (41 rows), as
  coded in `popindex/check_stability.py`. The expanded frozen file `data/reference/events_v2.csv`
  (200 rows) exists for M2 and is **not** wired into this check. Switching S2 to the 200-row file
  would not change the verdict: even if every events_v2 row exempted a full ±7-day span
  (15 person-days), at most 3 000 person-days could become "explained", leaving the unexplained
  rate ≥ (33 082 − 3 000) / 140 280 ≈ 0.21, still far above 0.02. S1 does not use events at all.
* **Reading the result (diagnostic, not a threshold).** Day-to-day order of the 210-person
  universe still moves a lot under the live method: the median person moves 10 ranks a day and
  about one person-day in four moves more than 20 ranks with no documented v1-event nearby. The
  largest moves remain long-tail single-day swings into the top ranks. Reported here, not fixed
  here.
