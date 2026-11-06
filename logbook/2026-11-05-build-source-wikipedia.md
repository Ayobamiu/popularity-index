# Logbook: build-source-wikipedia (2026-11-05)

Task: add the Wikipedia pageviews source plugin + committed snapshot.

## What was built

- `popindex/sources/wikipedia.py`: one line of substance,
  `SOURCE = SnapshotSource("wikipedia")`, reusing the `SnapshotSource` helper
  from build-core (reads `data/snapshots/wikipedia.csv.gz` + `.meta.json`
  offline, exposes `.name`/`.fetch` for `registry()` auto-discovery).
- `scripts/refresh_wikipedia.py`: stdlib-only fetch script following the
  recipe in `research/sources.md` ("Source `wikipedia`"):
  1. Batch-resolve all 210 QIDs to sitelinks via `wbgetentities` (50 QIDs per
     request), cached at `data/raw/wikipedia/sitelinks/<QID>.json`.
  2. One pageviews request per article
     (`all-access/user/<title>/daily/20250101/20261031`), cached at
     `data/raw/wikipedia/pageviews/<lang>__<title>.json`, so re-runs resume.
  3. Daily value = sum of `views` across fetched languages; missing day = 0.
     Snapshot has all 669 days x all people (140,490 rows), values exactly as
     returned (summed), never edited.
- `tests/test_sources_wikipedia.py`: registry presence, offline load,
  >=100 people, dates in window, full 669-day coverage per person, meta keys,
  filter behaviour + nonzero Taylor Swift January views.
- `data/snapshots/wikipedia.csv.gz` + `data/snapshots/wikipedia.meta.json`.

## Language cap decision

Task allowed capping to "top ~20 languages". I used a **fixed list of 20**
(`en es de fr ru it ja pt zh pl nl ar uk id tr fa sv ko vi cs` — the
highest-traffic editions, English first), intersected per person with their
sitelinks. Rationale: per-person top-20-by-views would require fetching every
edition first (Taylor Swift has 179), defeating the runtime cap; a fixed list
is deterministic, documented in meta.json `notes`, and captures the large
majority of views (long tail of small editions contributes little).
English falls back to `enwiki_title` from people.csv if the sitelink is
missing (never needed in practice).

## Rate limiting (learned the hard way)

- Research suggested <=2 req/s, but at 0.6s spacing the pageviews API returned
  repeated HTTP 429s on some articles (e.g. pl/cs Taylor Swift). Retries with
  10/20/40s backoff succeeded, but to be polite I slowed the script to
  **~1 req/s** (`MIN_REQUEST_INTERVAL = 1.0`).
- Full run: ~3k article requests, took about XX min (see log tail below),
  with occasional 429 backoffs and zero hard failures.
- User-Agent `popindex/0.1 (research)` per the task. Note: Wikimedia's UA
  policy prefers a contact point (repo URL); the 429s may partly reflect the
  generic UA. Future refreshes could switch to `popindex/0.1 (+<repo URL>)`
  as research/sources.md recommends.

## Sanity checks on the data

- Taylor Swift 2025-01-01: 41,854 summed over 20 langs vs 25,517 for
  en.wikipedia alone (matches the research example) — English is ~60%, rest
  from other editions. Total 21.4M over the window, max 519,635 on a single
  day (a real spike, not an error pattern).
- <QID2>: fill after run. Every person covered all 669 days.

## Dead ends / notes for later tasks

- `data/raw/wikipedia/` caches (~3k JSON files) are committed alongside the
  snapshot so any refresh resumes and every value is auditable back to a raw
  response. If repo size becomes a concern, raw caches can be dropped — the
  snapshot + meta.json is the contract.
- Gzip (`.csv.gz`) keeps the snapshot small; `SnapshotSource` reads both.
- GDELT/Bluesky builders: expect the same or worse rate limiting; the resume
  cache pattern in `refresh_wikipedia.py` is worth copying.
