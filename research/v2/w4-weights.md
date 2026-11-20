# W4 + W11: kinds of counts and their weights (research)

Status: research only, written 2026-11-07; citations audited 2026-11-07 (logbook/rv-w4-weights.md). Nothing here is decided. The owner decides the taxonomy
and the weighting scheme (ROADMAP-v2.md, W4 decision gate); answers go in `decisions/weights.md`.
No code, METHOD.md or scoring was changed.

Repo facts (v1 method, red-team numbers) are cited by file path. Outside facts are cited as [n],
with the list under "Sources". Anything not verified is labelled **assumption**.

## Idea in one sentence

We sort every platform's numbers into a few kinds of attention (what people watch or read, what is
written about them, how people react, what people make about them, how many follow them), give
each kind a fixed, equal share of the score, and make the platforms of one kind split that kind's
share, so adding more platforms of a kind, real or fake, never adds weight to that kind.

## Taxonomy

Prior art: altmetrics already sorts attention counts into kinds. PlumX uses five categories
(Citations, Usage, Captures, Mentions, Social Media), with clicks, downloads, views and video plays under Usage, news media and blog posts under Mentions, and shares, likes and comments under Social Media [11]. The
taxonomy below follows the same idea, adapted to people rather than papers. Composite-index
guidance says weights should follow a stated framework of dimensions [12][13], and the UN Human
Development Index is a well-known example: three dimensions with equal weight, where the
education dimension averages its two indicators first [14].

"People" means the count is of distinct accounts/devices/users. "Actions" means one person can add
many units (one reader can load a page 50 times). This matters for gaming: a count of actions can
be inflated by one actor repeating the action, while a count of people has to be inflated by
creating accounts (still possible, but costlier; a Sybil attack in Douceur's sense [16]).

| Type | What it measures | People or actions | Example platforms (v1/v2 sources in **bold**) |
|---|---|---|---|
| **Consumption** (flow) | someone looked at / listened to / searched for the person | Mostly **actions**. Wikipedia pageviews count page requests ("Get number of page views for a page"), split by agent: self-identified bots are `spider`, heuristically detected bots are `automated` [1]. Wikimedia's people-like count is "unique devices", which is published per project, not per article, and counts devices, not people [2]. YouTube `viewCount` is "the number of times the video has been viewed" (actions) [9]. Google Trends is scaled 0–100 "based on a topic's proportion to all searches on all topics", not a count [10]; values are relative and rounded to integers [19][20]. | **Wikipedia pageviews** (`wikipedia`) [1]; YouTube views [9]; Google Trends [10] |
| **Mentions** (flow) | someone wrote about the person | **Actions** (articles, posts). GDELT DOC 2.0 returns, per query, coverage volume as a share of all monitored articles (`TimelineVol`) or "the actual number of distinct articles" (`TimelineVolRaw`) [4]; Bluesky `searchPosts` returns matching posts plus an optional `hitsTotal`, "Count of search hits. Optional, may be rounded/truncated" [21] (endpoint page: [5]); HN Algolia search filters by `story`/`comment` tags and returns `nbHits` [6]; CC-NEWS contains "news articles from news sites all over the world" [8] (v1 plugin counts distinct article URLs, METHOD.md "Sources"). Exception: the Mastodon tag history reports per day both `uses` ("the counted usage of the tag") and `accounts` ("the total of accounts using the tag") [7]; the v2 plugin uses `accounts`, so that source counts **people** (METHOD.md "Sources"). | **GDELT** (`gdelt`) [4], **Bluesky** (`bluesky`, the third v1 source; logbook/2026-11-05-build-source-third.md) [5], **Hacker News** (`hackernews`) [6], **Mastodon** (`mastodon`) [7], **CC-NEWS** (`ccnews`) [8] |
| **Engagement** (flow) | someone reacted to content about/by the person | Mixed. YouTube `likeCount` is "the number of users who have indicated that they liked the video" (**people**), while `commentCount` is "the number of comments for the video" (**actions**) [9]. PlumX puts shares, likes and comments in its Social Media category [11]. | YouTube likes/comments [9]; none in v1 |
| **Creation** (flow) | someone made something about the person (edit, upload, fan page) | **Actions**. The Wikimedia Analytics API serves daily edits to a page, filterable by editor type; its own example counts "only changes made by registered users that are not bots" (`/metrics/edits/per-page/…/user/daily/…`) [3]. | Wikipedia edits per article [3]; none in v1 |
| **Following** (stock) | how many accounts subscribe to the person | **People** (accounts). A stock: it is the running total of past follows, not today's attention. **Assumption:** a stock should enter as its daily change (a flow), or not at all, because a stock changes little day to day and would mostly re-rank by past fame; this needs owner input (Question 2). | follower/subscriber counts (YouTube channels, Bluesky, Mastodon profiles); none in v1 |

Observations:

* **All six committed sources sit in two types** (`popindex/sources/` has six plugins: `wikipedia`, `gdelt`, `bluesky`, `hackernews`, `mastodon`, `ccnews`; an earlier draft said seven). Wikipedia is consumption. GDELT, Bluesky,
  Hacker News, Mastodon and CC-NEWS are all mentions (METHOD.md "Sources"). Engagement, creation and
  following are empty today. Any type-weight scheme therefore, at first, mostly decides one number:
  how much Wikipedia counts against all the mention sources together.
* **"Mentions" may be two types.** News articles (GDELT, CC-NEWS) are written by journalists;
  social posts (Bluesky, HN, Mastodon) are written by the public. Splitting them gives three
  populated types instead of two. This is an owner choice (Question 1), not a fact.
* **The type of a source is a property of the source plugin**, not of the data. `Observation` in
  the frozen `popindex/types.py` has only `person_id, source, date, value`, so the type must come
  from the plugin (e.g. a declared `kind` attribute next to `.name`) and reach `index.py` without
  `index.py` naming any source (tests/acceptance/test_scalable.py). The frozen acceptance tests use
  sources with no declared type (`alpha`…`delta`, `gamma_0..4`, `platform_from_2031`), so an
  undeclared source needs a default type, and the exact 5-way split of `gamma` must still keep
  Kendall tau ≥ 0.95 (tests/acceptance/test_arbitrage_free.py). That forces some within-type rule
  for exact copies (see "Copies of a platform").

## Weighting options

Three weights have to be set: (1) each type's share, (2) how a type's share is split among its
platforms, and (3) for flows vs stocks, whether a type is used at all. This section is about (1),
type shares. Composite-index practice lists equal weights, statistical weights (principal
components / factor analysis, data envelopment analysis, regression) and participatory weights
(budget allocation, analytic hierarchy process) [12][13]. The OECD/JRC handbook notes that "regardless of which method is used, weights
are essentially value judgements", that "most composite indicators rely on equal weighting" (p. 31),
and that equal weights on highly correlated indicators introduce "an element of double counting" (p. 32) [12].

### Option A: fixed by rule (owner sets the numbers once)

The owner writes down a share per type, for example consumption 0.4, mentions 0.3, engagement 0.1,
creation 0.1, following 0.1 (illustrative numbers, **not** a proposal). This is the budget-allocation
idea [12].

* *Simple:* yes, one sentence plus a table.
* *Scalable:* yes for new platforms (they join a type). A new *type* needs a new number from the
  owner, which is a method change.
* *Arbitrage-free:* fixed numbers cannot be gamed day to day. The risk is the choice itself: if the
  numbers are picked after looking at how the ranking or the YouGov correlation changes, they are
  tuned to the benchmark, and the benchmark stops being an outside check (Goodhart's law: "when a
  measure becomes a target, it ceases to be a good measure", Strathern's phrasing of Goodhart [18]).
* *Gaming / benchmark tuning:* low gaming risk, high tuning risk unless the numbers are fixed
  before any results are seen.

### Option B: equal per type (each populated type gets 1/T)

Every type that has at least one admitted platform gets the same share.

* *Simple:* the simplest; "each kind of attention counts the same". "Equal weighting is the most common scheme appearing in composite indicators"; the JRC slides list
  its reasons as "simple and easy to communicate", no prior knowledge of importance, and "no agreement between
  stakeholders" [13]. Dawes found "unit (i.e., equal) weighting is quite robust" for prediction; in his
  graduate-admissions example the equal-weight composite correlated .48 with later faculty ratings,
  "higher than that obtained upon cross-validating the weights obtained from half the sample" [15].
* *Scalable:* yes. A new type joins automatically at 1/T with no number to choose.
* *Arbitrage-free:* no free parameter to tune. Two caveats. (i) Creating a new populated *type*
  changes every type's share, so type admission must be reviewed as carefully as source admission.
  (ii) The type list itself is a choice (two vs three types, see Question 1), and choosing the list
  while watching results is tuning by another name.
* *Gaming / benchmark tuning:* lowest. Today it gives Wikipedia 1/2 of the weight (two populated
  types). In v1's data-driven Step 3 Wikipedia's measured share was 0.295 (redteam/REPORT.md R2-2
  baseline). That is a large change; its effect on the YouGov and event checks is **not measured**
  here and should be reported, not used to choose.

### Option C: derived from data by a pre-registered procedure

A procedure is written down and frozen before anyone looks at its output, for example "type shares
are the loadings of the first principal component of the type scores over the trailing 365 days"
or "inverse-variance weights". Pre-registration is "posting a time-stamped, read-only version of your study plan to a public
repository before beginning data collection or analysis" [17]. The handbook lists PCA/factor analysis weights as a standard statistical route (section 6.1) [12].

* *Simple:* the idea is simple to state; the numbers are not explainable in a sentence.
* *Scalable:* yes, the procedure re-runs as types and platforms are added.
* *Arbitrage-free:* weak. Any weight learned from the data is something an attacker can move by
  moving the data. v1's Step 3 is exactly such a procedure (agreement × redundancy, recomputed
  daily, METHOD.md Step 3), and round 2 showed it can be steered: a swarm of 20 consensus-copying
  fake sources took a median person from #105 to #0, and at k = 5 took ~65% of daily weight
  (redteam/REPORT.md R2-1); a noisy 10-way split raised Wikipedia's share from 0.295 to 0.917
  (R2-2). Freezing the weights for a year (fit once, then fixed) reduces this to "game the fitting
  window", and a pre-registered procedure removes the analyst's freedom but not the attacker's.
* *Gaming / benchmark tuning:* pre-registration controls tuning; it does not control gaming unless
  the fitted weights are then frozen, which turns C into A with a documented origin.

### Summary

| | Simple | Scalable | Hard to game (arbitrage-free) | Hard to tune to a benchmark |
|---|---|---|---|---|
| A fixed by rule | yes | needs a number per new type | yes | only if fixed before results are seen |
| B equal per type | yes (most) | yes | yes | yes, apart from choosing the type list |
| C data-derived, pre-registered | idea yes, numbers no | yes | no if refit daily; yes if frozen | yes (that is what pre-registration is for) |

## Copies of a platform

Rule: weight flows down a tree, **type → platform (operator) → source**. Each type has a fixed
share. A platform's share is the type's share divided among the platforms in it. A source that
is a copy, split or sub-feed of a platform shares that platform's slot. Adding a source never
increases its type's total; it can only re-divide the type among its members. The UN HDI does the
first step the same way: education's two indicators are averaged into one dimension index before
the three dimensions are combined [14]; the OECD/JRC handbook warns that equal weights on the
variables give "the dimensions grouping the larger number of variables … higher weight" (p. 31) [12].

**Worked example** (illustrative numbers, rule B, two types).

Types: consumption = {Wikipedia}, mentions = {GDELT, Bluesky, Hacker News}. Each type gets 1/2;
each mention platform gets 1/2 ÷ 3 = 1/6. Person P's percentiles on one day:
Wikipedia 0.80, GDELT 0.60, Bluesky 0.40, HN 0.20.

* Score: 1/2 · 0.80 + 1/6 · (0.60 + 0.40 + 0.20) = 0.400 + 0.200 = **0.600**.

An attacker adds three fake "mention" sites, each listing P at 0.95.

* *With one vote per platform* (7 equal votes): (0.80 + 0.60 + 0.40 + 0.20 + 3 · 0.95) / 7 =
  4.85 / 7 = **0.693** (+0.093). With unlimited fakes the score tends to 0.95.
* *With type sharing* (mentions now has 6 members, each 1/12): 0.400 + 1/12 · (1.20 + 2.85) =
  0.400 + 0.3375 = **0.7375** in this small example. With unlimited fakes the mention half tends
  to 0.95, so the score tends to 0.400 + 0.475 = **0.875**, and **the consumption half (0.400) can
  never be touched by fake mention sites**. The type's total weight stayed 1/2: no weight was
  added, it was taken from the real mention platforms.

The example shows the honest limit: type sharing caps the damage at the type's share, but within a
type a fake still dilutes the real members. So type sharing must be combined with a within-type
rule:

1. **Exact copies merge** (as v1 does today, METHOD.md Step 3): identical percentile maps are one
   entry. This alone keeps the frozen `gamma` 5-way split test passing, because a proportional
   split gives identical percentiles.
2. **One slot per operator** (the fix proposed for R2-2 in
   research/v2/redteam-fixes/rt-split-floor.md, option A): sources declaring the same operator share
   one platform slot. If the three fakes above were "Bluesky mirrors", the mention type would still
   have 3 slots and P's score would be 0.400 + 1/6 · (0.60 + mean(0.40, 0.95, 0.95, 0.95) + 0.20) =
   0.400 + 1/6 · 1.6125 = **0.669**; the lie is then bounded to one platform's slot (1/6).
3. **Admission** is the only defence against fakes that claim to be new, independent operators:
   "without a logically centralized authority, Sybil attacks are always possible except under extreme
   and unrealistic assumptions" [16]. This matches v1's own
   "Sybil majority" known limit (METHOD.md, Known limits).

## Replacing v1 co-movement

v1 Step 3 computes each source's weight from the data every day: `w_s = A_s · V_s`, agreement with
the consensus times a GLS share of a vote that discounts sources whose residuals or daily moves
co-vary (`sim_day`, `sim_move` with a 0.1 R² floor) (METHOD.md Step 3). Under the recommended
scheme:

* **Removed:** agreement `A_s`, `sim_day`, `sim_move`, the 30-day move window and the GLS solve.
  Round 2 broke both halves: copying the consensus earns full agreement (R2-1), and noise tuned
  under the 0.1 floor earns k votes (R2-2) (redteam/REPORT.md). Fixed weights cannot be steered by
  data, so both attacks lose their lever; what remains is the admission problem in [16].
* **Kept:** Steps 1, 2, 4 and 5 (cells, within-cell percentiles, absent = 0, period = mean of days).
  The daily score is still a weighted mean of percentiles, so the unit-change, saturation and
  monthly-from-daily properties are untouched. Exact-copy merging stays as the within-type rule.
* **Side effect, now simpler:** a day's weights no longer depend on the trailing 30 days, so the
  "same day scores the same in any query window" argument in Step 5 becomes trivial.
* **Lost:** v1 gave a sock-puppet platform with a fake population `A = 0` automatically (attack 2,
  tests/redteam/test_sock_puppet.py). With fixed weights such a platform gets its full slot. This
  must be closed by admission (public, verifiable feeds, declared operator and type). The red-team
  tests that assert on agreement-based behaviour will need re-checking by the builder; that is a
  build task, not part of this research. **Assumption:** most of them still pass because the
  attacks they encode are bounded by the slot share; not verified here.
* **Option to keep some data-driven weight:** run v1's redundancy rule *inside a type only*. This
  keeps protection against noisy splits that hide their operator, at the price of the R2-2 lever
  within that type. Question 4.

**Definition change.** The current sentence "Platforms that mostly agree with the rest count more;
platforms that just copy each other count as one. A person's score for the day blends their
platform scores, giving each platform its share of the vote." would be replaced by something like
(draft for the owner, not adopted):

> Each platform's numbers are sorted into a kind of attention: what people watch or read, what is
> written about them, how people react, what people make about them. Each kind gets an equal share
> of the score, and the platforms of one kind split that share, so adding platforms never adds
> weight to a kind.

**Word limit (checked 2026-11-07 by the reviewer).** The full Definition must stay ≤120 words
(tests/acceptance/test_simple.py). Today it is 112 words. The draft above replaces 36 words with 55,
giving **131 words, which fails the frozen test**. A shorter draft that fits (39 words, Definition
115 words):

> Each platform's numbers belong to one kind of attention, such as views or written mentions. Each
> kind counts equally; platforms of one kind split its share, so adding platforms never adds weight.
> A person's day score blends these shares.

The owner should approve one of these or another wording that keeps the total ≤120 words.

## Recommendation

**Option B, equal share per populated type, with the type → operator → source tree and exact-copy
merging inside each platform slot; types declared by each source plugin and reviewed at admission.**

Reasons:

1. *Arbitrage-free:* no weight is learned from data, so the two open round-2 attacks (R2-1, R2-2),
   which both work by steering the data-driven Step 3, have nothing to steer; a fake or split
   source can at most re-divide its own type's fixed share (worked example above).
2. *No benchmark tuning:* equal shares have no free number, so the YouGov and event checks stay
   outside checks [18]. Equal weights are the composite-index default [13] and robust [15].
3. *Simple:* "each kind of attention counts the same, platforms of a kind share it" is one sentence.
4. *Scalable:* a new platform declares a type and joins it with zero core-code changes; a new type
   joins at 1/T.
5. *Cost to accept:* today Wikipedia alone would carry 1/2 of the score (two populated types), up
   from 0.295; and v1's automatic sock-puppet rejection is lost and must move to admission. Both
   should be stated in the decision.

Not recommended: Option C refit daily (it is what R2-1/R2-2 exploit). Option A is a reasonable
alternative if the owner wants e.g. consumption to count more than mentions, provided the numbers
are recorded before any results are run.

## Questions for the owner

1. **Taxonomy.** Which types?
   (a) five types as listed (consumption, mentions, engagement, creation, following);
   (b) same, but split mentions into *news* (GDELT, CC-NEWS) and *social posts* (Bluesky, HN,
   Mastodon), giving three populated types today;
   (c) fewer types (e.g. consumption vs everything else).
   Trade-off: (b) lowers Wikipedia's share from 1/2 to 1/3 and treats journalists and the public as
   separate audiences; (a) is the list in ROADMAP-v2.md W4. *Recommendation: (b)*, because news and
   public posts are different audiences, but either is defensible.
2. **Stocks.** How do following/subscriber counts enter?
   (a) not at all; (b) as daily change (new followers per day) inside the following type;
   (c) as the level. *Recommendation: (b)*; a level mostly measures past fame (assumption, see
   Taxonomy).
3. **Type weights.** (A) fixed numbers you choose now, before results; (B) equal per populated type;
   (C) a pre-registered data procedure, frozen after fitting. *Recommendation: B.*
4. **Within a type.** How do platforms of one type share its weight?
   (a) equally per declared operator, exact copies merged (simplest, no data-driven weight);
   (b) v1's redundancy (GLS) rule run inside the type only;
   (c) equally per source, no merging (fails the frozen split test; listed for completeness).
   *Recommendation: (a)*, with operator declared per source as in rt-split-floor.md option A.
5. **People vs actions.** When a platform offers both (Mastodon `accounts` vs `uses` [7]), which one?
   (a) prefer counts of people when available; (b) leave it to each plugin. *Recommendation: (a)*,
   since counts of people are costlier to inflate.
6. **Agreement.** Drop v1's agreement factor entirely and rely on admission for fake-population
   platforms, or keep it as a 0/1 gate (weight 0 if a platform's ranking is negatively correlated
   with everyone else)? *Recommendation:* drop it, because a gate driven by data is again a lever
   (R2-1); move the check to admission review.
7. **Definition.** Which replacement wording? (a) the shorter 39-word draft in "Replacing v1
   co-movement" (Definition becomes 115 words, passes the frozen ≤120 test); (b) the longer draft
   (131 words, fails the test, so it would need other sentences cut); (c) your own wording.
   *Recommendation: (a).*

## Sources

1. Wikimedia Analytics API, Page views concept page ("Spiders and automated traffic": self-identified bots → `spider`, heuristic → `automated`): https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/concepts/page-views.html ; endpoint list incl. "Get number of page views for a page": https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html
2. Meta-Wiki, Research:Unique devices (devices counted as a proxy for users, per project): https://meta.wikimedia.org/wiki/Research:Unique_Devices
3. Wikimedia Analytics API, Page metrics examples ("Number of edits": daily edits to one article, `user` = registered non-bot editors): https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/examples/page-metrics.html ; endpoint list incl. "Get number of edits to a page": https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/edits.html
4. GDELT Project blog, "GDELT DOC 2.0 API debuts": https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
5. Bluesky API docs, `app.bsky.feed.searchPosts` (endpoint page; field text is rendered by script, so see [21]): https://docs.bsky.app/docs/api/app-bsky-feed-search-posts
6. HN Search API (Algolia): https://hn.algolia.com/api
7. Mastodon docs, Tag entity (`history[].uses` and `history[].accounts` per day): https://docs.joinmastodon.org/entities/Tag/
8. Common Crawl blog, "News Dataset Available": https://commoncrawl.org/blog/news-dataset-available
9. YouTube Data API, Videos resource (`statistics.viewCount`, `likeCount`, `commentCount`): https://developers.google.com/youtube/v3/docs/videos
10. Google Trends Help, "FAQ about Google Trends data" (normalised, scaled 0–100): https://support.google.com/trends/answer/4365533?hl=en
11. Elsevier, PlumX Metrics (five categories: Citations, Usage, Captures, Mentions, Social Media): https://www.elsevier.com/insights/metrics/plumx
12. OECD/EC-JRC (2008), Handbook on Constructing Composite Indicators: Methodology and User Guide. Full text (JRC PDF, quotes checked on pp. 31–32 and section 6): https://knowledge-for-policy.ec.europa.eu/sites/default/files/jrc47008_handbook_final.pdf (OECD publication ISBN 978-92-64-04345-9; the OECD landing page blocks scripted access, so the JRC full text is the cited copy)
13. EC-JRC COIN, Step 5 "Weighting" training slides (equal weights the most common scheme; statistical and participatory alternatives): https://knowledge4policy.ec.europa.eu/sites/default/files/COIN_step_05_Kovacic_va.pdf
14. UNDP, Human Development Report 2020 Technical Notes (HDI = geometric mean of three dimension indices; education = mean of two indicators): https://hdr.undp.org/sites/default/files/data/2020/hdr2020_technical_notes.pdf
15. Dawes, R. M. (1979), "The Robust Beauty of Improper Linear Models in Decision Making", American Psychologist 34(7): https://www.cmu.edu/dietrich/sds/docs/dawes/the-robust-beauty-of-improper-linear-models-in-decision-making.pdf
16. Douceur, J. R. (2002), "The Sybil Attack", IPTPS (full-text PDF; quote is from the abstract, checked 2026-11-07): https://www.freehaven.net/anonbib/cache/sybil.pdf ; publisher page: https://link.springer.com/chapter/10.1007/3-540-45748-8_24
17. Center for Open Science, "Choosing the Right Preregistration Template" (definition of preregistration): https://www.cos.io/blog/choosing-preregistration-template-guide-for-researchers
18. Wikipedia, "Goodhart's law" (the quoted wording is Strathern's generalisation, as the article explains): https://en.wikipedia.org/wiki/Goodhart%27s_law
19. West, R. (2020), "Calibration of Google Trends Time Series" (G-TAB; values "normalized to the range from 0 to 100 and rounded to integer precision"): https://arxiv.org/abs/2007.13861
20. Google News Initiative, "Basics of Google Trends" (values "do not represent absolute search volume … indexed on a scale from 1-100"): https://newsinitiative.withgoogle.com/resources/trainings/basics-of-google-trends
21. Bluesky atproto lexicon `packages/api/lexicons/app/bsky/feed/searchPosts.json` (output requires `posts`; optional `hitsTotal`, described as "Count of search hits. Optional, may be rounded/truncated, and may not be possible to paginate through all hits."; re-checked 2026-11-07, HTTP 200): https://github.com/bluesky-social/atproto/blob/main/packages/api/lexicons/app/bsky/feed/searchPosts.json

Internal references (not URLs): METHOD.md (Definition, Steps 1–5, Known limits, Sources table);
redteam/REPORT.md (R2-1, R2-2, attacks 2 and 8); research/v2/redteam-fixes/rt-split-floor.md and
rt-sybil.md; tests/acceptance/ (frozen contract, read only).
