# Logbook: rv-w2-platforms (review of W2 platform research)

Date: 2026-11-07. Role: reviewer.

- I fetched 30 cited claims' URLs live, with cost, key and ToS claims first, and re-ran the Mastodon, CC-NEWS and Dailymotion probes.
- Fixed in research/v2/W2-platforms.md:
  - Naver DataLab quota: 25,000 → 1,000 calls/day. The official doc governs; the 25,000 figure came from a third-party CLI.
  - Google Trends: the alpha API's history is a rolling 5 years; 2004 applies to the website.
  - Baidu Index: the 24h token can be refreshed through an interface by authorised users; a manual login is needed only otherwise.
  - TikTok eligibility wording: now "academic or not-for-profit".
  - Added a readable URL for the mastodon.social terms.
- Marked unverified: the Bilibili ToS (page needs JavaScript) and the Reddit Data API wiki (HTTP 403).
- The build-now group (Mastodon, CC-News, optional Stack Exchange) is confirmed free, keyless and allowed by its terms. All roadmap platforms are covered, and the recommendation and one-sentence idea are present.
- Findings: research/v2/reviews/W2-review.md. VERDICT: PASS.
- No code changed.
