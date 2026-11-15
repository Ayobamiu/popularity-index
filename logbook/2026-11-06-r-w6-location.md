# Logbook: research W6 location sources and per-country scoring (r-w6-location, retry)

Task: research only. Output: `research/v2/W6-location.md`. No code, no change to `tests/acceptance/`
or `popindex/types.py`. Written 2026-11-07 (filename keeps the task's planned date, 2026-11-06).
Cortex retry: earlier attempt failed only because the judge could not run (workspace trust); content
was continued, not restarted.

## What was tried
- Read SPEC.md, ROADMAP-v2.md §W6, METHOD.md, popindex/types.py, decisions/W6-location.md (owner
  approved the #6 *direction* only; contract text and scoring rule remain open).
- Re-fetched primary sources on this retry: Wikimedia DP READMEs (current, 2017–2023, pre-2017),
  Diff announcement, Country and Territory Protection List (2026), Tumult/arxiv paper, dumps
  Analytics CC0 notice, GDELT DOC 2.0 post, GDELT about/terms, GKG V2 codebook PDF, FeatureID
  crosswalk, Google Trends FAQ, Trends API alpha post, SEJ + risingtrends coverage, pageview_complete
  readme, mwviews endpoints, Phabricator T267283, arxiv 2104.03065.
- Live probes: DP directory still ends at `2026-11-06.tsv` (~17 MB, ~1-day lag); sample rows keep
  the `country, ISO2, project, page_id, title, QID, count` shape; en.wikipedia Dec 2020
  top-by-country still leads with US/GB/IN; GDELT DOC still replies with the 5-second throttle text.

## What was learned
- Wikimedia DP joins on **Wikidata QID** (= our person_id). Floors 90 / 550 / 1000 by risk tier; 16
  countries never published (China, Russia, Iran, …). Medium-risk tier (2026 list) uses the 550 floor.
- Language editions are a weak country proxy (Wikimedia's own Diff post). GDELT source country =
  outlet location; GKG mentioned locations = story geography, not attention.
- Trends region normalization is monotone inside a region-day (fine for ranks), but access is still
  an alpha by application — SPEC says ask the owner, don't scrape.
- Method result unchanged: **sum counts over a region, then run the v1 recipe** is partition- and
  relabel-invariant. Averaging per-country scores fails (worked counterexample in the report).
  Country shards as global sources recreate the v1 sub-source split attack. Keep the headline global
  index on v1 sources (A1); treat location as a separate lens.

## Dead ends
- GDELT `timelinesourcecountry` still throttled on probe; whether the success payload is raw counts
  or shares remains **unverified**.
- CC0 is stated on dumps.wikimedia.org Analytics, not on the analytics.wikimedia.org/published
  directory page itself (marked in the report).
- Phabricator HTML is noisy; the T267283 threshold quote was recovered from page text, not a clean
  API.

## For later tasks
- Q1–Q8 in `research/v2/W6-location.md` need a `human` task. Do not build location scoring before
  answers are recorded in `decisions/`.
- Freeze any v2 contract under `tests/acceptance_v2/` + `popindex/types_v2.py` (not `tests/v2/`,
  which already holds W3 alias tests). Never edit v1 acceptance or `popindex/types.py`.
