# Admission: ccnews

- **Date:** 2026-11-14
- **Reviewer:** Built under owner decision W2 ("get the free ones first" /
  [decisions/W2-platforms.md](../W2-platforms.md); keyless Common Crawl News is
  research candidate 2 in [research/v2/W2-platforms.md](../../research/v2/W2-platforms.md)).
  W4 requires human review of every platform, its declared kind, and its
  operator at admission ([decisions/w4-weights.md](../w4-weights.md), Bpin).
  Owner sign-off recorded below (task `h-v2-signoff`, 2026-11-14).
- **Plugin:** `popindex/sources/ccnews.py`
- **Registry row:** `[sources.ccnews]` in `data/v2/sources.toml`
- **Kind:** `news_mentions` (taxonomy Q1 b: news; matches GDELT's kind —
  written about in news articles)
- **Operator:** `commoncrawl` (Common Crawl News WARC feed; distinct from the
  `gdelt` operator — not a mirror)
- **Measure:** actions (distinct article URLs whose page contains the person's
  full name; people counts are not offered on this route)
- **Pinned kind already active?** yes (`news_mentions` in `pinned_kinds`)
- **Checklist:** platform / kind / operator / measure / terms / daily / pin
  - platform: public keyless CC-NEWS WARC paths + files; offline `fetch()` from
    committed snapshot; stream-and-summarise (no article text stored)
  - kind: `news_mentions` (owner-approved; see Owner sign-off)
  - operator: `commoncrawl` (owner-approved; see Owner sign-off)
  - measure: actions (only measure available)
  - terms: Common Crawl terms of use; keyless; User-Agent with no personal
    contact data
  - daily: `fetch_latest()` for W5 update; no prompts; lag_days = 2
  - pin: kind already pinned-active
- **Decision:** admitted to the committed registry (row live and scorable under
  W4). Kind and operator approved by owner sign-off below.

## Owner sign-off (2026-11-14, task h-v2-signoff)

Owner answer, verbatim:

> 1a, 2a

Assistant context (not the owner's words): 1a = create the contract-v2 tag now
(done on the owner's behalf: annotated tag `contract-v2` on commit `2811798`).
2a = approve both new sources as declared in
`decisions/admission/mastodon.md` (kind 'social posts', operator mastodon.social)
and `decisions/admission/ccnews.md` (kind 'news mentions', operator Common Crawl).

**Approved for this source (matches `data/v2/sources.toml` `[sources.ccnews]`):**
kind `news_mentions`, operator `commoncrawl`. The human-readable names
"news mentions" and "Common Crawl" name those registry values.

- **Notes:** Free, keyless, ToS-compliant plugin built under ROADMAP W2 "build
  without a decision" for free sources and the owner's W2 priority to get the
  free ones first. Same "quoted full name" matching idea as GDELT, independent
  crawl corpus (Common Crawl). Filling this admission record closes the
  per-platform file gap called out in `research/v2/final-gaps.md` (mastodon /
  ccnews admission records). Registry fields are unchanged by this
  record-only task.
