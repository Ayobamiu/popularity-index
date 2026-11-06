# Logbook: build-source-wikipedia (2026-11-05)

Task: add the Wikipedia pageviews source plugin + committed snapshot.
This took several attempts, each capped at 60 min; the Wikimedia throttle is the
bottleneck, so the fetch is fully resumable from a raw-response cache.

## What was built

- `popindex/sources/wikipedia.py`: `SOURCE = SnapshotSource("wikipedia")`,
  reusing build-core's helper (reads `data/snapshots/wikipedia.csv.gz` +
  `.meta.json` offline; auto-discovered by `registry()`).
- `scripts/refresh_wikipedia.py`: stdlib-only fetch script following the
  recipe in `research/sources.md` ("Source `wikipedia`"):
  1. Batch-resolve all 210 QIDs to sitelinks via Wikidata `wbgetentities`
     (50 per request), cached at `data/raw/wikipedia/sitelinks/<QID>.json`.
  2. One request per article over the whole window
     (`https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{project}/all-access/user/{title}/daily/20250101/20261031`),
     cached at `data/raw/wikipedia/pageviews/<lang>__<title>.json`.
  3. Daily value = sum of `views` across fetched editions; missing day = 0.
     Values are exactly what the API returned (summed), never edited.
  - `--offline` rebuilds the snapshot from the cache only, keeping just the
    people whose chosen editions are *all* cached. Partially-fetched people
    are excluded, not included with an understated partial sum. The excluded
    QIDs are listed in `wikipedia.meta.json` `notes`.
- `tests/test_sources_wikipedia.py`: registry presence, offline load,
  >=100 people, dates in window, all 669 days per person, meta keys,
  person/date filtering, nonzero Taylor Swift January views.
- `data/snapshots/wikipedia.csv.gz` + `data/snapshots/wikipedia.meta.json`.

## Language cap decision

The task allowed capping to "top ~20 languages". I cap to **10**: English,
then the person's sitelinks intersected with the fixed list
`en es de fr ru it ja pt zh pl` (high-traffic editions). Why:
- Picking each person's top editions by views would mean fetching every
  edition first (Taylor Swift has 179), which defeats the cap. A fixed list is
  deterministic and documented in meta.json.
- An earlier attempt fully fetched 20 people at 20 languages. The 10-language
  sum kept >=92.6% of the 20-language total for each person (95.6% overall),
  and only one adjacent pair of ranks out of 20 swapped. The score uses ranks
  only, so the effect is negligible. A 20-language run would take 3.5+ hours.
- Known bias: people famous mainly in editions outside the list (e.g. hi, ar,
  ko, id, tr) are under-counted relative to European/East Asian figures.
  Adding editions later only requires extending `TOP_LANGS` and re-running.

## Rate limiting (measured)

- The pageviews API returns 429 after a burst of ~16 requests, with a
  Retry-After of ~30-50 s, regardless of 0.5-3 s spacing. Effective rate is
  ~10 articles/min. The script honors every Retry-After and backs off
  exponentially. Zero hard failures were seen.
- User-Agent `popindex/0.1 (research)` as the task specified. Wikimedia's UA
  policy asks for a contact point; a future refresh should use
  `popindex/0.1 (+<repo URL>)` as research/sources.md recommends.

## Coverage and sanity checks

- **159 of 210 reference people** are in the snapshot, each with all 669
  days (106,371 rows). The other **51** are excluded because the attempt hit
  its time limit before all their editions were fetched. Their QIDs are
  listed in `wikipedia.meta.json` `notes`. They are the last 51 rows of
  people.csv; by field: internet 17, literature 13, tech 9, religion 7, business 5.
- Top window totals: Donald Trump 72.3M, Cristiano Ronaldo 50.7M, Elon Musk
  47.4M, Lionel Messi 43.9M. Lowest included: Wizkid 0.52M.

- Taylor Swift (Q26876), 2025-01-01: en.wikipedia alone 25,517 (the same
  number as the example in research/sources.md); the 10-edition sum is 39,861.
- No included person has a zero total over the window.

## Notes for later tasks

- To finish coverage, run `python scripts/refresh_wikipedia.py` (it resumes
  from `data/raw/wikipedia/`; the remaining editions need ~1 h). Then commit
  the regenerated snapshot and meta.
- `data/raw/wikipedia/` (raw API responses) is committed so every snapshot
  value can be audited back to a response and refreshes resume.
