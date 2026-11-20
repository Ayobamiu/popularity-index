# Logbook: d-admission-signoff

**Date:** 2026-11-14  
**Task:** Record owner's verbatim admission sign-off for mastodon and ccnews  
**Scope:** records / docs only; no code, scores, tests, or `sources.toml` changes.

## What was tried

1. Read SPEC.md, ROADMAP-v2.md, METHOD.md, redteam/REPORT.md.
2. Verified `data/v2/sources.toml` registry values before writing:
   - `[sources.mastodon]`: kind = `social_post_mentions`, operator = `mastodon`
   - `[sources.ccnews]`: kind = `news_mentions`, operator = `commoncrawl`
   These match the values the task brief expected; no registry mismatch to flag.
3. Verified annotated tag `contract-v2` exists on commit `2811798` (owner choice 1a).
4. Updated `decisions/admission/mastodon.md` and `decisions/admission/ccnews.md`:
   replaced pending / await / "do not treat this file as that sign-off" wording with
   an `Owner sign-off (2026-11-14, task h-v2-signoff)` section quoting owner
   verbatim `> 1a, 2a`, labelled assistant context as not the owner's words, and
   stated approved kind/operator matching the registry (with human-readable name
   notes).
5. Updated pending references in `research/v2/final-gaps.md`,
   `research/v2/SUMMARY.md`, `docs/admission.md`, and historical logbook lines that
   still claimed mastodon/ccnews admission sign-off was pending. METHOD.md had no
   such pending claim. Recorded in final-gaps that `contract-v2` exists (owner 1a).

## What was learned / decided

- Owner answer (task `h-v2-signoff`, 2026-11-14), verbatim: `1a, 2a`.
- Assistant context (not owner words): 1a = create `contract-v2` now (done on
  `2811798`); 2a = approve both sources as declared (mastodon: social posts /
  mastodon.social; ccnews: news mentions / Common Crawl).
- Registry slugs approved: mastodon → `social_post_mentions` / `mastodon`;
  ccnews → `news_mentions` / `commoncrawl`.

## Dead ends

- None. No code path touched; no human follow-up needed.

## Later tasks must know

- Mastodon and ccnews kind+operator admission sign-off is on record; do not re-ask.
- G-7 (`contract-v2` tag) is closed on this branch.
- Remaining owner-pending release items: B2 keys, B4 emails, B5, daily scheduler,
  merge v2.
- Open builder residuals unchanged: G-3 context matching; G-9 disclosed holes.

## Test run

```
uv run pytest -m 'not slow' -q
```
→ **598 passed, 71 deselected in 110.34s**
