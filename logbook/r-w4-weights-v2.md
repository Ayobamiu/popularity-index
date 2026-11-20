# 2026-11-07 — research W4+W11: count types and weighting schemes (retry, command-checked)

## Output
- `research/v2/w4-weights.md`: taxonomy (consumption, mentions, engagement, creation, following;
  people vs actions), three weighting options (fixed by rule, equal per type, pre-registered
  data-derived) against the SPEC criteria, the type → operator → source sharing rule with a worked
  numeric example, how it replaces v1 Step 3 (agreement × GLS co-movement), a draft Definition
  sentence, a recommendation and 7 owner questions. 20 numbered sources. No code, METHOD.md, scoring
  or tests changed.

## What I did
1. Read SPEC.md, ROADMAP-v2.md (W4+W11), METHOD.md (Definition, Step 3), redteam/REPORT.md (R2-1,
   R2-2), research/v2/redteam-fixes/rt-split-floor.md, the source plugins list and the frozen
   tests/acceptance/ files + popindex/types.py (read only).
2. Web search (Keenable) for prior art and platform docs; checked every cited URL with curl on
   2026-11-07: all 200 except the OECD handbook page (403 to a script; content read via search
   index copy, marked in the source list). Dropped one JRC URL that returned 404.

## Sources consulted
Wikimedia pageviews/edits API refs and Unique Devices page; GDELT DOC 2.0; Bluesky searchPosts;
HN Algolia API; Mastodon Tag entity; Common Crawl news; YouTube Videos resource; Google Trends FAQ,
GNI Trends basics and G-TAB paper; PlumX categories; OECD/JRC composite-indicator handbook and JRC
COIN weighting slides; UNDP HDI technical notes; Dawes 1979; Douceur 2002 (Sybil); COS
preregistration; Goodhart's law.

## Key findings
- All seven committed sources fall in two types: Wikipedia = consumption; GDELT, Bluesky, HN,
  Mastodon, CC-NEWS = mentions. Equal-per-type today gives Wikipedia 1/2 (v1 measured share 0.295).
  Splitting mentions into news vs social posts gives three types (Wikipedia 1/3).
- Mastodon's plugin counts accounts (people); all other v1/v2 sources count actions.
- Type sharing caps a fake platform's damage at its type's share but still dilutes real members of
  that type; needs exact-copy merge + one slot per operator + admission (Sybil limit, Douceur).
- Contract constraint for builders: `Observation` has no type field and the frozen tests use
  untyped sources (`alpha`, `gamma_0..4`, `platform_from_2031`), so types must come from plugin
  metadata with a default type for undeclared sources, and exact copies must still merge so the
  frozen 5-way split test keeps tau ≥ 0.95.

## Open issues
- Owner decisions needed (questions 1–7 in the report); answer path suggested: `decisions/weights.md`.
- Effect of equal-per-type on YouGov Spearman / event recall not measured (and should be measured
  only after the decision, to avoid benchmark tuning).
- Which red-team tests depend on the agreement factor (e.g. sock-puppet) was not checked; a build
  task must re-run tests/redteam/ after any change.
- Draft Definition word count vs the 120-word limit not checked against final text.
