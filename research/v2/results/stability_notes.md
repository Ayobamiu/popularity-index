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
