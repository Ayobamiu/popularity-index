# Popularity Index v2: roadmap

v1 (tag `v1`) proved the method on 210 hand-picked people, 4 platforms and a frozen window. v2 fixes its known limits. **SPEC.md still holds**: the three criteria (simple, scalable, arbitrage-free) are non-negotiable, and the v1 contract (`tests/acceptance/`, `popindex/types.py`, tag `contract-v1`) stays frozen and must keep passing.

## Ground rules from the owner

- **The idea stays simple; the computation can be complex.** Every proposal must state its idea in a sentence or two a non-technical reader understands.
- **No human input in the daily index.** Nobody votes or clicks anything. The score comes only from what platforms record, which is people's attention expressed through their actions. Existing published surveys (YouGov, Pantheon...) may be used to *audit* it, never to compute it.
- **The owner decides method changes.** Proposals come first, then a `human` task asking the owner to choose, with options and a recommendation. Only work that depends on an answer waits for it; everything else continues. Never assume an answer.
- **The method is not settled.** The "head-to-head" framing (score = share of matchups won against other people, across platforms) was suggested but **not accepted**. "One vote per platform" was rejected by the owner.

## Workstreams

Each one lists: the problem, the owner's direction, the research needed, what can be built without a decision, and the decision gate.

### W1. Open universe: everyone has an equal chance to be #1
- **Problem:** the 210 people were picked by hand, so anyone not on the list can never appear.
- **Owner:** "everyone has equal chance to be #1 on the list if the world agrees that they are famous." The project must beat every incumbent on this.
- **Research:** mechanical entry rules that are the same for everyone and need no editor. For example:
  - anyone a platform itself surfaces (daily top-viewed Wikipedia articles that are humans, people GDELT extracts from news, trending lists);
  - every human in Wikidata with a Wikipedia article.
  For each rule, cover its size, cost, and how it can be gamed (spam entries to get in).
- **Also research:** how the score behaves when the universe grows, since a percentile depends on who else is in it. Options: rank, percentile against a fixed reference pool, or absolute counts.
- **Build without a decision:** a discovery prototype that lists candidate people per rule, with counts, as research data.
- **Decision gate:** the owner picks the entry rule, and how scores stay comparable as the universe changes.

### W2. More platforms
- **Research:** for every place people pay attention, cover access route, cost, terms of service, history depth, daily granularity, countries covered, and per-person feasibility. Places to cover include:
  - YouTube, Reddit, X, TikTok, Instagram, Facebook, Threads;
  - Google Trends, Spotify, Twitch, Mastodon;
  - news beyond GDELT;
  - non-Western platforms: Weibo, Baidu Index, Douyin, Bilibili, VK, Yandex, Naver, LINE.

  Rank them by value (new audiences and regions, independent of what we have) against cost.
- **Build without a decision:** free, keyless, ToS-compliant sources as plugins, one module each, with zero core changes.
- **Decision gate:** anything paid, needing an API key or account, or legally unclear is the owner's call.

### W3. Names: who a count actually belongs to
- **Problem:** v1 matches exact names, so "Lisa" matches every Lisa, and nicknames and other spellings are missed.
- **Owner:** normalize people's names "based on what different people refer to them as."
- **Research:** entity resolution with a canonical ID (Wikidata QID). Sources of aliases:
  - multilingual labels and aliases;
  - Wikipedia redirects;
  - platform handles in Wikidata (X, Instagram, YouTube, TikTok, Bluesky...);
  - transliterations.

  Also research how to handle ambiguous aliases: score how ambiguous each alias is, require context terms, or use entity-linking models. Measure precision and recall on a hand-labelled sample of real mentions.
- **Build without a decision:** an alias table per person with provenance, a resolver, and the labelled evaluation set.
- **Decision gate:** the owner approves the matching policy (the precision vs. recall trade-off) before it changes the scores.

### W4 + W11. Kinds of counts and their weights
- **Owner:** first identify the types of counts, give each type a weight, and calculate the score from the combination. "One vote per platform" is not the answer; type weights are the relevant idea.
- **Research:**
  - A taxonomy of attention signals: consumption (views, plays, searches), mentions (news, posts), engagement (likes, comments, shares), creation (edits, uploads about the person), and following (a stock, not a flow). Note which are counts of people and which are counts of actions.
  - Ways to set weights that can't be gamed or tuned to a benchmark: fixed by rule, equal per type, or derived from data by a pre-registered procedure.
  - How weights interact with copies of a platform. For example, if platforms within a type *share* that type's weight, adding a fake or copied platform cannot add weight.
  - How this replaces v1's "platforms that agree count more" step.
- **Decision gate:** the owner chooses the taxonomy and weighting scheme. That changes the Definition, which the owner also approves.

### W5. Freshness: a daily index
- **Build:** `python -m popindex update [--date D]`:
  - fetches the latest available day(s) from every source;
  - appends immutable dated snapshots;
  - recomputes;
  - is idempotent, resumable and offline-testable with recorded fixtures.

  Also handle per-source lag, late or backfilled data (red-team attack 9), and gaps.
- **Research:** a storage layout that scales to many people and platforms on a laptop. Raw caches stay out of git and are reproducible; compressed snapshots are partitioned by month. Note the repo is already 45 MB of git plus 348 MB of raw files.
- **No scheduler is installed on the owner's machine without asking.** Document how to schedule it.

### W6. Research queries: by date, period and location
- **Build:**
  - `rank --date D`, `--from A --to B`, `--month YYYY-MM`, `--person`;
  - history output, a person's daily series, and CSV/JSON export.
- **Location:** attribute counts to places, for example "N people paid attention to person A in country B on day D", so the index can be scored by date and location.
- **Research:** which sources provide location, for example:
  - Wikimedia's per-country pageview data published with differential privacy;
  - Wikipedia language editions;
  - GDELT's source country and locations;
  - Google Trends regions.

  Also how to score per country without breaking arbitrage-freeness.
- **Decision gate:** the v1 contract's `Observation` has no location field. Adding location needs a v2 contract (new frozen tests and types, alongside v1, never editing v1), and the owner approves it.

### W7. Stronger checks
- **Build, all automatic:**
  - *Leave-one-platform-out:* the index from the other platforms must predict the held-out platform's ranking.
  - *A larger pre-registered event set:* ≥150 events, every field including film and TV, ≥20 countries. Selection rules are fixed before looking at scores.
  - *More surveys:* YouGov UK as well as US.
  - *Agreement with long-run fame:* Pantheon HPI.
  - *Stability:* ranks shouldn't jump without events.

  Thresholds must be fixed before measuring.

### W8. Shared bias
- **Problem:** if every platform over-represents the same group (English-speaking, Western, tech), every check passes anyway.
- **Build:** a bias audit report showing the composition of the top 100/1000 by field, gender, region and language, compared with the reference distributions. Also show how much the ranking moves when each platform is removed. Track it over time.
- **Research:** how much adding non-Western and non-English platforms (W2) and location (W6) reduces the bias.

### W9 + W10. Red team, round 2
- **Untested attacks from v1:**
  - A swarm of fake sources that agree with each other, to earn weight.
  - A split into pieces with independent noise, tuned to stay just under the 0.1 co-movement floor.
  - A pump timed for the last day of a month to move `month_change`.
- **Attack every new piece:**
  - discovery spam to enter the universe (W1);
  - alias hijacking, where a name collision or a fake handle steals someone's counts (W3);
  - weight gaming (W4);
  - late-data and backfill games (W5);
  - geo spoofing (W6).
- **Prefer defenses with no tunable cutoff to aim at.** A fixed statistical threshold always has an edge an attacker can sit just under.
- Each attack gets a write-up in `redteam/REPORT.md` and a passing regression test in `tests/redteam/`.

## Laptop limits

Each attempt runs at most 60 minutes, so long fetches must be resumable from cache. Keep the total disk footprint modest (aim < 30 GB). Respect API rate limits and set a descriptive User-Agent. No file over 50 MB goes in git.
