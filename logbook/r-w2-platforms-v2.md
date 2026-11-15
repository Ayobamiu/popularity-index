# 2026-11-07 — research W2: platform survey ranked by value vs cost (retry)

## Output
- `research/v2/W2-platforms.md`: comparison table (21 required platforms + Dailymotion, Deezer,
  Stack Exchange, Lemmy, GDELT TV), value-vs-cost ranking, groups (a)/(b)/(c), two build-now
  candidates with exact endpoints, owner options and a recommendation. 85 numbered sources. No code changed.

## What was tried
1. Read SPEC.md, ROADMAP-v2.md (W2), METHOD.md, `popindex/sources/*` (v1 sources are Wikipedia,
   GDELT, Hacker News, Bluesky) and the v1 `research/sources.md` for URLs to reuse.
2. Web search (Keenable) for each platform's access route, cost, terms and history.
3. Live keyless probes on 2026-11-07: Mastodon `/api/v1/tags/taylorswift` (7-day history, keyless);
   CC-NEWS `warc.paths.gz` (403 files in Jan 2025, about 1.07 GB each); Dailymotion `/videos`
   (keyless, but `total` caps at 1000); Deezer `/search/artist` (keyless); Lemmy `/api/v3/search`
   (keyless); GDELT TV (needs a station).
4. Checked that the cited ToS/API-terms URLs return HTTP 200. The Yandex Wordstat terms page
   returned 429, so it is marked unverified. The guessed Media Cloud ToS URL returned 404, so it
   was dropped.

## Key findings
- Group (a) top 2: **Mastodon tag history** (keyless, mastodon.social terms allow API access and
  indexing. Only about 7 days of history, so it must be collected daily from now on) and
  **Common Crawl News** (keyless, open terms, daily since 2016, heavy at about 430 GB/month).
- Dailymotion and Deezer are keyless in practice, but their terms forbid it. Dailymotion bans
  automated access without written approval. Deezer is non-commercial only. Both go to the owner.
- Naver DataLab and Google Trends return relative values (max = 100 per request). Using them needs
  an anchoring rule (W4) so that units stay consistent.
- Baidu Index has no API, and its login token expires within 24h, which breaks "no human input".
  Bilibili's ToS bans crawlers. Weibo reportedly needs a Chinese business licence. All are
  infeasible.

## Open for later tasks
- Owner 'human' task: options B1–B6 in the "Owner decision needed" section (recommend B2 + B4).
- Builders: `popindex/sources/mastodon.py` and `popindex/sources/ccnews.py` need no decision.
  The Mastodon plugin must be wired into the W5 daily update, because it cannot be backfilled.
