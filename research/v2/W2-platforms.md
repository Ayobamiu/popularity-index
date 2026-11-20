Idea in one sentence: add the few platforms we can read for free, without a key and within their terms, now (Mastodon hashtag history and Common Crawl News first), and let the owner choose which keyed, paid or legally unclear platforms (search-trend panels in Korea and Russia, YouTube, Dailymotion, X, TikTok, Meta, the Chinese platforms) are worth a key, a contract or a permission request.

# W2 — More platforms: survey ranked by value vs cost

Status: research proposal for ROADMAP-v2.md W2. No code changed. Written 2026-11-07.
Every fact has an inline `[n]` reference listed under **Sources**. "Probe" means a live request
this researcher made on 2026-11-07. The request URL is the source. Anything not checked is marked
**unverified**.

## 1. What we already have (v1 baseline)

The plugin contract: every module in `popindex/sources/` exposes `SOURCE` with `.name` and
`.fetch(person_ids, start, end)`, and `registry()` finds plugins automatically. Adding a platform
therefore needs zero core changes (see `popindex/sources/__init__.py`, SPEC.md "Scalable").

| v1 source | What it measures | Access | Audience |
|---|---|---|---|
| Wikipedia pageviews | daily article views per language edition, from July 2015 [1] | keyless REST, Wikimedia ToU [2] | readers of every language edition |
| GDELT DOC 2.0 | daily count of matching online news articles, global and machine-translated [3] | keyless, open-use terms [4] | the news media |
| Hacker News (Algolia) | daily mentions in stories and comments [5] | keyless | English-speaking tech community |
| Bluesky | daily post count (`hitsTotal`) from the public AppView search [6] | keyless, Bluesky ToS [7] | Bluesky users |

So v1 covers **readers** (Wikipedia), **journalists** (GDELT) and **two English-heavy social
crowds** (HN, Bluesky). The gaps are video, search intent, music, and every non-Western platform.
A new source adds value when it (i) reaches new audiences or regions and (ii) moves independently
of these four. A second news crawl, for example, is partly redundant with GDELT.

## 2. Comparison table

Key: **Key?** = API key, OAuth app or account required. **Per-person?** = can we count attention
for one named person per day? **Indep.** = independence from our current four sources
(H high / M medium / L low). Indep. is this researcher's judgement from audience overlap, not a
measured correlation. W8 should measure it.

| Platform | Access route | Cost | Key? | ToS / API terms | History | Daily? | Countries / audience | Per-person? | Indep. |
|---|---|---|---|---|---|---|---|---|---|
| **YouTube** | Data API v3 `search.list` [8] | free quota. Search is limited to about 100 calls/day by default [9][10] | yes, Google API key [8] | YouTube API Services ToS [11] | `publishedAfter/Before` filter on search. Count accuracy is **unverified** | yes, via date filter | global video viewers | partly: search returns result estimates. Quota is too small for 210+ people daily [10] | H |
| **Reddit** | Data API (OAuth) [13] | free for approved non-commercial apps at 100 req/min. Commercial use needs a contract [13][14] (**unverified** by review: [13] returned HTTP 403) | yes, OAuth app [13] | Data API Terms [12] | search has no exact daily-count endpoint (**unverified**) | **unverified** | English-speaking, US-heavy (**unverified**) | weak | M |
| **X (Twitter)** | X API v2 counts/search | pay-per-use credits, no free tier. Legacy Basic plans move to PPU [15][16] | yes, paid developer account [15] | Developer Agreement [17] | **unverified** for the PPU tier | **unverified** | global, politics/media-heavy (**unverified**) | yes if paid (count endpoints, **unverified** on PPU) | M |
| **TikTok** | Research API `query videos` [20] | free, but only qualified academic or not-for-profit researchers in the US, Europe, Canada and Brazil [18][19] | yes, approved research account [18] | Research API Terms [22] | query windows of 30 days or less per call [20]. About 1,000 req/day [21] | yes (create-date filter) [20] | global short-video audience, young | yes, if eligible | H |
| **Instagram** | Graph API hashtag search [23]. Meta Content Library for researchers [24][25] | Graph API free, but only 30 unique hashtags per 7 days per Business account [23]. Content Library by application [25] | yes: Business/Creator account [23] or researcher approval [25] | Meta Platform Terms [27]. Instagram ToU [83] | **unverified** | **unverified** | global | no (30-hashtag cap) [23] | H |
| **Facebook** | Meta Content Library / API (public Pages, groups, posts) [24] | application, reviewed by CASD [25] | yes [25] | Meta Platform Terms [27] | **unverified** | **unverified** | global, older audience (**unverified**) | only in the research setting [24] | H |
| **Threads** | Threads API `/keyword_search` [28]. Content Library dataset "in development" [26] | free, but needs app permission and rate limits. At most 100 results per page and no cursor [29] | yes, Meta app and user token [28][29] | Meta Platform Terms [27] | **unverified** | no count endpoint (**unverified**) | Instagram-linked audience | weak (no counts) [29] | M |
| **Google Trends** | official Trends API in **alpha**, by application only [30][31]. The website is not an API | free alpha. Access is not guaranteed [30] | yes (alpha approval) [30] | Google ToS [34] | website: from 2004, daily resolution only for windows of 3 months or less [32][33]. The alpha **API** offers a rolling window of the last 5 years, aggregable daily/weekly/monthly/yearly [30] | yes, in short windows [33] | global search intent, 0–100 normalised [32] | yes, but values are relative per request [32] | H |
| **Spotify** | Web API `popularity` (0–100) [35] | free, but since Feb 2026 Dev Mode apps need the owner to have Premium [36] | yes [36] | Spotify Developer Terms [37] | none (current value only). `popularity` is **deprecated** [35] | snapshot only | global music listeners, artists only | artists only | H |
| **Twitch** | Helix API (`/helix/streams`) [38] | free | yes: Client ID and app token [38][39] | Developer Services Agreement [40] | none: live viewer counts at request time only (**unverified** beyond [39]) | only by polling | gamers/streamers | only for people who stream | H |
| **Mastodon** | `GET /api/v1/tags/:name` returns daily `uses`/`accounts` [41][84]. Full-text status search needs auth [42]. Hashtag timeline is public where the admin allows it [43] | free | **no** for tags. Probe: `https://mastodon.social/api/v1/tags/taylorswift` returned 7 days of history without a key | mastodon.social terms describe content being accessed "via one or more APIs" and indexed "in search engines and databases" [44] | about 7 days per call [84] (probe), so we must collect daily from now on | **yes** | fediverse users. mastodon.social reports about 272k monthly active users (probe of `/api/v2/instance`) | partly: needs a hashtag form of the name (e.g. `#TaylorSwift`) | H |
| **Bluesky** | already in v1 [6] | free | no | [7] | — | yes | — | yes | — |
| **News beyond GDELT: Common Crawl News (CC-NEWS)** | WARC files on S3/HTTPS, released daily [45]. Probe: `https://data.commoncrawl.org/crawl-data/CC-NEWS/2025/01/warc.paths.gz` lists 403 files for Jan 2025, each about 1.07 GB | free (bandwidth and compute only) | **no** | Common Crawl Terms of Use [46] | since 2016 [45] | yes [45] | news sites worldwide, multilingual [45][48] | yes, by counting name matches in article text (we must do the text processing ourselves [48]) | M (news, like GDELT. Coverage differs [47]) |
| **News beyond GDELT: Media Cloud** | Search API v4 via `mediacloud` client [49] | free account [49] | yes, API key [49] | Media Cloud site/terms [50] (exact ToS URL **unverified**) | **unverified** | yes (**unverified**) | news, with a source directory by country [49] | yes | M |
| **Weibo** | Open Weibo API with app ID, secret and OAuth [51][52] | free with limits (**unverified**) | yes. Reportedly needs a Chinese business licence [53] | Open Weibo platform terms [51] | **unverified** | **unverified** | China, about 578M MAU (Sept 2025) [54] | **unverified** | H |
| **Baidu Index** | `index.baidu.com` web UI only [55]. Community SDKs reuse a logged-in cookie (BDUSS) [57] | free account | yes, Baidu login. The index access token is valid for 24h; authorised Baidu Index users can refresh it through an interface before expiry, otherwise a manual login is needed [85]. Who counts as authorised is **unverified** [57][85] | Baidu terms [58]. No public API terms found (**unverified**) | PC from June 2006, mobile from 2011 [56] | yes [56] | China search intent | yes (keyword), but normalised [56] | H |
| **Douyin** | Douyin Open Platform. Most capabilities need developer or role permissions [59] | **unverified** | yes [59] | Douyin agreements [60] | **unverified** | **unverified** | China (domestic counterpart of TikTok, **unverified**) | no public search/count API found (**unverified**) | H |
| **Bilibili** | Official open platform needs authorisation from the video owner for video detail [62] | — | yes [62] | ToS bans automated programs, bots, spiders and crawlers without prior written permission [61] (**unverified** by review: [61] renders only with JavaScript; [62] independently says written consent is needed) | — | — | China, young / ACG audience (**unverified**) | no lawful route for arbitrary lookup [62] | H |
| **VK** | `newsfeed.search` method, user or service token [63] | free (**unverified**) | yes, registered VK app [63] | VK API rules [64] | `start_time`/`end_time` params [63]. Depth **unverified** | yes, via time params [63] | Russia and CIS [65] | yes (post search) | H |
| **Yandex Wordstat** | Wordstat API with OAuth token and registered ClientId [66] | free (**unverified**). Global and per-token quotas [66] | yes [66] | Wordstat terms (URL `yandex.ru/legal/wordstat_termsofuse/` returned HTTP 429 to our probe, **unverified**) | **unverified** | yes: `daily`/`weekly`/`monthly` [67] | Russia search intent [65] | yes (keyword query counts) [67] | H |
| **Naver DataLab** | `POST https://openapi.naver.com/v1/datalab/search` [68] | free, 1,000 calls/day per the official docs [68] (each call takes up to 5 keyword groups [68]). *Review fix: an earlier draft said 25,000/day, which comes only from a third-party CLI [71]; the official figure governs* | yes: Client ID and secret [68] | Naver Developers API terms [70] | from 2016-01-01 [69] | yes, `timeUnit=date` [69] | South Korea search intent | yes (keyword), relative ratio per request [68][69] | H |
| **LINE** | Messaging API is for bots on your own Official Account [72]. No public content search/count API found (**unverified**) | — | yes [72] | LINE Terms [73] | — | — | Japan, Taiwan, Thailand (**unverified**) | no | — |
| **Dailymotion** (extra) | Data API `GET /videos?search=…&created_after=…` [74]. Public data "is available without authentication" [74] | free | **no** (probe returned `total` without a key) | ToS: "Access by means of automated processes is expressly prohibited without a prior written approval" [75] | probe: results back to at least 2025. A 2005 window returned 0 | yes (created_after/before) | France-centred, global video (**unverified**) | yes, but probe shows `total` caps at 1000 | H |
| **Deezer** (extra) | public API, e.g. `https://api.deezer.com/artist/12246` (probe, keyless, `nb_fan`) | free | keyless in practice. ToU refers to creating a Developer account [76] | ToU: "strictly limited for a non-commercial purpose" [76] | none (current fan count only) | snapshot only | music listeners, France/Brazil (**unverified**) | artists only | H |
| **Stack Exchange** (extra) | `api.stackexchange.com` search | free. 300 req/day without a key, 10,000 with a free key [77][78] | no for 300/day [78] | API Terms of Use. Attribution required [79] | full site history (**unverified**) | via date params (**unverified**) | developers (overlaps HN) | weak (tech people only) | L |
| **Lemmy** (extra) | `GET /api/v3/search?q=…&type_=Posts` on an open instance, no auth [80] (probe on lemmy.world returned posts) | free | no [80] | lemmy.world has "Bot Usage and Guidelines" [81]. Content not read (**unverified**) | no date filter, so we must page through results (**unverified**) | by paging | small fediverse forum. lemmy.world has about 13k monthly active users (probe of `/api/v3/site`). Lemmy is shrinking [82] | weak | M |

Sources considered and folded in elsewhere: GDELT TV API needs a station list (probe: "Your query
must contain at least one station"). It is part of GDELT, so it adds little independence [3][4].

## 3. Ranking: value against cost

Value = new audience/region (0–3) + independence (0–2). Cost = money + key/account + legal risk +
engineering (0–3 each, summed, lower is better). These are judgements built from the table above.
The scores are not measurements.

| Rank | Platform | Value (0–5) | Cost (0–12) | Group |
|---|---|---|---|---|
| 1 | Mastodon tag history | 3 (fediverse, partly non-US) | 2 (keyless, clear terms [44]. Daily collection only, no backfill [84]) | **a** |
| 2 | Common Crawl News | 3 (multilingual news, crawled separately from GDELT [47]) | 4 (keyless. About 430 GB/month of WARC files per probe) | **a** |
| 3 | Naver DataLab | 5 (Korea, search intent, daily since 2016 [69]) | 3 (free key [68]. Relative ratios [69]) | b |
| 4 | Yandex Wordstat | 5 (Russia, search intent, daily [67]) | 4 (free OAuth [66]. Terms unverified) | b |
| 5 | Google Trends API | 5 (global search intent [32]) | 4 (alpha application [30]. Relative values [32]) | b |
| 6 | YouTube Data API | 5 (global video) | 5 (free key, but quota too small for a daily sweep [10]) | b |
| 7 | Dailymotion | 4 (video, France-centred, unverified) | 4 (keyless, but ToS needs written approval [75]) | b |
| 8 | VK | 5 (Russia/CIS [65]) | 5 (registered app [63]) | b |
| 9 | Media Cloud | 2 (news again) | 3 (free key [49]) | b |
| 10 | TikTok Research API | 5 | 8 (eligibility: not-for-profit researchers in listed regions [18]) | b |
| 11 | Meta Content Library (FB/IG/Threads) | 5 | 8 (research application via CASD [25]) | b |
| 12 | X API | 3 | 8 (paid PPU [15]) | b |
| 13 | Reddit | 2 | 6 (OAuth, non-commercial only [13]) | b |
| 14 | Twitch | 2 (streamers only) | 5 (no history [39]) | b |
| 15 | Spotify / Deezer | 2 (artists only, snapshots) | 6 (Premium needed [36]. `popularity` deprecated [35]. Deezer non-commercial [76]) | b |
| 16 | Stack Exchange | 1 (overlaps HN) | 1 [78] | a (low priority) |
| 17 | Lemmy | 1 | 3 (bot rules unread [81]) | b (until bot rules are read) |
| — | Weibo | 5 (China [54]) | 11 (business licence reported [53]) | c |
| — | Baidu Index | 5 (China [56]) | 11 (no public API. 24h token, auto-refresh only for authorised Baidu Index users [85]) | c |
| — | Douyin | 5 | 11 (no public count API found, unverified [59]) | c |
| — | Bilibili | 4 | 12 (crawling banned [61]. No lawful lookup [62]) | c |
| — | LINE | 3 | — (no public content API [72], unverified) | c |
| — | Instagram Graph hashtags | 4 | — (30 hashtags per 7 days [23]) | c (for per-person use) |

## Options and trade-offs

**Group (a): FREE + KEYLESS + clearly ToS-compliant (build now as plugins, no decision needed):**
1. **Mastodon tag history.** Pros: keyless [41]. Terms allow API access and indexing [44]. Its
   audience is new to us. Daily `uses` and `accounts` counts [84]. Cons: the history window is
   only about 7 days [84], so it cannot be backfilled and must run in the daily update (W5).
   It uses hashtags, not names, so recall depends on the hashtag form. Each instance sees only the
   part of the fediverse it federates with (**unverified** size). The `accounts` field also gives a
   unique-user count, which resists single-account spam better than `uses`. This matters for W9.
2. **Common Crawl News.** Pros: keyless [45]. Open terms [46]. Daily since 2016 [45]. Multilingual
   [48]. A crawl separate from GDELT [47]. Cons: heavy, at about 430 GB/month of WARCs (probe), so
   name matching must be streamed and only counts kept. It is the same "journalists" audience as
   GDELT, so independence is medium.
3. **Stack Exchange** (keyless at 300 req/day [78]). Cheap but low value, because the audience
   overlaps HN. Optional.

**Group (b): needs the owner (key, account, money, or unclear terms):**
- *B1. Stay keyless.* Build only group (a). Zero cost and zero legal risk. Non-Western coverage
  stays thin, so W8's shared-bias fix stalls.
- *B2. Free keys for search-intent panels:* **Naver DataLab** (Korea, free key, 1,000 calls/day
  [68]), **Yandex Wordstat** (Russia, free OAuth [66][67]), and apply for the **Google Trends
  API alpha** [30]. This adds search intent, which v1 lacks entirely, and covers two large
  non-Western regions. Trade-offs: keys must be stored as secrets in the daily job. Naver and
  Google return *relative* values per request [32][69], so every request needs a fixed anchor term
  so that units stay consistent (SPEC "no inconsistent routes"). That is a method question for W4.
  Wordstat's terms page could not be read (**unverified**).
- *B3. Free keys for video/social:* **YouTube** key (quota too small for a full daily sweep without
  a quota increase [10]). **VK** service token (Russia/CIS [63][65]). **Reddit** OAuth,
  non-commercial only [13]. **Media Cloud** account [49].
- *B4. Ask for written permission:* **Dailymotion** works keyless, but its ToS forbids automated
  access without written approval [75]. That is a one-email ask. **Bilibili** would need the same
  [61], with less chance of success (**unverified**).
- *B5. Research programmes:* **TikTok Research API** [18] and the **Meta Content Library** [25].
  Both are high value, but eligibility is limited to not-for-profit or academic researchers
  [19][25]. Whether this project qualifies is **unverified** and is the owner's call.
- *B6. Paid:* **X API** pay-per-use [15].

**Group (c): infeasible now:** Weibo (business licence reported [53]). Baidu Index (no public API; the access
token lasts 24h and only authorised Baidu Index users can refresh it automatically [85]; without that status a
manual login is needed, which breaks "no human input"). Douyin (no public count API
found [59]). Bilibili (crawling banned [61]). LINE (no public content API [72]). Instagram Graph
hashtags for per-person use (30 per week [23]). Spotify `popularity` (deprecated [35]).

## Recommendation

1. **Builders: build the two group-(a) plugins now**: Mastodon tag history first (cheapest, new
   audience), then Common Crawl News. Each is one module in `popindex/sources/` with zero core
   changes, plus a refresh script that stores counts only.
2. **Owner: approve B2** (Naver DataLab + Yandex Wordstat keys, and an application to the Google
   Trends alpha). It is the cheapest way to add Korea, Russia and search intent, which W8 needs.
   Pair it with a W4 decision on how to anchor relative values.
3. **Owner: approve B4 for Dailymotion** (one permission email), then B3 for VK and YouTube if the
   budget allows.
4. **Decline for now:** X (paid), Weibo, Baidu, Douyin, Bilibili, LINE. Revisit TikTok and Meta
   only if the owner believes the project qualifies as not-for-profit research.

## Build now (free, keyless)

### Candidate 1: Mastodon hashtag history (`popindex/sources/mastodon.py`)
- Endpoint: `GET https://mastodon.social/api/v1/tags/{hashtag}` [41]. The response carries
  `history[]` with `day` (unix seconds, UTC midnight), `uses` and `accounts` for about the last
  7 days [84].
- Example request (probe, keyless, HTTP 200):
  `curl -s -A 'popindex/0.2' https://mastodon.social/api/v1/tags/taylorswift`
  → `{"name":"taylorswift","history":[{"day":"1794009600","accounts":"9","uses":"12"},…]}`.
- Uniform rule: hashtag = the person's full name with spaces and punctuation removed, lowercased
  (`Taylor Swift` → `taylorswift`). The same rule applies to everyone, with no per-person tuning,
  as v1 did for the other sources. Store `accounts` (unique users). This blunts single-account
  spam (W9).
- Must run every day (W5 update), because past days drop out after about 7 days [84]. On the
  first run, record the start date in `data/snapshots/mastodon.meta.json`. Values before it are
  missing, not zero.

### Candidate 2: Common Crawl News (`popindex/sources/ccnews.py`)
- Index: `https://data.commoncrawl.org/crawl-data/CC-NEWS/{YYYY}/{MM}/warc.paths.gz` (probe:
  403 paths for 2025-01). Files: `https://data.commoncrawl.org/{path}`, one WARC of about 1.07 GB
  each (probe `Content-Length: 1072697515`). Released daily [45]. Terms: [46].
- Example request:
  `curl -s https://data.commoncrawl.org/crawl-data/CC-NEWS/2025/01/warc.paths.gz | gunzip | head -1`
  → `crawl-data/CC-NEWS/2025/01/CC-NEWS-20250101020153-00156.warc.gz`.
- Count per person per UTC day: the number of distinct article URLs whose text contains the quoted
  full name. Use the same uniform rule as GDELT. Stream each WARC, keep only counts, never article
  text. Assign each article to a day by its WARC-Date. That avoids late-data rewrites (W5).
- Cost: bandwidth of about 430 GB/month (probe). Backfill can be one-off. The daily update
  processes only that day's new files.

## Owner decision needed

Idea in one plain sentence: *should we get free keys for the Korean and Russian search panels
(Naver, Yandex) and apply for Google Trends, so the index covers search intent and non-Western
regions, and should we ask Dailymotion for written permission?*

| Option | What we get | Cost / risk | Recommendation |
|---|---|---|---|
| B1 keyless only | Mastodon + CC-News | none | baseline, already proceeding |
| **B2 search-panel keys** (Naver [68], Yandex [66], Google Trends alpha [30]) | Korea, Russia, global search intent, daily | secrets in the daily job. Relative values need anchoring (W4) [32][69]. Wordstat terms unverified | **yes** |
| B3 video/social keys (YouTube [8], VK [63], Reddit [13], Media Cloud [49]) | video, Russia/CIS social, news | quota limits [10]. Reddit non-commercial only [13] | yes for VK and YouTube if budget allows |
| **B4 permission email** (Dailymotion [75]) | keyless video counts | one email. May be refused | **yes** |
| B5 research programmes (TikTok [18], Meta [25]) | young short-video audience, FB/IG/Threads | eligibility doubtful [19][25] | only if the project qualifies |
| B6 paid X [15] | X counts | ongoing money | no, for now |

## Sources

[1] https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html and https://stackoverflow.com/questions/40445113/getting-wikipedia-page-view-statistics (API data from July 2015)
[2] https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use
[3] https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
[4] https://www.gdeltproject.org/about.html#termsofuse
[5] https://hn.algolia.com/api
[6] https://docs.bsky.app/docs/api/app-bsky-feed-search-posts
[7] https://bsky.social/about/support/tos
[8] https://developers.google.com/youtube/v3/getting-started
[9] https://developers.google.com/youtube/data/determine_quota_cost
[10] https://sitepoint.com/how-to-get-a-youtube-api-key-and-use-the-data-api-2026
[11] https://developers.google.com/youtube/terms/api-services-terms-of-service
[12] https://redditinc.com/policies/data-api-terms
[13] https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki
[14] https://rumoro.dev/blog/reddit-api
[15] https://docs.x.com/x-api/getting-started/pricing
[16] https://devcommunity.x.com/t/important-update-legacy-x-api-basic-plans-are-moving-to-pay-per-use-ppu/266305
[17] https://developer.x.com/en/developer-terms/agreement-and-policy
[18] https://developers.tiktok.com/products/research-api
[19] https://developers.tiktok.com/doc/about-research-api
[20] https://developers.tiktok.com/doc/research-api-specs-query-videos
[21] https://github.com/JBGruber/traktok/blob/main/vignettes/research-api.Rmd
[22] https://www.tiktok.com/legal/page/global/terms-of-service-research-api/en
[23] https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/hashtag-search
[24] https://developers.facebook.com/docs/content-library-and-api/content-library-api/overview
[25] https://transparency.meta.com/researchtools/meta-content-library
[26] https://developers.facebook.com/docs/content-library-and-api/content-library
[27] https://developers.facebook.com/terms/
[28] https://developers.facebook.com/documentation/threads/keyword-search.md
[29] https://quarralabs.com/guides/threads-api-keyword-search
[30] https://developers.google.com/search/apis/trends
[31] https://developers.google.com/search/blog/2025/07/trends-api
[32] https://newsinitiative.withgoogle.com/resources/trainings/google-trends-understanding-the-data
[33] https://gesis.org/fileadmin/admin/Dateikatalog/pdf/guides/15_Ahnert_Wagner_How_To_Collect_Search_Trend_Data.pdf
[34] https://policies.google.com/terms
[35] https://developer.spotify.com/documentation/web-api/reference/get-an-artist
[36] https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide
[37] https://developer.spotify.com/terms
[38] https://sparkproxy.io/blog/how-to-scrape-twitch-data
[39] https://discuss.dev.twitch.com/t/get-viewer-count-without-oauth/38965
[40] https://legal.twitch.com/legal/developer-agreement/
[41] https://docs.joinmastodon.org/methods/tags
[42] https://docs.joinmastodon.org/methods/search
[43] https://docs.joinmastodon.org/methods/timelines
[44] https://mastodon.social/terms (JavaScript page; the same text is served at https://mastodon.social/api/v1/instance/terms_of_service, effective 2026-08-31)
[45] https://commoncrawl.org/blog/news-dataset-available
[46] https://commoncrawl.org/terms-of-use
[47] https://arxiv.org/html/2610.00587v1
[48] https://arxiv.org/html/2605.18337v1
[49] https://github.com/mediacloud/api-client
[50] https://mediacloud.org/
[51] https://open.weibo.com/wiki/API
[52] https://cs.cmu.edu/~lingwang/weiboguide
[53] https://dev.to/sami_8858131362756585e4f4/how-to-scrape-weibo-wei-bo-data-with-python-in-2026-the-sina-visitor-system-and-how-to-handle-it-1j6g
[54] https://electroiq.com/stats/weibo-statistics
[55] https://index.baidu.com/
[56] https://ncbi.nlm.nih.gov/pmc/articles/PMC7340362
[57] https://deepwiki.com/qingqingdilai/gopup/4.1.1-baidu-index
[58] https://www.baidu.com/duty/
[59] https://developer.open-douyin.com/docs/resource/zh-CN/developer/introduction/type-and-permission
[60] https://www.douyin.com/agreements/
[61] https://bilibili.com/blackboard/era/mF8ZYQRgNDBGWD3j.html
[62] https://mefmobile.org/how-to-scrape-bilibili-video-pages-the-authorized-api-route-and-its-limits
[63] https://github.com/VKCOM/vk-api-schema/blob/master/newsfeed/methods.json
[64] https://dev.vk.com/ru/rules
[65] https://datareportal.com/reports/digital-2025-russian-federation
[66] https://yandex.ru/support2/wordstat/en/content/api-wordstat
[67] https://yandex.com/support2/wordstat/en/content/api-structure
[68] https://developers.naver.com/docs/serviceapi/datalab/search/search.md
[69] https://api.ncloud-docs.com/docs/en/naver-api-hub-search-trend
[70] https://developers.naver.com/products/terms/
[71] https://clawhub.ai/chloepark85/naver-datalab-cli
[72] https://developers.line.biz/en/docs/messaging-api/overview
[73] https://terms.line.me/line_terms
[74] https://developers.dailymotion.com/docs/browse-large-video-catalog
[75] https://legal.dailymotion.com/en/terms-of-use/
[76] https://developers.deezer.com/termsofuse
[77] https://api.stackexchange.com/docs/throttle
[78] https://meta.stackexchange.com/questions/318068/too-many-requests-made-by-this-ip-key-reason
[79] https://stackoverflow.com/legal/api-terms-of-use
[80] https://github.com/aaron-he-zhu/aaron-marketing-skills/blob/main/scripts/connectors/fediverse.py
[81] https://legal.lemmy.world
[82] https://pyfed.mitchelltribe.social/c/fedilytics@piefed.zip/p/4643/growth-of-the-fediverse-20261004
[83] https://help.instagram.com/581066165581870
[84] https://docs.joinmastodon.org/entities/Tag
[85] https://npmjs.com/package/@wddv/baidu-index

Probes (2026-11-07, keyless): https://mastodon.social/api/v1/tags/taylorswift ·
https://mastodon.social/api/v2/instance · https://data.commoncrawl.org/crawl-data/CC-NEWS/2025/01/warc.paths.gz ·
https://api.dailymotion.com/videos?search=%22Taylor%20Swift%22&created_after=1735689600&created_before=1735776000&limit=1&fields=id,created_time ·
https://api.deezer.com/search/artist?q=Taylor%20Swift&limit=1 · https://lemmy.world/api/v3/search?q=Taylor%20Swift&type_=Posts&limit=1&sort=New ·
https://lemmy.world/api/v3/site · https://api.gdeltproject.org/api/v2/tv/tv?query=%22Taylor%20Swift%22&mode=timelinevol&format=json
