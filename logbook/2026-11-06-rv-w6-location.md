# Logbook: review W6 location research citations (rv-w6-location)

Task: audit `research/v2/W6-location.md` for citation accuracy and arbitrage claims. No code.
Written 2026-11-07 (filename keeps the task date 2026-11-06). Attempt 2 after judge rejection
on the [S13] GKG `V2Locations` claim. Did not touch `tests/acceptance/` or `popindex/types.py`.

## What was tried
- Re-read SPEC.md (three criteria / "no inconsistent routes"), ROADMAP-v2.md §W6, METHOD.md.
- Re-fetched GKG codebook PDFs: `GDELT-Global_Knowledge_Graph_Codebook-V2.pdf` and
  `…-V2.1.pdf`; `pdftotext` + search for `V2Locations` / `V2ENHANCEDLOCATIONS` / `V1LOCATIONS`.
- Checked GDELT FeatureID crosswalk blog ([S14]) sample SQL for the practical column name
  `V2Locations`.
- Spot-checked remaining `[Sn]` claims against prior Review table; re-checked Option B split
  counterexample and A/B/C/D vs G1–G5.

## What was learned
- Judge was right: the cited codebook has **no** field heading `V2Locations`. The identity sentence
  ("identical to the V1LOCATIONS field with … an extra field") is about **`V2ENHANCEDLOCATIONS`**.
  The extra field is a **character offset after FeatureID**; FeatureID is already inside
  `V1LOCATIONS`. Prior attempt's "wording fix" still got this wrong and wrongly marked S13 as
  supporting.
- V2.1 codebook is the better cite (adds ADM2Code to the enhanced field). File/BigQuery headers
  often label the column `V2Locations` ([S14] SQL); that does not make `V2Locations` a codebook
  field name.
- Scoring recommendation unchanged: **sum-then-rank + A1**; B/C/D fail SPEC-style partition /
  small-country arbitrage as the doc already states.

## Dead ends
- None new; GDELT `timelinesourcecountry` payload shape still unverified (throttle).

## For later tasks
- Owner `human` task still required for Q1–Q8 before any location build; answers go in `decisions/`.
- If building GKG mentioned-location tooling later, parse `V2ENHANCEDLOCATIONS` / file column
  `V2Locations` as V1 locations + character offset (+ ADM2), not as "V1 + FeatureID".
