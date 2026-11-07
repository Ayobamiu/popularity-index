# Logbook: b-w1-discovery-v2 (build W1 discovery prototype, research data only)

Date: 2026-11-07. Role: builder. Attempt 3 (it continues the interrupted attempt 1 snapshot; attempt 2 left no new work).

## Scope guard
- This is research data only. `popindex/discovery/` is imported nowhere except the `discover` CLI branch in `popindex/__main__.py`, and it is imported lazily, inside that branch.
- It makes no change to `popindex/index.py`, sources, `update.py`, `validate.py`, `data/reference/people.csv`, METHOD.md, `popindex/types.py` or `tests/acceptance/`.
- A test (`test_discovery_is_not_used_by_scoring_or_the_universe`) enforces this. It checks that no other popindex module mentions `discovery`, and that importing index/update/validate does not load it.

## What was built (attempt 1, kept; verified in attempt 3)
- `popindex/discovery/__init__.py` has one function per entry rule in research/v2/w1-universe.md:
  - `wiki_top`, rule (a), Wikipedia part: Wikimedia Pageviews daily top-1000 for 24 editions → QIDs via `pageprops` → humans (P31=Q5) via QLever SPARQL. count = views summed over editions.
  - `gdelt_persons`, rule (a), news part: GDELT GKG V1PERSONS from 12 of the 96 15-minute files (one every 2 hours). count = articles naming the person. Names are unresolved (qid empty), because W3 resolves names. Only names in ≥2 articles are written to the CSV; the population counts every distinct name.
  - `wikidata_humans`, rule (b): a SPARQL COUNT of humans with ≥1 Wikipedia sitelink (the full population), plus a top-1000-by-sitelinks sample in the CSV. count = sitelinks.
- Every rule takes an injectable `fetcher(url, data=None, accept=...) -> bytes`. `RecordedFetcher` replays `tests/fixtures/discovery/index.json`, which is keyed by a hash of the URL and POST body.
- CLI: `python -m popindex discover --rule {wiki-top|gdelt-persons|wikidata-humans|all} --date D [--out-dir]`. It writes `research/v2/data/discovery-<rule>-<D>.csv` (columns qid, name, rule, count) and prints one summary line per rule: candidates written, population, notes.
- Fixtures (about 340 KB) were recorded live by `scripts/record_discovery_fixtures.py`:
  - the yo + ha top lists for 2026-11-04, plus their pageprops and SPARQL calls;
  - a Wikidata count with a top-5 sample;
  - two GKG files for 2026-11-06, truncated to 40 rows.
- `tests/test_discovery.py` has 8 offline tests behind a socket guard. The fixture-based per-wiki counts match the research table (ha 650/214, yo 320/39).

## Attempt 3
- Ran `uv run pytest tests/test_discovery.py -q`: 8 passed.
- Live runs for 2026-11-05: see research/v2/w1-discovery-results.md for the numbers.
  - gdelt-persons was re-run to capture its printed counts. The CSV came out identical (5,580 rows).
  - wikidata-humans was re-run. The population is 4,848,543, and the CSV has 994 rows because of label de-duplication (see the results doc).
  - wiki-top was run live for the first time (attempt 1 was interrupted before it).
- Wrote research/v2/w1-discovery-results.md.

## Assumptions
- 2026-11-05 is the run date. It is the most recent date whose top lists and GKG files were all published when I ran this (Wikimedia lags by a day or more per wiki).
- The Wikidata count has no history, so its "date" is only a label. The count is the endpoint's state at run time (2026-11-07).
- 'count' means something different for each rule (views, articles, sitelinks), and counts are not comparable across rules. This is stated in the results doc.
