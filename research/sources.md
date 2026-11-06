# Data sources and prior art for the Popularity Index

Researcher task `research-sources`, run on 2026-11-05. Target window: **2025-01-01 .. 2026-10-31**, daily per-person counts, keyless, within ToS.

How to read this: each claim has a URL. **[RAN]** means I ran the request myself from this machine on 2026-11-05, and the result shown is what came back. **[UNVERIFIED]** means the claim comes from documentation or third-party sources and I did not test it.

## Summary table

| Source | Keyless? | Daily? | Covers 2025-01..2026-10? | Global? | Verdict |
|---|---|---|---|---|---|
| Wikipedia pageviews (all languages via Wikidata) | yes [RAN] | yes [RAN] | yes (data since 2015-07) | yes, ~300 language editions | **BUILD** |
| GDELT DOC 2.0 `timelinevolraw` | yes [RAN] | yes [RAN] | yes for 2025 [RAN]; 2026 not re-tested (rate-limited) | yes, 65 languages | **BUILD** (rate limits are strict) |
| Bluesky AppView `searchPosts` (`hitsTotal`) | yes, on `api.bsky.app` [RAN] | yes, via `since`/`until` [RAN] | yes, 2025-01-01 returned hits [RAN] | global user base, English-heavy | **BUILD** |
| Hacker News Algolia | yes [RAN] | yes [RAN] | yes | tech niche only | optional 4th source |
| GDELT TV API 2.0 / Internet Archive TV | yes | yes | needs station list; returned `{}` for my test | US-centric | not recommended |
| Reddit | **no** (OAuth required; 403 for me) [RAN] | — | — | — | needs key/owner |
| Google Trends | no official API; 429 for me [RAN] | yes (relative only) | — | — | not recommended (ToS) |
| YouTube Data API v3 | **no** (API key required) [RAN] | no per-person daily attention | — | — | needs key/owner |
| Mastodon | trends are keyless but only cover ~7 days; status search needs auth [RAN] | — | no history | — | not viable |

**Result: three independent keyless sources exist (Wikipedia, GDELT, Bluesky). No owner decision is needed for v1.** Hacker News is an optional fourth source.

---

## 1. Wikipedia pageviews (Wikimedia Analytics REST API)

- **Endpoint:** `https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{project}/{access}/{agent}/{article}/{granularity}/{start}/{end}`. Docs: https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html and https://wikimedia.org/api/rest_v1/
- **Example [RAN]:**
  ```
  curl -A 'popindex/0.1 (+https://github.com/<repo>)' \
    'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user/Taylor_Swift/daily/20250101/20250103'
  → HTTP 200 {"items":[{"project":"en.wikipedia","article":"Taylor_Swift","granularity":"daily","timestamp":"2025010100","access":"all-access","agent":"user","views":25517}, … 21438 …, … 22201 …]}
  ```
- **All language editions:** get the Wikidata QID's sitelinks, then call the endpoint once per sitelink:
  ```
  curl 'https://www.wikidata.org/w/api.php?action=wbgetentities&ids=Q26876&props=sitelinks&format=json'
  → [RAN] 179 sitelinks for Q26876 (Taylor Swift): afwiki, alswiki, angwiki, anwiki, arwiki, …
  ```
  Docs: https://www.wikidata.org/wiki/Special:ApiHelp/wbgetentities. Map `xxwiki` → `xx.wikipedia.org`, and skip non-Wikipedia sitelinks such as `commonswiki`, `*wikiquote` and `*wikisource`.
- **Auth:** none [RAN].
- **ToS:** Wikimedia Terms of Use https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use. The pageview data is published as open data under CC0: https://dumps.wikimedia.org/other/pageviews/readme.html [UNVERIFIED that the license text is still current].
- **User-Agent:** the Wikimedia User-Agent policy asks for a descriptive UA that includes a contact point: https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy. Generic UAs "may be subject to rate limits or blocked entirely": https://mediawiki.org/wiki/Wikimedia_APIs/Rate_limits/FAQ. Use `popindex/0.1 (+<project repo URL>)`, with a repo URL as the contact and no personal email.
- **Rate limits:** the rate-limit FAQ is at https://mediawiki.org/wiki/Wikimedia_APIs/Rate_limits/FAQ. A community guide suggests staying under about 2 req/s for batch jobs: https://github.com/fuzheado/Wikipedia-AI-Skills/blob/main/.claude/skills/wikimedia-api-access/SKILL.md [UNVERIFIED as official]. One request returns the whole 669-day window for one article, so 100 people × ~50 languages ≈ 5k requests, or about 45 minutes at 2 req/s.
- **History depth:** the per-article endpoint has daily data from 2015-07-01: https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html [UNVERIFIED exact date]. 2025-01-01 [RAN] is well inside that.
- **Granularity:** `daily` [RAN]. **Coverage:** global, every Wikipedia language edition.
- **Gotchas:** use `agent=user` to exclude self-identified spiders and the `automated` class (agent values are listed in the API docs above). Article titles need underscores and URL-encoding. Follow redirects or resolve titles via sitelinks so renames don't drop data. Days with zero views can be missing from the response, so fill them with 0.

## 2. GDELT DOC 2.0 API (global online news mention volume)

- **Endpoint:** `https://api.gdeltproject.org/api/v2/doc/doc`. Docs: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
- **Example [RAN] (10-month window, one request):**
  ```
  curl -A 'popindex/0.1' 'https://api.gdeltproject.org/api/v2/doc/doc?query=%22Taylor%20Swift%22&mode=timelinevolraw&format=json&startdatetime=20250101000000&enddatetime=20251031235959'
  → HTTP 200 {"query_details":{"title":"\"Taylor Swift\"","date_resolution":"day"},"timeline":[{"series":"Article Count","data":[{"date":"20250101T000000Z","value":282,"norm":110544},{"date":"20250102T000000Z","value":354,"norm":166479}, …
  ```
  `value` is the raw count of matching articles that day. `norm` is the total number of articles GDELT monitored that day, so `value/norm` is the same quantity that `mode=timelinevol` reports as a percentage.
- **Auth:** none [RAN].
- **ToS:** GDELT data is open and free to use with attribution: https://www.gdeltproject.org/about.html#termsofuse [UNVERIFIED wording].
- **Rate limit [RAN]:** "Please limit requests to one every 5 seconds" (HTTP 429 body). The limiter is **sticky**. After a few requests spaced about 6 s apart, every call returned 429 for several minutes, including calls made after a 75 s cooldown. A 22-month window request returned an empty body. The 429 message also points high-volume users to the web n-grams dataset: https://blog.gdeltproject.org/using-the-new-web-ngrams-dataset-to-find-relevant-coverage/
- **History depth:** the API originally covered a rolling 3 months (https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/). It was extended to cover "January 1, 2017 to present" (https://blog.gdeltproject.org/doc-2-0-updates-1-5-year-searching-and-updated-mobile-interface). A third-party client warns that only the last 3 months are "officially" supported and older data is not guaranteed: https://github.com/alex9smith/gdelt-doc-api. In my test, 2025-01 data came back fine.
- **Granularity:** daily (`date_resolution: day`) for multi-month windows [RAN]. Short windows may come back at 15-minute resolution, so sum those to days [UNVERIFIED].
- **Coverage:** worldwide news in 65 languages, machine-translated: https://blog.gdeltproject.org/gdelt-translingual-the-first-machine-translated-global-news-monitoring-platform/ [UNVERIFIED that the count is current]. Queries match the translated English text, so you can use the English name. Add `sourcelang:` only if you need to restrict languages.
- **Gotchas:** quote the full name, because unquoted multi-word queries are ANDed. Very short names such as "Drake" or "Rihanna" collide with other entities, so consider adding a disambiguating term or using the Wikidata label in a quoted phrase. Phrases of fewer than 3–4 characters are rejected [UNVERIFIED].

## 3. Bluesky public AppView — `app.bsky.feed.searchPosts`

- **Endpoint:** `https://api.bsky.app/xrpc/app.bsky.feed.searchPosts`. Lexicon/docs: https://docs.bsky.app/docs/api/app-bsky-feed-search-posts
- **Example [RAN]:**
  ```
  curl -A 'popindex/0.1' 'https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=%22Taylor%20Swift%22&since=2025-01-01T00:00:00Z&until=2025-01-02T00:00:00Z&limit=1'
  → HTTP 200 {"posts":[…],"cursor":"…","hitsTotal":947}
  ```
  Other days [RAN]: 2025-08-12 → `hitsTotal` 4633; 2025-08-13 → 2845. One request per person per day gives the count directly, with no need to page through posts.
- **Important [RAN]:** the host `public.api.bsky.app` returned **HTTP 403** (an HTML block page) for `searchPosts`, while `api.bsky.app` answered unauthenticated. The builder must use `api.bsky.app`. Third parties still describe `public.api.bsky.app` as the keyless host (https://github.com/zoharbabin/web-researcher-mcp/issues/279, https://raw.githubusercontent.com/api-evangelist/atproto/refs/heads/main/openapi/atproto-feed-api-openapi.yml), so this behaviour may change. Make the host a config value.
- **Auth:** none on `api.bsky.app` as of 2026-11-05 [RAN].
- **ToS:** Bluesky Terms of Service https://bsky.social/about/support/tos and developer guidelines https://docs.bsky.app/docs/support/developer-guidelines [UNVERIFIED that they explicitly allow aggregate counting. They are written for public-data use, and we store only counts, never post content].
- **Rate limits:** documented at https://docs.bsky.app/docs/advanced-guides/rate-limits. A third-party client cites "3,000 requests/5 min/IP": https://github.com/aaron-he-zhu/aaron-marketing-skills/blob/main/scripts/connectors/bluesky.py [UNVERIFIED]. 100 people × 669 days ≈ 67k requests. At a polite 3 req/s that takes about 6.2 hours, so cache aggressively and allow resume.
- **History depth:** posts from 2025-01-01 are searchable [RAN]. Bluesky opened to the public in Feb 2024 (https://bsky.social/about/blog/02-06-2024-join-bluesky), so the full window is available.
- **Granularity:** any range via `since`/`until` (ISO datetimes) [RAN]. **Coverage:** global network, skewed toward English, Japanese and Portuguese users [UNVERIFIED]. Results can be filtered with `lang=` (see the lexicon docs).
- **Gotchas:** `hitsTotal` may be an estimate from the search backend rather than an exact count [UNVERIFIED], but it is consistent and stable enough for log-scale scoring. Use the same quoted-name query as GDELT.

## 4. Hacker News via Algolia (optional 4th source)

- **Endpoint:** `https://hn.algolia.com/api/v1/search_by_date`. Docs: https://hn.algolia.com/api
- **Example [RAN]** (parentheses and comparison operators must be URL-encoded, or the server returns HTTP 400):
  ```
  curl 'https://hn.algolia.com/api/v1/search_by_date?query=%22Taylor%20Swift%22&tags=%28story,comment%29&numericFilters=created_at_i%3E%3D1735689600,created_at_i%3C1735776000&hitsPerPage=0'
  → HTTP 200 {"nbHits":1,"exhaustiveNbHits":true,…}
  ```
- **Auth:** none. **Rate limit:** 10,000 requests/hour per IP (https://hn.algolia.com/api) [UNVERIFIED that the figure is current]. **ToS:** HN data is provided by Y Combinator via Algolia (https://github.com/HackerNews/API) [UNVERIFIED terms].
- **Assessment:** independent of the other sources and has full history, but it is tech-only and very sparse (Taylor Swift: 1 hit on 2025-01-01). Most people would score zero on most days. It only adds value if the scoring handles sparse sources well. It does make a good red-team "small platform" fixture.

## 5. GDELT TV API 2.0 / Internet Archive TV News — not recommended

- **Endpoint:** `https://api.gdeltproject.org/api/v2/tv/tv`. Docs: https://blog.gdeltproject.org/gdelt-2-0-television-api-debuts/
- **[RAN]** `query="Taylor Swift" market:"National"&mode=timelinevol` → `{}` (empty). Without a station: "Your query must contain at least one station." With `station:CNN` the request hit GDELT's shared 429 limiter.
- Coverage is mostly US national cable and broadcast, based on closed captions from the Internet Archive TV News Archive (https://archive.org/details/tv). It is US-centric, and its signal largely duplicates GDELT DOC news volume, so it is **not independent enough** to justify the extra rate-limit budget. Internet Archive search answered HTTP 200 [RAN] (`https://archive.org/advancedsearch.php?q=…collection:TV-CNN…`), but it returns programmes, not daily mention counts.

## 6. Reddit — needs key (owner decision if wanted)

- **[RAN]** `https://www.reddit.com/search.json?q=%22Taylor%20Swift%22&limit=1` → **HTTP 403** without OAuth.
- Reddit requires OAuth and registration for Data API access, and its Data API Terms forbid unauthorised scraping: https://redditinc.com/policies/data-api-terms, https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki. Pushshift-style historical archives are no longer publicly available: https://www.reddit.com/r/modnews/comments/134tjpe/reddit_data_api_update_changes_to_pushshift_access/ [UNVERIFIED current status].
- Search also lacks a reliable per-day total count. Not viable keyless.

## 7. Google Trends — not recommended

- No official public API. The `trends.google.com/trends/api/explore` endpoint used by pytrends is undocumented and returned **HTTP 429** on my first request [RAN].
- Google's ToS disallow automated access that isn't through an offered interface: https://policies.google.com/terms. An official Trends API was announced in limited alpha in 2025 and requires an application: https://developers.google.com/search/blog/2025/07/trends-api [UNVERIFIED current availability].
- Values are relative (0–100 per query), not absolute counts, so they would need anchor-term chaining.
- If the owner wants Trends, the right route is applying for the official Trends API alpha.

## 8. YouTube — needs key

- **[RAN]** `https://www.googleapis.com/youtube/v3/search?part=snippet&q=Taylor%20Swift` → **HTTP 403** "Method doesn't allow unregistered callers … Please use API Key".
- An API key is required (https://developers.google.com/youtube/v3/getting-started). The default quota is 10,000 units/day and `search.list` costs 100 units (https://developers.google.com/youtube/v3/determine_quota_cost). The API returns no historical daily view counts per person, only current totals per video or channel. Not viable for back-filling daily history even with a key.

## 9. Mastodon — not viable

- **[RAN]** `https://mastodon.social/api/v1/trends/tags` is keyless and returns per-tag `history` of `uses`/`accounts` for about the last 7 days only (docs: https://docs.joinmastodon.org/methods/trends/).
- **[RAN]** `https://mastodon.social/api/v2/search?q=Taylor%20Swift&type=statuses` → empty `statuses` without auth. Full-text status search needs a token and is opt-in per post: https://docs.joinmastodon.org/methods/search/.
- It is federated (no global count) and has no history. Not viable.

## Independence

- Wikipedia pageviews measure **readers looking someone up**.
- GDELT measures **professional news coverage**.
- Bluesky measures **people posting about someone**.
- HN measures **tech-community discussion**.

The four are produced by different populations and different operators (Wikimedia Foundation, the GDELT Project, Bluesky PBC, Y Combinator/Algolia). They correlate because real-world events drive all of them, which is what we want. None is derived from another. GDELT TV is excluded partly because it overlaps with GDELT DOC (same operator, same news-media population).

---

## RECOMMENDATION

Build these **three keyless, independent sources** for v1, with HN as an optional fourth. **No third-source owner decision is needed.** (If the Bluesky host starts requiring auth, the fallback is HN, and the best keyed option would be the official Google Trends API alpha. Reddit and YouTube are not worth a key for this use.)

All sources should send **`User-Agent: popindex/0.1 (+<project repo URL>)`**: a generic client name plus the repo as the contact point, and **no personal email**. Cache every raw response under `data/raw/<source>/…` with the retrieval date and full request URL, as SPEC.md requires. Retry on 429/5xx with exponential backoff.

### Source `wikipedia`
1. Resolve the person's Wikidata QID → sitelinks:
   `GET https://www.wikidata.org/w/api.php?action=wbgetentities&ids={QID}&props=sitelinks&format=json`
   Keep keys matching `^[a-z_]+wiki$`, excluding `commonswiki`, `specieswiki`, `metawiki`, `wikidatawiki`, `mediawikiwiki`, `sourceswiki`. Map `zh_yuewiki` → `zh-yue.wikipedia.org` (replace `_` with `-`).
2. For each sitelink:
   `GET https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia.org/all-access/user/{urlencode(title with spaces→_)}/daily/20250101/20261031`
3. Daily value = **sum of `views` over all languages** (missing day = 0). One observation per person per day: `source="wikipedia"`.
4. Pace: ≤ 2 req/s. A 404 means the article has no data, so treat it as 0.

### Source `gdelt`
1. `GET https://api.gdeltproject.org/api/v2/doc/doc?query=%22{Full Name}%22&mode=timelinevolraw&format=json&startdatetime={YYYYMMDD}000000&enddatetime={YYYYMMDD}235959`
2. Request **≤ 6-month chunks** (a 10-month window worked; a 22-month window returned an empty body), for example 2025-01..06, 2025-07..12, 2026-01..06, 2026-07..10.
3. Daily value = `value` (raw article count). Keep `norm` in the snapshot. Normalising by `norm` is a scoring decision, but raw counts are the natural "attention count".
4. Pace: **≥ 6 s between requests, one at a time**. On a 429 (whose body is plain text, not JSON), back off for ≥ 5 minutes and treat an empty body as a retry. 100 people × 4 chunks ≈ 400 requests ≈ 40+ minutes, so run it as a resumable job.
5. Use the person's most common name in English as a quoted phrase. For ambiguous mononyms, store a per-person override query in the reference universe. GDELT supports `OR` inside parentheses, e.g. `("Aubrey Graham" OR "Drake rapper")` (https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/). [UNVERIFIED: not tested]

### Source `bluesky`
1. For each person and day d:
   `GET https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=%22{Full Name}%22&since={d}T00:00:00Z&until={d+1}T00:00:00Z&limit=1`
2. Daily value = `hitsTotal` (default 0 if absent).
3. Host must be **`api.bsky.app`**, because `public.api.bsky.app` returned 403. Keep the host configurable.
4. Pace: ~3 req/s. That is about 67k requests for 100 people × 669 days, so it must be resumable and cached per (person, day).

### Optional source `hackernews`
`GET https://hn.algolia.com/api/v1/search_by_date?query=%22{Full Name}%22&tags=%28story,comment%29&numericFilters=created_at_i%3E%3D{t0},created_at_i%3C{t1}&hitsPerPage=0` → daily value = `nbHits`. URL-encode `()<>=`.

---

## Prior art

- **MIT Pantheon**: a dataset of more than 85k biographies ranked by a "Historical Popularity Index" built from Wikipedia language editions and pageviews. https://pantheon.world/ ; method: https://pantheon.world/about/methods ; paper: Yu et al., *Scientific Data* 2016, https://www.nature.com/articles/sdata201575. It is static or annual, Wikipedia-only, and focused on historical figures.
- **Who's Bigger? (Skiena & Ward)**: ranks historical figures by combining Wikipedia PageRank, hits, edits and article length into "significance" and "gravitas". https://www.whoisbigger.com/ (book: https://www.cambridge.org/core/books/whos-bigger/1F1D3CF0F20E0A7D3D13D7A1C6E9A1D7 [UNVERIFIED exact URL]). It is static and Wikipedia-based.
- **YouGov Ratings**: survey-based "fame" (the share of people who have heard of someone) and "popularity", updated quarterly, mostly for the US and UK. https://today.yougov.com/ratings/entertainment/fame/people/all . This is our validation benchmark (SPEC.md).
- **Q Score (Marketing Evaluations Inc.)**: survey-based familiarity and appeal scores for US personalities, sold commercially. https://www.qscores.com/
- **IMDbPro STARmeter**: weekly rank driven by IMDb user page views, covering entertainment only and IMDb as a single platform. https://help.imdb.com/article/imdbpro/industry-research/starmeter-moviemeter-and-companymeter-faq/GSPB7HDNPKVT5VHC [UNVERIFIED exact URL path]

The gap this project fills is a daily, multi-platform, global ranking with a transparent method. Each of the above is either single-platform (Pantheon, Who's Bigger, STARmeter) or survey-based and slow (YouGov, Q Score), which matches the gap described in SPEC.md.
