# b-w2-source-b-v2 — Build W2: second new free keyless source plugin

Date: 2026-11-07. Role: builder.

## What
Built candidate #2 of "Build now (free, keyless)" in research/v2/W2-platforms.md, **Common Crawl
News** (CC-NEWS), as the plugin `ccnews`. It differs from b-w2-source-a-v2's `mastodon`
(social hashtags) — this is a news-article count with backfill possible to 2016.

- `popindex/sources/ccnews.py` — one module, auto-registered (`SOURCE`), no core changes, no edits
  to `popindex/types.py` or `tests/acceptance/`.
- `scripts/refresh_ccnews.py` — builds the snapshot; `--workers` caps concurrent HTTP streams.
- `data/raw/ccnews/<YYYY>/<MM>/<file>.json` — committed per-WARC summaries (per UTC day: HTML
  response count; per person: sorted 16-hex SHA-1 prefixes of matching article URLs). No text.
- `data/snapshots/ccnews.csv.gz` + `ccnews.meta.json` — real counts (see Data below).
- `tests/test_sources_ccnews.py` — offline (sockets blocked): uniform name rule, WARC parsing
  (only HTTP-200 HTML `response` records), distinct-URL dedup across files, day completeness,
  resumable cache on the live path, and snapshot == committed raw summaries.
- METHOD.md `## Sources`: new `ccnews` row.

## Free / keyless / terms (checked 2026-11-07)
- `https://data.commoncrawl.org/crawl-data/CC-NEWS/2026/11/warc.paths.gz` returned HTTP 200 without
  a key (71 files listed for 2026-11-01..07); a WARC range request returned 206 at ~24.5 MB/s.
- Terms https://commoncrawl.org/terms-of-use (effective 2024-03-07): non-exclusive licence to access
  and use the service for "innovation, education and research"; respect third-party rights in
  crawled content. No clause on automated access rate or computing statistics. We keep counts and
  URL hashes only.

## Method (uniform rule)
Value = distinct article URLs per person per UTC day (`WARC-Date`, i.e. fetch time — so a day never
changes after publication) among HTTP-200 `text/html` responses whose raw page bytes contain the
person's name (people.csv, NFC, lower-cased) as a whole phrase. Same "quoted full name" rule as
GDELT. Known limits (same for everyone): names written as HTML entities, non-UTF-8 pages, upper-case
non-ASCII letters (`BEYONCÉ`) are missed; when one name is a prefix of another at the same position
(`Ye` / `Ye West`), the longer one wins at that position.

## Engineering decisions
- Speed: the previous attempt's single alternation regex over decoded text ran at ~6 MB/s
  (measured on 520 MB of real WARC). Matching on bytes with a prefix-trie regex gives identical
  matches (2,753 = 2,753 on the sample) at ~34 MB/s.
- WARCs are streamed, never stored (disk had 6.5 GB free; a day is ~13 GB).
- `lag_days = 2`: a day is complete only once a file starting on the next day is listed (~02:30
  UTC + publication). If asked for an incomplete day `fetch_latest` returns nothing for it.
- Rate: sequential per worker with exponential back-off on 429/5xx/"Slow Down" 503; descriptive
  User-Agent without email.

## Data
Real pull on 2026-11-07 (attempt 3 finished the scan the earlier attempts started) of every WARC holding UTC day
**2026-11-05**: 13 files (`CC-NEWS-20261104233717-00103` … `CC-NEWS-20261105233614-00115`). The first
file spills in from 11-04 and the last one spills into 11-06. Only the 11-05 records count.
- 256,137 HTTP-200 HTML responses on 2026-11-05 (sum of per-file `html` counts). Five parallel
  streams took about 10 min wall-clock.
- `data/snapshots/ccnews.csv.gz` (1.3 KB): 210 people × 1 day. 204 of the 210 values are nonzero,
  with 116,704 person-URL matches in total. The highest are Donald Trump (Q22686) at 25,995,
  Cristiano Ronaldo (Q11571) at 13,076 and Elon Musk (Q317521) at 6,755.
- `data/raw/ccnews/2026/11/*.json`: 13 summaries, 2.4 MB in total (counts and URL-hash prefixes only).
- The scan is resumable: attempts 1 and 2 were interrupted after 3 files, and attempt 3 reused their cached
  summaries and scanned only the remaining 10.

## For later tasks / owner
- Cost: each day downloads ~13 GB (~13 one-GB WARC files). One stream ≈ 30 min/day of scanning;
  the daily update will take that long for `ccnews`. A full backfill of the v1 window
  (2025-01..2026-10, ~670 days) would be ~9 TB — not done; it needs an owner decision (and maybe
  a cloud job near the data in us-east-1).
- The committed snapshot sits outside the v1 window, so v1 results and LOPO are unchanged (LOPO
  already ignores sources without data in its window).
- Weighting / whether news counts belong next to GDELT (both news; shared-bias risk, W10) is an
  owner decision, not made here.
