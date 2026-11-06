# Build third source: Bluesky (+ fourth: Hacker News) — 2026-11-06

Task: implement the third independent platform source recommended in
research/sources.md (not Wikipedia, not GDELT DOC news), plus a fourth if
cheap. Two attempts: attempt 1 (muse) wrote all code/tests and started both
fetches but timed out mid-fetch; attempt 2 (this entry) resumed from cache,
finished HN, pushed Bluesky to 152 people, rebuilt, verified, done.

## Choice of platforms

research/sources.md recommends Bluesky (`app.bsky.feed.searchPosts`
`hitsTotal`, one query per person per day on host `api.bsky.app`) as the
third keyless source, with Hacker News (Algolia) as an optional fourth.
No owner decision needed: both are keyless. I built both. HN finished
first and is the most complete source in this worktree; Bluesky is
partial (70% of person-months) but well above the 100-person test bar.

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
   10000. Capped DAYS are real and common for Trump (285 of his days).
   Any day returning exactly 10000 is split recursively (halving the
   range down to 5-minute granularity) and summed (`fetch_range_split`;
   sub-ranges stored in the raw cache). Recursion (not fixed hourly
   buckets) is required: Dolly Parton 2026-08-25 had an HOUR that
   itself capped at 10000, which the first hourly version undercounted
   (that cache month was deleted and refetched). One old-schema record
   remains (Beyoncé 2025-02-03, `hours` array, sum 15980); its max hour
   is 3621 < 10000 so the hourly sum is exact — no refetch needed.
4. **Paging through posts UNDERCOUNTS and must not be used for counts.**
   Wole Soyinka 2025-06: `hitsTotal` = 31 but only 28 posts pageable
   (no cursor left; 3 days mismatched). Deleted/labeled posts stay in the
   index but are not returned. All counts therefore come from `hitsTotal`.
5. **No throttling observed.** Across 102,535 requests (peak ~45/s from
   12 processes) there were zero 429/403; the only failures were 10
   transient network errors (status=0), all retried fine. The cited
   "3000 req/5 min" budget looks conservative, but the AIMD pacer +
   backoff (403 → 120 s, 429 → 60 s, else 30 s) stays in the script in
   case the limiter bites from another network.
6. **Zero months are ~nonexistent** — even sparse people have hits every
   month — so ~31 requests per person-month are unavoidable (~145k for
   the full universe). The month probe is kept as a sanity check and as
   the resume unit.
7. **Post content is never stored.** Queries use `limit=1` (the minimum;
   `limit=0` returns HTTP 400) and only `hitsTotal` + URL go into
   `data/raw/bluesky/`.

## Bluesky fetch recipe (`scripts/refresh_bluesky.py`)

- Query rule (uniform, no per-person tuning, same ambiguity class as the
  GDELT quoted query): quoted full `name` from `data/reference/people.csv`.
- Per person-month: one range probe; 0 → all days 0; else one query per day.
- Pacing: single-threaded per process, AIMD interval (start 0.25–0.4 s,
  floor configurable, raster 0.15 s). Resumable per person-month; valid
  caches never re-requested; person-sharded (`--shard/--num-shards`).
  Re-sharding mid-run (4→6→12 here) is lossless because of the cache.
- Snapshot: dense `data/snapshots/bluesky.csv.gz` (every cached
  person-day, zeros explicit) + `bluesky.meta.json` with a coverage line.

## Hacker News findings + recipe (`scripts/refresh_hackernews.py`)

- Endpoint `https://hn.algolia.com/api/v1/search_by_date`,
  `tags=(story,comment)`, day bounds via numericFilters on `created_at_i`,
  quoted full name. `exhaustiveNbHits=true` observed.
- Paging-vs-`nbHits` equivalence verified live: sampled day buckets from
  paged months equal the same days' direct `nbHits` (1=1, 1=1, 4=4, 1=1),
  and the script falls back to daily queries if a paged total ever
  disagrees with the probe (exercised once in the full run:
  `daily-fallback: 1`).
- Recipe: month probe; 0 → zeros (2489 months); small months (≤2000
  hits) → page `hitsPerPage=100` and bucket `created_at_i` by UTC day
  (2130 months, usually 1 request instead of ~31); huge months → daily
  `nbHits`. Only counts stored, never item text.
- Pace 0.45 s (~2.2/s, under the 10k/hour budget). Full run: 16.7 min
  single-process, 6933 requests, zero failures. No sharding needed.

## Results (attempt 2 final, verified 2026-11-06 ~08:10 UTC)

- **Hacker News: COMPLETE — 210/210 people, 140,490 rows (210×669 days),
  `hackernews.csv.gz` (357K) + meta.** Methods: 2489 zero-month, 2130
  paged, 1 daily-fallback. Raw cache 39M committed.
- **Bluesky: partial — 3214/4620 person-months (70%), 152/210 people
  with rows (140 complete over the full window), 97,723 rows, 295
  capped days (Trump 285, Parton 3, rest ≤2), 0 censored sub-ranges,
  `bluesky.csv.gz` (374K) + meta.** Raw cache 44M committed.
- Tests: `tests/test_sources_bluesky.py` (4) + `test_sources_hackernews.py`
  (4) + gdelt (4) + index (10) = **22 passed**; `tests/acceptance/
  test_scalable.py` **3 passed**; registry = bluesky/gdelt/hackernews;
  frozen contract (`tests/acceptance`, `popindex/types.py`) unchanged
  from `contract-v1` (verified via git diff).
- Bug fixed in attempt 2: the Bluesky `source_url_template` used a
  `{HOST}` placeholder, so `test_meta_documents_provenance` (which
  requires the literal `bsky.app`) failed; the template now carries the
  real host `api.bsky.app`. Also added honest `Coverage at build: …`
  lines to both metas' notes.

## For later tasks

- **To finish Bluesky** (~1400 person-months left, ~25 min at 12 shards):
  `uv run python scripts/refresh_bluesky.py --shard S --num-shards 12
  --floor 0.15 --start-interval 0.3 --no-rebuild` for S in 0..11, then
  `--rebuild-only`, then re-run the tests. Resume is automatic.
- **Why Bluesky is partial:** 210 people × 669 days ≈ 145k day queries
  at ~45/s ≈ 55 min minimum, more than one 60-min attempt allows
  alongside HN + verification. Scope was reduced per the attempt-cap
  rule; HN (complete, 210/210) is the robust third source, Bluesky
  (152 people) the fourth. Nothing was fabricated or scraped.
- `tests/acceptance/test_real_world.py` does not collect in this
  worktree (`No module named 'popindex.validate'`) — that module is
  another task's deliverable, unrelated to this change.
- Validation warning: Bluesky is English-heavy; expect weaker agreement
  for non-English-region figures (same caveat class as YouGov-US).

## Dead ends / notes

- `limit=0` on searchPosts → HTTP 400; `limit=1` is the minimum.
- `date.fromtimestamp()` takes no `tz` kwarg (probe bug, unrelated).
- HN per-day `nbHits` for every person-day would be ~140k requests and is
  NOT what the HN script does; it pages small months instead (exact
  because `exhaustiveNbHits`).
- Shell `&` backgrounding is rejected in this environment; long fetches
  run as managed `muse.bash` sessions (yield + session persists) and
  are stopped with `muse.bash_input terminate`. Attempt timeout kills
  them, so resumable caches are what make multi-attempt fetching work.
- One HN month disagreed between paged total and probe `nbHits` and
  took the daily-fallback path — the safety net works; no action needed.
