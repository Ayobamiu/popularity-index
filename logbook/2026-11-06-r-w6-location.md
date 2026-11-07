# Logbook: research W6 location sources and per-country scoring (r-w6-location, retry)

Task: research only. Output: `research/v2/W6-location.md`. No code, no change to `tests/acceptance/`
or `popindex/types.py`. Written 2026-11-07 (the file is named for the task's planned date, 2026-11-06).

## What was tried
- Read SPEC.md, ROADMAP-v2.md §W6, METHOD.md, popindex/types.py, decisions/W6-location.md (the owner
  approved the #6 *direction* only; contract text and scoring rule are still open).
- Fetched the Wikimedia DP README pages (current, 2017–2023, pre-2017), the Wikimedia/Tumult paper,
  the Country and Territory Protection List, the GDELT DOC 2.0 launch post, the GKG codebook, the
  GDELT terms, the Google Trends FAQ, the Trends API alpha post and coverage of it.
- Live probes: the DP dataset directory has daily files through 2026-11-06 (~1-day lag, ~17 MB/day),
  with rows `country, ISO2, project, page_id, title, QID, count`.

## What was learned
- The Wikimedia DP per-country dataset joins on **Wikidata QID**, which is our person_id, so no
  name matching is needed. Floors are 90/550/1000 views by country risk tier, and 16 countries
  (China, Russia, Iran…) are never published.
- GDELT source country = outlet location (press attention), not reader location. Mentioned
  locations = what a story is about, so they're the wrong signal for attention.
- Google Trends per-region normalization is monotone within a region-day, so it's harmless to a
  rank index. Access, though, is an alpha by application only, so it needs the owner.
- The key method result: **sum counts over a region, then rank** makes splitting, merging or
  relabelling countries change nothing, exactly. Averaging per-country scores fails (worked 3-person
  counterexample in the report, §2.2). Country shards as global sources reproduce the v1 split attack.

## Dead ends
- GDELT `timelinesourcecountry` probes were throttled ("one every 5 seconds"), probably because
  of shared traffic. Whether it returns raw counts or shares is **unverified**.
- The Wikimedia API reference pages returned no usable text through the fetcher. I used the
  python-mwviews source and raw API responses for `top-by-country` / `top-per-country` instead.
- I didn't find the licence statement on `analytics.wikimedia.org/published` itself. The CC0
  statement comes from dumps.wikimedia.org's Analytics page (marked unverified for this dataset).

## For later tasks
- Questions Q1–Q8 in the report need a `human` task. Don't build location scoring before the
  answers.
- Use `tests/acceptance_v2/` (not `tests/v2/`, which already holds W3 alias tests) for any frozen v2
  contract tests.
