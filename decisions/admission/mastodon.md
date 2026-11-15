# Admission: mastodon

- **Date:** 2026-11-14
- **Reviewer:** Built under owner decision W2 ("get the free ones first" /
  [decisions/W2-platforms.md](../W2-platforms.md); keyless Mastodon is research
  candidate 1 in [research/v2/W2-platforms.md](../../research/v2/W2-platforms.md)).
  W4 requires human review of every platform, its declared kind, and its
  operator at admission ([decisions/w4-weights.md](../w4-weights.md), Bpin).
  Owner sign-off recorded below (task `h-v2-signoff`, 2026-11-14).
- **Plugin:** `popindex/sources/mastodon.py`
- **Registry row:** `[sources.mastodon]` in `data/v2/sources.toml`
- **Kind:** `social_post_mentions` (taxonomy Q1 b: social posts; matches
  hashtag mentions in public posts on mastodon.social)
- **Operator:** `mastodon` (mastodon.social instance feed; one operator slug for
  this feed — not a mirror of another registered operator)
- **Measure:** people (`accounts` per day; prefer people over `uses` per Q5 a)
- **Pinned kind already active?** yes (`social_post_mentions` in `pinned_kinds`)
- **Checklist:** platform / kind / operator / measure / terms / daily / pin
  - platform: public keyless `GET /api/v1/tags/{hashtag}`; offline `fetch()` from
    committed snapshot
  - kind: `social_post_mentions` (owner-approved; see Owner sign-off)
  - operator: `mastodon` (owner-approved; see Owner sign-off)
  - measure: people
  - terms: mastodon.social ToS; keyless; User-Agent with no personal contact data
  - daily: `fetch_latest()` for W5 update; no prompts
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

**Approved for this source (matches `data/v2/sources.toml` `[sources.mastodon]`):**
kind `social_post_mentions`, operator `mastodon`. The human-readable names
"social posts" and "mastodon.social" name those registry values.

- **Notes:** Free, keyless, ToS-compliant plugin built under ROADMAP W2 "build
  without a decision" for free sources and the owner's W2 priority to get the
  free ones first. Counts are distinct accounts using the person's name-derived
  hashtag on a UTC day (~7-day API history; series starts at first collection).
  Filling this admission record closes the per-platform file gap called out in
  `research/v2/final-gaps.md` (mastodon / ccnews admission records). Registry
  fields are unchanged by this record-only task.
