# Review: research/v2/W2-platforms.md (citation accuracy)

Reviewer task: rv-w2-platforms. Date: 2026-11-07. Method: every URL below was fetched live with `curl`
on 2026-11-07 and searched for the claimed text. Each excerpt quoted here comes from the fetched page.
Live probes from the original survey were re-run. Cost, key and ToS claims were checked first.

## Claims checked

| # | Claim in W2-platforms.md | Source URL | Result |
|---|---|---|---|
| 1 | Mastodon `GET /api/v1/tags/:name` works without a key | https://docs.joinmastodon.org/methods/tags | **Supported**: "OAuth: Public, or User token" |
| 2 | Tag `history` carries daily `day`, `uses`, `accounts` | https://docs.joinmastodon.org/entities/Tag | **Supported**: example shows `history` with `day`/`uses`/`accounts` |
| 3 | Probe: mastodon.social returns about 7 days of tag history keyless | https://mastodon.social/api/v1/tags/taylorswift | **Supported**: re-probe returned HTTP 200 with daily `history` (first entry `day 1794009600, accounts 9, uses 12`, the same as the survey) |
| 4 | Full-text status search needs authentication | https://docs.joinmastodon.org/methods/search | **Supported**: "full text search is not available to unauthenticated users" |
| 5 | mastodon.social terms say content is accessed "via one or more APIs" and indexed "in search engines and databases"; no scraping ban | https://mastodon.social/terms (needs JavaScript) checked through https://mastodon.social/api/v1/instance/terms_of_service | **Supported**: both phrases are present (effective 2026-08-31). No clause mentions scrapers, bots or crawlers. Fix: added the API URL to [44] |
| 6 | CC-NEWS WARC files are released daily, with lists from 2016 | https://commoncrawl.org/blog/news-dataset-available | **Supported**: "WARC files are released on a daily basis … from 2016 to-date" |
| 7 | Probe: 403 WARC paths for 2025-01, each about 1.07 GB (about 430 GB a month) | https://data.commoncrawl.org/crawl-data/CC-NEWS/2025/01/warc.paths.gz | **Supported**: re-probe gave 403 lines and `content-length: 1072697515`. 403 × 1.07 GB ≈ 431 GB |
| 8 | Common Crawl terms allow this use (keyless, open) | https://commoncrawl.org/terms-of-use | **Supported**: the prohibited uses (a)–(m) cover harm, privacy, PII harvesting, spam and similar. None bans counting name matches and keeping only counts. Caveat: crawled content "may be subject to separate terms" of its owners, so the plan to keep counts only and never text is the right one |
| 9 | Dailymotion public data needs no authentication | https://developers.dailymotion.com/docs/browse-large-video-catalog | **Supported**: "Public data … is available without authentication" |
| 10 | Dailymotion ToS bans automated access without written approval | https://legal.dailymotion.com/en/terms-of-use/ | **Supported** verbatim (s.2.6): "Access by means of automated processes is expressly prohibited without a prior written approval of Dailymotion". It is correctly kept out of "Build now" |
| 11 | Dailymotion `total` caps at 1000 | https://api.dailymotion.com/videos?search=%22Taylor%20Swift%22&limit=1&fields=id | **Supported** (re-probe): `"total":1000,"has_more":true` |
| 12 | Deezer use is "strictly limited for a non-commercial purpose"; ToU mentions a Developer account | https://developers.deezer.com/termsofuse | **Supported**: s.IV wording matches, and s.III says "when creating a Developer account" |
| 13 | Stack Exchange is 300 requests/day without a key and 10,000 with one | https://api.stackexchange.com/docs/throttle and https://api.stackexchange.com/2.3/info?site=stackoverflow | **Supported**: the throttle page gives a default of 10,000 per key. A keyless probe returned `quota_max: 300`. [78] (meta.stackexchange.com) returned HTTP 403 to the reviewer, so the 300 figure rests on the probe |
| 14 | Stack Exchange API terms require attribution | https://stackoverflow.com/legal/api-terms-of-use | **Supported**: "API Attribution: All Applications must ensure they visually indicate that the Stack Exchange Network is the source" |
| 15 | X API is pay-per-use with no free tier or subscriptions | https://docs.x.com/x-api/getting-started/pricing | **Supported**: "The X API uses pay-per-usage pricing with no subscriptions. Buy credits…" |
| 16 | YouTube default quota is about 100 search calls/day | https://developers.google.com/youtube/data/determine_quota_cost | **Supported**: "default quota allocation of 100 search.list calls … and 10,000 units per day" |
| 17 | TikTok Research API is limited to qualified researchers in the US, Europe, Canada, Brazil, on a not-for-profit basis | https://developers.tiktok.com/products/research-api and https://developers.tiktok.com/doc/about-research-api | **Supported, wording tightened**: "Qualified researchers in the U.S., Europe, Canada, and Brazil", "independent and academic researchers who conduct research on a non-for-profit basis". Fix: "academic or not-for-profit" |
| 18 | Instagram hashtag search is capped at 30 unique hashtags per rolling 7 days | https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/hashtag-search | **Supported** verbatim |
| 19 | Spotify Dev Mode apps need the owner to have Premium (Feb 2026) | https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide | **Supported**: "All Development Mode apps require the app owner to have an active Spotify Premium subscription" |
| 20 | Spotify artist `popularity` is deprecated | https://developer.spotify.com/documentation/web-api/reference/get-an-artist | **Supported**: "popularity integer Deprecated" |
| 21 | Google Trends API is alpha, by application only | https://developers.google.com/search/apis/trends | **Supported**: "We're now accepting applications for alpha testers" |
| 22 | Google Trends history is from 2004 (stated for the API row) | https://developers.google.com/search/apis/trends | **Partly wrong, fixed**: the alpha API gives "a rolling window of the last 5 years of data", with daily/weekly/monthly/yearly aggregation. The 2004 start applies to the website. The row now says both |
| 23 | Naver DataLab quota is about 25,000 requests/day | https://developers.naver.com/docs/serviceapi/datalab/search/search.md (official) vs https://clawhub.ai/chloepark85/naver-datalab-cli (third party) | **Wrong, fixed**: the official doc says "통합 검색어 트렌드 API의 하루 호출 한도는 1,000회입니다" (1,000 calls/day). The 25,000 figure appears only in the third-party CLI. The table and B2 now say 1,000/day |
| 24 | Naver data starts 2016-01-01, daily `timeUnit=date`, ratio relative to the period maximum = 100 | https://developers.naver.com/docs/serviceapi/datalab/search/search.md | **Supported**: "2016년 1월 1일부터", "date : 일간", "가장 큰 값을 100으로 설정한 상댓값" |
| 25 | Yandex Wordstat API has daily granularity and quotas | https://yandex.com/support2/wordstat/en/content/api-structure | **Supported**: `/v1/dynamics` takes a period, and methods consume "the daily quota" |
| 26 | Baidu Index tokens "must be refreshed by hand after 24h" | https://registry.npmjs.org/@wddv/baidu-index (README of [85]; npmjs.com returned 403) | **Inaccurate, fixed**: "The access token … is valid for 24 hours. Before it expires, you can request this interface to obtain a new access token", but only for authorised Baidu Index users. A manual login is needed only if 24h pass without a refresh. Group (c) is kept, because authorised-user status is unverified |
| 27 | Weibo API reportedly needs a Chinese business licence | https://dev.to/sami_8858131362756585e4f4/how-to-scrape-weibo-wei-bo-data-with-python-in-2026-the-sina-visitor-system-and-how-to-handle-it-1j6g | **Supported** as "reportedly": "Weibo's developer API requires a Chinese business license". This is a secondary source, and the survey already hedges it |
| 28 | Bilibili open platform needs authorisation from the video owner | https://mefmobile.org/how-to-scrape-bilibili-video-pages-the-authorized-api-route-and-its-limits | **Supported**: "requires the ARC_BASE permission … and authorization from the video's owner or co-author" (secondary source) |
| 29 | Bilibili ToS bans crawlers without written permission | https://bilibili.com/blackboard/era/mF8ZYQRgNDBGWD3j.html | **Unverified**: the page renders only with JavaScript (the fetch returned the title "Terms of Service20250609"). Marked unverified in the file. Claim 28 supports the same conclusion |
| 30 | Reddit is free for approved non-commercial apps at 100 req/min | https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki | **Unverified**: HTTP 403 to the reviewer. Marked unverified in the file. Reddit stays in owner group (b) either way |

Totals: 30 claims checked. 24 supported, 1 supported with tightened wording (TikTok), 3 wrong or inaccurate and fixed (Naver quota, Google Trends API history, Baidu token), 2 unverified and marked (Bilibili ToS, Reddit wiki).

## Structural checks

- **Coverage of ROADMAP-v2.md W2**: all present. YouTube, Reddit, X, TikTok, Instagram, Facebook, Threads, Google Trends, Spotify, Twitch, Mastodon, news beyond GDELT (Common Crawl News, Media Cloud), Weibo, Baidu Index, Douyin, Bilibili, VK, Yandex (Wordstat), Naver and LINE each have a table row. Supported.
- **The "Build now (free, keyless)" group** holds Mastodon tag history and Common Crawl News. Both are keyless (claims 1, 3, 7) and free, and their terms allow the use (claims 5, 8). Stack Exchange is listed as optional in group (a). It is keyless at 300/day, and its terms require only attribution (claims 13, 14), so it may stay. Dailymotion and Deezer are keyless but restricted by their terms, and both are correctly in "Owner decision needed" (claims 10, 12). Lemmy is correctly held in (b) until its bot rules are read. Nothing doubtful was found in the build-now group, so nothing needed to move.
- **Recommendation**: present ("## Recommendation", items 1–4).
- **One-sentence idea**: present on line 1, and again in "Owner decision needed".

## Notes for later tasks

- B2's Naver quota is tighter than first stated. At 1,000 Naver calls/day with 5 keyword groups each, the limit is about 5,000 keyword series a day. That is enough for a few hundred people, but every request also needs the W4 anchor term, which uses one of the 5 slots. The Naver plugin must budget for this.
- The Google Trends alpha API's 5-year rolling window means no backfill before about 2021. The website's 2004 history is not reachable through the API.
- Baidu Index might become feasible if the project can obtain "authorised Baidu Index user" status (unverified). It remains group (c).

VERDICT: PASS
