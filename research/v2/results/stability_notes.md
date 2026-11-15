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
