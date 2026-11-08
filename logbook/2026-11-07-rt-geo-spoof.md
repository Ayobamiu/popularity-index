# 2026-11-07: rt-geo-spoof (Red team R2-9: geo spoofing against per-country scoring)

**Task.** Attack the built W6 location lens (`popindex/geo.py`, b-w6-location) using threat A8 from
research/v2/W9-W10-redteam.md. Run on real committed data, write up in redteam/REPORT.md, and add
regression tests.

**What I did**
- Read SPEC/ROADMAP-v2, `popindex/geo.py`, `popindex/queries.py`, both located sources, the
  existing W6-G1..G3 hooks (`tests/redteam/test_geo_pump.py`, left untouched) and the A8 threat
  model.
- Profiled the real snapshots (2026-09-15..17). `wikipedia_geo` has 74 countries, and many have 1–3
  ranked people. Its minimum value is 90, which is the DP release floor. `gdelt_geo` has 98
  countries. 47 of them have no Wikimedia rows, and 34 of those pass `region_query_allowed`.
- Ran six attacks (G4–G9) through `region_scores` / `queries.scores_for_period`.
- Added `tests/redteam/test_geo_spoof_r2.py` (8 tests, about 1.6 s, not slow). Appended a REPORT
  section and added summary rows.

**Results**
- Held: a VPN pump's World-region gain does not depend on which country the views go through
  (+1/+3/+10 ranks at s = 1/5/20%). Poisoned located sources leave the global index bit-identical.
- Works: about 90 views/day for 3 days gives #1 in Iceland. A 100k/day Wikipedia-only pump gives #1
  in Poland (in the US it is capped at #58 by press). DP noise scrambles small countries
  (Portugal tau 0.515). 3–10 spoofed GDELT articles/day move US #82 → #58/#34 and take #1 in
  GDELT-only Luxembourg. RU press is summed into an allowed `RU,FR` region (#102 → #5).

**Open (owner decisions):** gate on the presence of the reader signal and drop not-published rows
from mixed regions; show thin-country rank intervals; count distinct outlets in gdelt_geo. Tests
marked MEASURED-SUCCESS must be flipped on purpose when a fix lands.
