# Logbook: review W6 location research citations (rv-w6-location)

Task: audit `research/v2/W6-location.md` for citation accuracy and arbitrage claims. No code.
Written 2026-11-07 (filename keeps the task date 2026-11-06). Did not touch
`tests/acceptance/` or `popindex/types.py`.

## What was tried
- Re-read SPEC.md (three criteria), ROADMAP-v2.md §W6, METHOD.md, `decisions/W6-location.md`.
- Re-fetched every `[S1]`–`[S23]` URL (READMEs, Diff, protection list, arxiv HTML, dumps Analytics,
  GDELT blog/about, Trends FAQ/API/SEJ/risingtrends, pageview_complete, Phabricator, mwviews raw,
  GKG V2 PDF via `pdftotext`).
- Live probes: DP directory (`2026-11-06.tsv` ~17M, mtime 2026-11-07 02:43), sample TSV rows,
  en.wikipedia top-by-country 2020-12, GDELT DOC throttle text.
- Re-checked Option B split counterexample arithmetic and Option A vs G1–G5 / SPEC.
- Confirmed repo facts: `registry()` has 6 sources; `refresh_gdelt.py` uses `timelinevolraw` from
  2025-01-01; people ids are QIDs.

## What was learned
- Almost all quoted claims hold. Three corrections applied in place (pre-2017 missing `item_id`;
  Option C noise wording over-cited S1; GKG V1 vs V2Locations attribution).
- Scoring recommendation unchanged: **sum-then-rank + A1** is the only option that is partition-/
  relabel-invariant and does not amplify small-country pumps; B/C/D fail SPEC-style arbitrage as
  the doc already states.
- Appended `## Review` with the check table, edits, and remaining doubts.

## Dead ends
- GDELT `timelinesourcecountry` still returns only the 5-second throttle message; payload shape
  unverified.
- WebFetch markdown missed the dumps Analytics CC0 `<strong>` line; confirmed with raw HTML curl.

## For later tasks
- Owner `human` task still required for Q1–Q8 before any location build; answers go in `decisions/`.
- When implementing Wikimedia geo backfill before 2017, plan a page_id/title→QID map — pre-2017
  files have no `item_id`.
