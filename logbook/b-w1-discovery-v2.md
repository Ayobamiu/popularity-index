# Logbook: b-w1-discovery-v2 (build W1 discovery prototype, research data only)

Date: 2026-11-07. Role: builder.

## Scope guard
- This is research data only. `popindex/discovery/` is imported nowhere except the `discover` CLI branch in `popindex/__main__.py`, and it is imported lazily, inside that branch.
- It makes no change to `popindex/index.py`, sources, `update.py`, `validate.py`, `data/reference/people.csv`, METHOD.md, `popindex/types.py` or `tests/acceptance/`.
- A test (`test_discovery_is_not_used_by_scoring_or_the_universe`) enforces this. It checks that no other popindex module mentions `discovery`, and that importing index/update/validate does not load it.

## What was built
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

## Attempt history
- Attempts 1–3 (prior agents) left the module, fixtures, tests, and two of three live CSVs, but timed out before `research/v2/w1-discovery-results.md` and `discovery-wiki-top-*.csv` were durable on this worktree.
- This attempt (continue-from-cache):
  - Confirmed offline tests pass (8/8).
  - Fixed `http_fetch` to drain/close HTTPError bodies (avoids CLOSE_WAIT pile-up under Wikimedia 429s).
  - Resumed a live run for 2026-11-05 from `.popindex-cache/discovery-live/` and completed all three rules.
  - Wrote `research/v2/w1-discovery-results.md` with the counts.

## Live counts (2026-11-05)
| rule | CSV rows | population | notes |
|---|---:|---:|---|
| wiki-top | 8,431 | 8,431 | `ko` skipped (404); 23 editions returned lists |
| gdelt-persons | 5,580 | 25,346 | 12/12 sampled GKG files; CSV threshold ≥2 articles |
| wikidata-humans | 994 | 4,848,635 | COUNT at run time; sample de-duped from LIMIT 1000 |

## Assumptions
- 2026-11-05 is the run date. It is a recent day whose top lists and GKG files were published when run (Wikimedia still lagged on `ko` for that day).
- The Wikidata count has no history, so its "date" is only a label. The count is the endpoint's state at run time (2026-11-07).
- `count` means something different for each rule (views, articles, sitelinks), and counts are not comparable across rules. This is stated in the results doc.

## Verification (this worktree / continue-from-cache)
- Re-ran gates after resume: frozen `contract-v1` paths unchanged; `tests/test_discovery.py` 8/8; full `uv run pytest tests -q` **285 passed**.
- Live CSVs and `research/v2/w1-discovery-results.md` already present from the prior continue-from-cache attempt; no re-fetch needed.
- No further code changes required for the reviewer criterion.

## Attempt 3 of 3 (worktree b-w1-discovery-v2-6)
Continued from preserved tree at `ec6b014`. No code changes: the prototype, fixtures, live CSVs, results doc, and logbook were already complete. Re-verified only:

- `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` → ok
- `uv run pytest tests/test_discovery.py -q` → 8 passed
- `uv run pytest tests -q` → **285 passed** in ~8 min
- `research/v2/w1-discovery-results.md` and `logbook/b-w1-discovery-v2.md` present

Earlier wall-clock timeouts were from live Wikimedia/GDELT fetches under rate limits; offline tests and the full suite alone finish in under 10 minutes. Live outputs for 2026-11-05 stay as committed research data.
