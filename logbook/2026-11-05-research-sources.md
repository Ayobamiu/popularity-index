# 2026-11-05 — research-sources

**Task:** choose ≥3 real, independent, keyless platforms with daily per-person counts for 2025-01-01..2026-10-31. Output: `research/sources.md`.

## What I tried
- Ran live requests with `curl` against Wikipedia pageviews, Wikidata sitelinks, GDELT DOC (`timelinevolraw`), GDELT TV, Bluesky `searchPosts` (two hosts), HN Algolia, Reddit `search.json`, Mastodon trends and search, the Google Trends explore endpoint, YouTube Data API v3, and Internet Archive advanced search.
- Used web search to check docs, rate limits and history depth (GDELT, Wikimedia UA policy, Bluesky).

## What I learned
- **Wikipedia:** works keyless and returns the whole window in one call per article and language. Taylor Swift has 179 sitelinks.
- **GDELT DOC:** one 10-month window (2025-01..10) returned daily `value` (raw article count) plus `norm` (total articles that day). Old data is still served even though the "official" window is 3 months.
- **Bluesky:** `api.bsky.app` answers unauthenticated and returns `hitsTotal` for a `since`/`until` day window, which gives a direct daily count (947 on 2025-01-01, 4633 on 2025-08-12). **`public.api.bsky.app` returns 403** for search.
- **HN Algolia:** works but needs `()<>=` URL-encoded (otherwise HTTP 400). The data is very sparse for non-tech people.
- **Not viable keyless:** Reddit (403, OAuth required), YouTube (403, key required, and no daily history anyway), Google Trends (429, no official public API), Mastodon (no history and no unauthenticated search).

## Dead ends
- **GDELT rate limiting is harsh and sticky.** After about 3 requests spaced 6 s apart, every request got 429 for more than 5 minutes, even after a 75 s pause. A 22-month window returned an empty body. The builder needs ≥6 s spacing, ≤6-month chunks, long backoff, and resumable caching.
- **GDELT TV API:** returned `{}` with `market:"National"` and requires a station. It is US-only and overlaps with GDELT DOC, so I dropped it.

## Decision
Build **wikipedia + gdelt + bluesky**, with hackernews optional. No owner decision is needed for a third source.
