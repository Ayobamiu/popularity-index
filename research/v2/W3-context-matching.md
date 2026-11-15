# W3. Context matching on non-Wikipedia sources (plan)

Research for `ROADMAP-v2.md` W3, task `r-w3-escalate`. **No pipeline code or scores were changed.**
This plan says how approved policy P ([decisions/w3-names.md](../../decisions/w3-names.md)) can apply
its context rule (C3) on GDELT, Bluesky, Hacker News, CC-News and Mastodon. That rule says an ambiguous
name counts only when the same document contains a context term chosen by rule. Escalating to a
model-based matcher (L) was considered and declined
([decisions/w3-escalation.md](../../decisions/w3-escalation.md)).

Numbers in brackets `[n]` point to Sources. Items marked **[measured 2026-11-14]** were run live from
this worktree; the exact request is given. Anything not checked is marked **[unverified]**.

## Idea in one plain sentence

For a shared name like "Drake", each source must let us see the words around the name (the article's
list of names, the post, the comment), so the rule "count it only if a fixed context word for that
person is also there" can be checked. Sources whose search tells us only a total count need a different
query or must leave shared names out.

## The rule being applied (unchanged, from P)

* An alias that is **unique** (names one entity) counts directly. This needs no context and works on
  count endpoints as today.
* An **ambiguous** alias counts for person X only if the same document contains **exactly one**
  candidate's context term: P's fixed term list (full name, enwiki title parenthetical, field words,
  country words; `popindex/resolve.py`, pinned by `parameters_sha256`). Each document counts once
  across aliases.
* What differs per source is **what "the same document" is** and **whether we can see it**.

The escalation eval found P's misses on index people are concentrated where the evaluation text is short:
GDELT headlines (ambiguous recall_index 41.2%, 7/17) versus Wikipedia (100%, 25/25) and Hacker News
(87.0%, 20/23) [W3E]. Those GDELT rows were sampled from GDELT DOC article titles
(`scripts/sample_mentions.py`, "GDELT DOC ArtList (article titles + URLs)"), not from full GKG rows.

## Per source

### GDELT

* **What we can see.** Each GKG row describes one article. It carries `V1PERSONS` ("the list of all
  person names found in the text"), `V1ORGANIZATIONS`, themes, and in GKG 2.x `V2ENHANCEDPERSONS` with
  "the approximate character offset of the reference of that person in the document", plus `V2.1ALLNAMES`
  ("all proper names referenced in the document") [1]. GKG 1.0 rows likewise compile lists of person,
  organization and location names [2]. GKG 2.x is published in 15-minute update batches [1]. The
  committed v1 route reads daily GKG 1.0 files and the `PERSONS` field
  (`scripts/refresh_gdelt.py` docstring).
* **Article text is not in the row** [unverified as a stated rule in the codebook; the row has the URL
  as `V2DOCUMENTIDENTIFIER` [1] and lists of extracted names, not the body].
* **Plan.**
  1. Match a name **only as a whole entry** of the PERSONS list, not as a substring of the folded field.
     This closes the v1 substring leak (red team R2-8 a, `redteam/REPORT.md`) and is the step
     w3-names.md already allows "as part of how P matches GDELT names".
  2. The **context document is the row**: P's context terms are looked for in the row's
     PERSONS + ORGANIZATIONS + ALLNAMES (+ themes, if the theme vocabulary is mapped once to P's field
     words; [unverified] whether that mapping is clean). A "Drake" row that also lists "Kendrick Lamar"
     only passes if a fixed term of Drake's matches. P's current terms are field and country words, so
     a co-occurring person's name passes only when the term list contains it. See open question 1.
  3. A full name that is a unique alias ("Aubrey Graham") counts directly, with no context needed.
* **Cost.** None extra: the same daily files, and the same rows already read.
* **Must measure before scoring.** Re-label a GDELT sample drawn from **GKG rows** rather than DOC
  titles, so the eval sees what production sees. The current sample cannot show the row's name lists.

### Bluesky

* **What we can see.** `app.bsky.feed.searchPosts` returns `posts` (post views with the record text) and
  an optional `hitsTotal`, described as "may be rounded/truncated, and may not be possible to paginate
  through all hits"; `limit` is 1-100; the cursor "may not necessarily allow scrolling through entire
  result set"; query syntax is "unspecified, but Lucene query syntax is recommended" [3]. v1 stores only
  `hitsTotal` per day, capped at 10,000 per query, and found that paging undercounts
  (`scripts/refresh_bluesky.py` docstring).
* **Measured 2026-11-14** (`https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=…&since=2026-11-01T00:00:00Z&until=2026-11-02T00:00:00Z&limit=1`):
  `Drake` → 418, `Drake album` → 3, `Drake rapper` → 0, `Drake AND (rapper OR album)` → 0,
  `Drake rapper OR Drake album` → 0. Space-separated words act as AND. The OR forms returned 0, so
  **boolean OR does not work in practice** on this host.
* **Plan.** OR is unavailable and paging undercounts, so there are two routes:
  * **(a) One AND query per (alias, context term)**, summed with overlap removed. Overlap cannot be
    removed from counts alone, and P's list holds 20-40 terms per person, which multiplies requests by
    20-40 for each ambiguous person-day. **Not recommended.**
  * **(b) Count shared names from post text on a capped sample.** Page up to N posts per ambiguous
    person-day (N fixed, e.g. 100, one request), apply P's context rule to each post's text, and scale
    `hitsTotal` by the passing share. This is the same rule for everyone and stores only counts, but the
    share is estimated from the first page. The ranking `sort=latest` is fixed [3]. Whether the first
    page is representative is **[unverified]**.
  * **Recommended:** unique aliases and verified handles stay on `hitsTotal` (no change). Ambiguous names
    use (b) with a recorded N, and a lower-bound note in METHOD.md. Short posts carry little context
    (the probe shows 3 of 418 "Drake" posts contain "album"), so expect low recall for shared names on
    Bluesky whatever is done. Verified Bluesky handles (DIDs, research §B [W3]) are the high-precision
    route for these people: the `mentions` filter "Only matches rich-text facet mentions" and resolves
    handles to DIDs [3].

### Hacker News

* **What we can see.** `https://hn.algolia.com/api/v1/search` and `search_by_date` take `query`, `tags`,
  `numericFilters`, `hitsPerPage` and `page`. Hits carry `title`, `url`, `story_text` and `comment_text`.
  The rate limit is 10,000 requests per hour per IP [4]. v1 already pages small months
  (≤ 2,000 hits) and buckets by day (`scripts/refresh_hackernews.py` docstring), so the text is already
  passing through the fetcher and is simply not kept.
* **Measured 2026-11-14** (`numericFilters=created_at_i>1759276800,created_at_i<1761955200`,
  `hitsPerPage=0`): `Drake` 546, `Drake rapper` 0, `Drake album` 0, `Drake OR album` 0, and
  `query=Drake rapper album&optionalWords=rapper album` 179. **No usable OR via the query string**;
  `optionalWords` changes the count in a way not explained here **[unverified, not used]**.
* **Plan.** For ambiguous aliases, page the hits (as v1 already does for small months), apply P's
  context rule to `title` + `story_text` + `comment_text` of each hit, and store the passing count per
  day. Months too large to page fall back to the daily count only for unique aliases. For ambiguous
  ones, take the first fixed N hits per day and scale, as for Bluesky. **Cost:** close to zero for
  sparse months; HN is sparse (`refresh_hackernews.py`).
* The labelled sample's HN rows are story title + comment text, which is the same unit, so the eval's HN
  numbers (P ambiguous recall_index 87.0%, precision 55.6%) [W3E] carry over directly.

### CC-News

* **What we can see.** CC-NEWS holds news articles "from news sites all over the world", in WARC
  files; new files appear daily [5]. The repo source reads each WARC's HTTP responses and matches the
  quoted full name in raw page bytes (`popindex/sources/ccnews.py` docstring). **The full page text is
  local** while each file is scanned.
* **Plan.** This source can apply P exactly. For each article that contains an ambiguous alias as a
  whole phrase, check P's context terms in the same page (after stripping HTML), and count the article
  for the one person whose term matches. Unique aliases count directly. **Cost:** extra CPU only, with
  no extra download. Pages are long, so context hits are likely. Pages also contain navigation and
  "related stories" boxes, so a context term can come from another story on the page **[unverified
  size]**. Restrict the context window to the article body (the `<article>` element or the main text
  block) if one is present. Otherwise use a fixed character window (e.g. ±500 characters) around the
  alias. Pick one up front and record it.
* **Must measure:** a labelled CC-News sample (none exists yet).

### Mastodon

* **What we can see.** The repo source reads `GET /api/v1/tags/{hashtag}` daily `history` counts
  (`uses`, `accounts`) and keeps no text (`popindex/sources/mastodon.py` docstring, citing [6]). Full-text
  status search needs an authenticated request and an Elasticsearch backend: "full text search is not
  available to unauthenticated users" [7]. The hashtag timeline `GET /api/v1/timelines/tag/:hashtag` is
  public unless the instance disabled public preview. It returns statuses with `content`, max 40 per
  page, paged with `max_id`/`since_id` [8].
* **Plan.** Hashtags are built from the full name (`taylorswift`), so a **multi-word** name's hashtag is
  close to unique. Treat it like a unique alias, after checking it against the C2 table as a folded
  string. A **one-word** name's hashtag (`#drake`, `#lisa`) is ambiguous, so pick one of two routes:
  * **(a) Exclude.** One-word ambiguous hashtags contribute 0 on Mastodon. This is precision-first and
    uniform, and the cheapest.
  * **(b) Sample and scale.** Read up to N statuses per day from the tag timeline [8], apply P's
    context rule to `content`, and scale the `accounts` count by the passing share. Within the
    ~7-day history window the cost is one or a few requests per ambiguous person-day.
  * **Recommended: (a) now, (b) only after a labelled Mastodon sample exists.** Mastodon is the
    smallest source, so (a) costs little recall overall. This is a judgement, not measured.

## Cross-source rules (all sources)

1. **Same rule, same terms everywhere.** Context terms come only from P's pinned parameters. No source
   gets its own word list (SPEC "simple", no per-person tuning).
2. **Store counts, never text.** The text is read in memory, the rule is applied, and only the daily
   count is kept, as every source does today.
3. **Fixed sample sizes are part of the method.** Where a source can only be read through a first page
   (Bluesky, Mastodon, large HN days), N and the sort order are fixed up front and written in
   METHOD.md. The scaled count is marked as an estimate.
4. **Daily run with no human input.** Every route above is a fixed request pattern plus a fixed rule.
   None needs labelling at run time.
5. **Measure before switching scores.** For each source, a labelled sample in that source's real unit
   (GKG row, post, comment, page) and a sealed split, as the escalation decision requires
   (condition 2). Report precision, recall_index and recall_all.

## Open questions (research; none needs the owner)

1. **Co-occurring names as context.** On GDELT, the strongest context for "Drake" is often another
   person's name in the same row (e.g. "Kendrick Lamar"). P's terms do not include related people. The
   escalation eval tried adding one-hop Wikidata labels (M1). That cost precision on Hacker News and
   Wikipedia text (ambiguous precision 46.5% vs 55.9%) [W3E]. On GKG name lists, which hold only proper
   names, the result may differ **[unverified]**. Adding these terms would change P's parameters and
   needs a pre-registered, sealed test (w3-names.md "does not allow" 4).
2. **Representativeness of first-page samples** on Bluesky and Mastodon **[unverified]**.
3. **CC-News boilerplate** (context terms from other stories on the page) **[unverified size]**.

## Sources

1. GDELT Global Knowledge Graph Codebook V2.1 (V1PERSONS, V1ORGANIZATIONS, V2ENHANCEDPERSONS with character offsets, V2.1ALLNAMES, V2DOCUMENTIDENTIFIER, 15-minute update batches): http://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf (read 2026-11-14)
2. GDELT GKG 1.0 codebook (rows compile lists of person, organization and location names): http://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook.pdf (cited as [42] in research/v2/W3-names.md)
3. Bluesky App OpenAPI spec, path `/xrpc/app.bsky.feed.searchPosts` (q syntax, limit 1-100, cursor, since/until, mentions, hitsTotal description): https://endpoints.bsky.app/openapi.bluesky-app.json (read 2026-11-14)
4. HN Search API (endpoints, parameters, hit fields, 10,000 requests/hour/IP): https://hn.algolia.com/api (read 2026-11-14)
5. Common Crawl, "News Dataset Available" (CC-NEWS content, WARC format, daily files): https://commoncrawl.org/blog/news-dataset-available (read 2026-11-14)
6. Mastodon tags API (`/api/v1/tags/:id`, daily history): https://docs.joinmastodon.org/methods/tags (cited in `popindex/sources/mastodon.py`)
7. Mastodon search API ("full text search is not available to unauthenticated users"; limit max 40): https://docs.joinmastodon.org/methods/search/ (read 2026-11-14)
8. Mastodon timelines API (`/api/v1/timelines/tag/:hashtag`, public unless preview disabled, max 40, max_id/since_id): https://docs.joinmastodon.org/methods/timelines/ (read 2026-11-14)

[W3E]. Escalation eval: research/v2/results/w3-escalation-eval.md (this task).
[W3]. research/v2/W3-names.md (alias sources, C2/C3, handles).
Repo files cited by path: `scripts/refresh_gdelt.py`, `scripts/refresh_bluesky.py`, `scripts/refresh_hackernews.py`,
`scripts/sample_mentions.py`, `popindex/sources/ccnews.py`, `popindex/sources/mastodon.py`, `popindex/resolve.py`,
`redteam/REPORT.md` (R2-8).
