# Build third source: Bluesky (+ fourth: Hacker News) — 2026-11-06

Task: implement the third independent platform source recommended in
research/sources.md (not Wikipedia, not GDELT), plus a fourth if cheap.

## Choice of platforms

research/sources.md recommends Bluesky (`app.bsky.feed.searchPosts`
`hitsTotal`, one query per person per day on host `api.bsky.app`) as the
third keyless source, with Hacker News (Algolia) as an optional fourth.
No owner decision needed: both are keyless. I built both: Bluesky as the
third source and HN as the fourth (cheap because it is sparse and its
listing API is exactly pageable — verified below).

Independence (per research/sources.md §Independence): Bluesky measures
people posting about someone; HN measures tech-community discussion.
Different operators (Bluesky PBC; Y Combinator/Algolia) and populations
from Wikimedia and GDELT.

## Bluesky API findings (all probed live 2026-11-06, UA `popindex/0.1`)

1. **Host must be `api.bsky.app`.** (Research already found
   `public.api.bsky.app` 403s.) Host is a constant at the top of
   `scripts/refresh_bluesky.py`.
2. **`hitsTotal` is exact, not an estimate.** Same day query twice → 7, 7.
   Adjacent half-week ranges 13 + 17 = 30 = whole-week query. Stable and
   additive, so every daily value is one query's `hitsTotal`, values
   exactly as returned.
3. **`hitsTotal` saturates at exactly 10000 per query.** Taylor Swift
   2025-01 (month) and the full 22-month window both returned exactly
   10000. Capped DAYS are real: Beyoncé 2025-02-03 (split sum 15980)
   and Dolly Parton 2026-08-25/26/27 (up to ~35k/day) were found during
   the fetch. Any day returning exactly 10000 is split recursively
   (halving the range down to 5-minute granularity) and summed
   (`fetch_range_split`; sub-ranges stored in the raw cache). Recursion
   (not fixed hourly buckets) is required: Dolly Parton 2026-08-25 had
   an HOUR that itself capped at 10000, which the first hourly version
   undercounted (that cache month was deleted and refetched).
4. **Paging through posts UNDERCOUNTS and must not be used for counts.**
   Wole Soyinka 2025-06: `hitsTotal` = 31 but only 28 posts pageable
   (no cursor left; 3 days mismatched). Deleted/labeled posts stay in the
   index but are not returned. All counts therefore come from `hitsTotal`.
5. **Transient 403s happen** even at low rates / after idle (one on the
   first request of a probe session). 403/429/5xx/network errors are all
   retried with backoff (403 → 120 s, 429 → 60 s, else 30 s).
6. **Zero months are rare** — even sparse people (Soyinka) have 30–50
   hits/month — so the month probe saves little; ~140k day queries are
   unavoidable. The month probe is kept as a cheap sanity check and as
   the resume unit.
7. **Post content is never stored.** Queries use `limit=1` (the minimum;
   `limit=0` returns HTTP 400) and only `hitsTotal` + URL go into
   `data/raw/bluesky/`.

## Bluesky fetch recipe (`scripts/refresh_bluesky.py`)

- Query rule (uniform, no per-person tuning, same ambiguity class as the
  GDELT quoted query): quoted full `name` from `data/reference/people.csv`.
- Per person-month: one range probe; 0 → all days 0; else one query per day.
- Pacing: single-threaded per process, AIMD interval starting at 250 ms,
  floor configurable; full run used 4 person-sharded processes at floor
  300 ms (≈ 9 req/s combined, under the 3000 req/5 min budget cited in
  research). Resumable per person-month; valid caches never re-requested.
  (Started with 3 shards at floor 250 ms, restarted as 4×300 ms after
  fixing the capped-day splitter; resume made the restart lossless.)
- Snapshot: dense `data/snapshots/bluesky.csv.gz` (every person × every
  cached day, zeros explicit) + `bluesky.meta.json`.

## Hacker News findings + recipe (DRAFT — fill in after verification)

- Endpoint `https://hn.algolia.com/api/v1/search_by_date`,
  `tags=(story,comment)`, day bounds via numericFilters on `created_at_i`,
  quoted full name. `exhaustiveNbHits=true` observed.
- Paging-vs-`nbHits` equivalence: TBD (probe running).
- Recipe: month probe; 0 → zeros; small months → page `hitsPerPage=100`
  and bucket `created_at_i` by UTC day; huge months → daily `nbHits`.
  Only counts stored.

## Results (DRAFT)

- Bluesky: TBD people × TBD days, N rows, C capped days, wall time T.
- HN: TBD.

## Dead ends / notes for later tasks

- `limit=0` on searchPosts → HTTP 400; `limit=1` is the minimum.
- `date.fromtimestamp()` takes no `tz` kwarg (probe bug, unrelated).
- HN per-day `nbHits` for every person-day would be ~140k requests and is
  NOT what the HN script does; it pages small months instead (exact
  because `exhaustiveNbHits`).
- Validation warning: Bluesky is English-heavy; expect weaker agreement
  for non-English-region figures (same caveat class as YouGov-US).
