# Decision W3: how policy P reads CC-News, Mastodon, Hacker News and Bluesky

**Delegated decision (owner standing rule 2026-11-09)**

**Date:** 2026-11-15
**Task:** `b-g3-text-sources` (G-3 part 2). Logbook: [logbook/b-g3-text-sources.md](../logbook/b-g3-text-sources.md)
**Workstream:** W3 (names)
**Builds on:** [w3-names.md](w3-names.md) (owner: P), [w3-escalation.md](w3-escalation.md) (keep P),
[w3-context-gdelt.md](w3-context-gdelt.md) (shared `attribute_document`),
[research/v2/W3-context-matching.md](../research/v2/W3-context-matching.md) (the plan).
**Code:** `popindex/names/policy.py`, `popindex/sources/{ccnews,mastodon,hackernews,bluesky}.py`,
`scripts/refresh_{hackernews,bluesky}.py`.

## Idea in one plain sentence

A shared name on these four sources counts for someone only when the same page, post or comment also
carries one of that person's fixed context words (or the name is already unique), using one pinned
sample size and one Mastodon rule so the daily run never needs a human.

## What the plan already fixed (not re-decided here)

* Same pinned P terms everywhere (`parameters_sha256` unchanged); store counts never text; daily run
  needs no human input.
* Unique aliases count directly; ambiguous aliases need exactly one candidate's context term; each
  document counts once per person.
* CC-News strips HTML; when `<article>` / `<main>` is present, match+context use only that
  block; otherwise ±500 around each alias span.
* Mastodon uses plan route (a) for now (exclude one-word ambiguous hashtags).
* Hacker News pages hits for ambiguous aliases and applies P to title + story_text + comment_text.
* Bluesky keeps `hitsTotal` for unique aliases; ambiguous aliases use a first-page sample and scale.

## Choices the plan left open

### 1. Fixed sample size N (Bluesky and large HN days)

| Option | Trade-off |
|---|---|
| A. N = 100 (one Bluesky request at `limit=100`; HN first 100 hits) **(chosen)** | Plan's example; one request on Bluesky (`limit` max 100); cheap on HN. First-page representativeness is **[unverified]** (research open question 2). |
| B. N = 40 | Smaller, faster; noisier share estimate. |
| C. N = 1000 (page HN; many Bluesky requests) | Better estimate; Bluesky paging undercounts and needs many calls; not "one request". |

**Choice: A (N = 100).** It matches the plan's example, fits Bluesky's max `limit` in one call, and
stays within HN's rate budget.

### 2. Bluesky / large-HN sort order

| Option | Trade-off |
|---|---|
| A. `sort=latest` (Bluesky); HN `search_by_date` chronological **(chosen)** | Plan-fixed; reproducible; not popularity-ranked toward spam. |
| B. Default / top ranking | Could bias the sample toward viral posts; not what the plan recorded. |

**Choice: A.** Recorded in METHOD.md with N.

### 3. CC-News context window when no `<article>` / `<main>`

| Option | Trade-off |
|---|---|
| A. ±500 characters around the alias **(chosen)** | Plan's example; limits nav/related-story boilerplate (research open question 3, size unverified). |
| B. ±200 | Tighter, more precision, more misses when the context word is farther. |
| C. Whole page text | Max recall; navigation and "related stories" can plant a context word. |

**Choice: A (±500).** When `<article>` or `<main>` exists, whole-phrase matching and context both
run only on that element's inner HTML (stripped): an alias outside the block cannot borrow a
context term from inside it. When neither tag is present, each matched span gets its own ±500
window built from that span (not from the first `find(alias)` on the page), and any attributing
span credits the person.

### 4. Mastodon route

| Option | Trade-off |
|---|---|
| A. Exclude one-word ambiguous hashtags; multi-word hashtags count after a C2 check on the folded name or folded hashtag string **(chosen)** | Plan's recommendation; precision-first; no status-timeline fetch; works offline on the 7-day series. |
| B. Sample up to N statuses from the tag timeline and scale `accounts` | Needs labelled Mastodon sample first (plan); extra requests per ambiguous person-day. |

**Choice: A.** Multi-word (or unique one-word) keeps the day's `accounts` when `is_unique(name)` or
`is_unique(hashtag(name))`; one-word ambiguous names contribute 0.

### 5. Scaling rule for first-page samples (Bluesky, large HN days)

| Option | Trade-off |
|---|---|
| A. `round(hitsTotal * passing / sampled)` with `estimate=true` when sampled < hitsTotal **(chosen)** | Same rule for everyone; stores a count only; marked as an estimate in the raw day record. |
| B. Keep only the raw passing count (no scale) | Lower bound, not comparable to unique-alias `hitsTotal` days. |
| C. Scale only when sampled ≥ 30 | Adds a tunable threshold; fails SPEC "simple". |

**Choice: A.** Fixed, uniform, no human input.

## Historical vs live (honesty)

* **Mastodon** (7-day series, outside the v1 window): re-derived under route (a) from the same raw tag
  payloads — no text needed. All committed Mastodon days are under P.
* **Hacker News:** P runs on the refresh / live path (page + context, or first-N scale). Committed
  person-days for **unique** names are unchanged (P agrees with v1 without context). Committed
  person-days for **ambiguous** names stay under **v1** until those months are re-fetched with hit
  text; they are not invented. METHOD.md lists which.
* **Bluesky:** unique aliases stay on committed `hitsTotal` (P-agree). Ambiguous aliases on committed
  days stay **v1** (no post text in cache); live refresh applies the N=100 sample. METHOD.md lists which.
* **CC-News:** the one committed day (2026-11-05) stays **v1** (summaries have hashes, not page text;
  re-download is ~13 GB). Live `fetch_latest` days after the snapshot use P. METHOD.md lists which.

## What this does not change

The Definition, P's parameters, the W4 weights, the v1 contract (`tests/acceptance/`,
`popindex/types.py`), GDELT's already-recorded field choices, or `gdelt_geo`.
