# Popularity Index: Method

## Definition

Each day, each platform ranks the people it sees from least to most attention. Only the order matters, so extra fake views cannot push the top person any higher. If a person beats 90 of 100 people on a platform, they score about 0.9 there. A person a platform does not show scores 0 there. Each platform's numbers belong to one kind of attention, such as views or written mentions. Each kind counts equally; platforms of one kind split its share, so adding platforms never adds weight. A person's day score blends these shares. A month scores as the average of its days (absent days count zero). A country's ranking uses the same recipe on attention counted from that place.

## Details

Notation: an observation is `(person p, source s, day d, value v)`. Code: `popindex/index.py`.

### Step 1: cells

Values are summed per cell `(s, d, p)`. Non-finite or negative values are dropped (a broken or
malicious feed can't inject NaN or negative attention). A *cell* is one source on one day.

### Step 2: within-cell percentile (unit-free, saturating, small-cell shrinkage)

Inside cell `(s, d)` with `n` people, sort by value; person with (average, for ties) rank
`r ∈ {1..n}` (1 = least attention) gets

    q(s, d, p) = r / (n + 1)          (always strictly inside (0, 1))

* **Unit change** (views vs. thousands of views, or any strictly increasing re-expression such as
  log): ranks are unchanged, so `q` is unchanged, so every score is bit-for-bit identical.
* **Single-platform bot pump**: once the target is #1 on that platform, `q = n/(n+1)` and no
  amount of extra fake attention moves it further. A 1e3x and a 1e6x pump give the same score.
  On a platform with `n` people, a pump can raise one person's `q` by at most `1 - 1/(n+1)`.
* **Sock-puppet / tiny platform**: a 1-person cell gives exactly `1/2`; a 2-person cell gives
  `1/3, 2/3`; a 3-person cell `1/4, 1/2, 3/4`. A tiny platform cannot award extreme values, so it
  can't push anyone to the very top or bottom. (It is still one vote among the person's platforms;
  see "Known limits".)

#### Step 2 under W1: percentile against the fixed reference pool (LIVE)

Owner decision [decisions/w1-universe.md](decisions/w1-universe.md) (comparability C, pool rule
A, quarterly); N, K and stratification locked in [decisions/w1-pool.md](decisions/w1-pool.md)
(delegated decision, owner standing rule 2026-11-09). On sources admitted by the kind registry, a
cell `(s, d)` that holds at least one member of the reference pool in force on day `d` ranks
everyone against the pool members only:

    q(s, d, p) = (L + E/2 + 1/2) / (n + 1)

where `n` = pool members `s` reports on `d`, `L` = how many of them are below `p`'s value and `E` =
how many equal it. For a pool member this is exactly `r / (n + 1)` inside the pool, so every
property above (unit-free, saturating, ties averaged, strictly inside (0, 1)) is kept. A person
outside the pool lands between the pool members around them and **moves nobody else's `q`**, so
newcomers and spam entrants in the open universe cannot shift anyone.

* **Pool:** top 500 people per source over the previous calendar quarter ∪ a 500-person sample
  stratified by region × field (equal allocation, order inside a stratum = sha256(version | QID)).
  Versioned files `data/v2/universe/pool/<YYYY-Qn>.csv`; a day uses its quarter's version (or the
  latest earlier one). `python -m popindex update` refreshes it on the first run of a quarter and
  rescores, with no human step. The committed 2025-Q1 version is bootstrapped from 2025-Q1 itself.
* **Fallback:** a cell with no pool member (no reference yet), and any unregistered (synthetic)
  source, keeps `r / (n + 1)` inside the cell.
* **Effect on committed data:** none. All 210 committed people are members of every quarter's
  pool, so scores, the top-20 and `validate` (yougov_spearman 0.598, event_recall 0.878) are
  bit-identical; the pool only changes how joiners are scored ([logbook/b-g1-pool.md](logbook/b-g1-pool.md)).
* **Disclosed gap:** the committed historical versions hold only the top-500 half (no rule-D
  snapshot was available to draw the sample); the live update draws it at the next refresh.

### Step 3 (v1): source weights (agreement / redundancy) (synthetic worlds only)

*No longer the live rule. W4 ("Step 3 under W4" below) is the live rule for every day that has at
least one registry-admitted source. This v1 rule applies only to days with no registry-admitted
source, i.e. synthetic test worlds whose source names are neither live plugins nor registry rows.*

On day `d`, every source `s` gets a weight `w_s = A_s · V_s` (agreement times share of a vote), refined for 4 rounds because each
source is compared with a consensus built from the current weights (start: all 1). Let `q_s` be the
source's percentiles over all people of the day (0 where it doesn't report the person).

* **Agreement** `A_s = max(0, Spearman(q_s, consensus of the other sources))`, the others weighted
  `w_t · (1 − sim(s, t))` so a source's own copies can't vouch for it (red team attack 8: three exact
  mirrors of GDELT used to vouch for each other and lifted GDELT's total weight), computed over the
  people `s` reports that at least one other source also reports (`A_s = 0` if fewer than 3).
  *Sock puppets*: a platform whose people exist nowhere else corroborates nothing and gets
  `A = 0`; one that lists real people in an order unlike everyone else's (e.g. inverted to bury
  rivals) has negative correlation and gets `A = 0`. Spearman (ranks) rather than Pearson so one
  wildly pumped person changes `A` by one place's worth only. If no source agrees with any other
  (e.g. two platforms, two people), all get `A = 1`.
* **Similarity** `sim(s, t) = max(sim_day, sim_move)`, with `sim = 1` for identical percentile maps.
  `sim_day = max(0, Pearson(q_s − c, q_t − c))` over the people both report, `c` = weighted
  consensus: pieces of a platform split with fresh daily noise deviate from `c` in lockstep.
  `sim_move` covers splits whose pieces differ *persistently* person by person (per-language
  editions, regional shards), which look independent on any single day. A source's *move* for `p`
  on day `d` is `q(s, d, p) − q(s, d−1, p)`; over the trailing 30 days `[d−29, d]`,
  `sim_move = max(0, (R² − 0.1) / 0.9)`, `R²` = squared positive Pearson correlation of the two
  sources' moves. Pieces of one platform inherit the same daily ups and downs (`R² ≈ 0.6` for
  Wikipedia split into editions). Independent real platforms share few moves through common events
  (max `R² = 0.084` among the four v1 platforms), hence the 0.1 floor, so they stay at `sim_move = 0`.
* **Share of a vote** `V = max(0, (C + 0.05·I)⁻¹ 1)` (GLS weights of correlated estimators), with
  `C` the `sim` matrix (1 on the diagonal) after merging exact copies into one entry whose vote they
  share equally. `k` pieces with mutual similarity `ρ` get `k / (1 + (k−1)ρ)` votes in total. Unlike
  `1 + Σ sim`, resembling a group of `k` mirrors costs an honest source no more than resembling one.
  Agreement is settled before residuals are compared (the first round treats only exact copies as
  redundant), so an outlier's pattern is discounted before it can make honest sources look alike.

### Step 3 under W4: equal share per kind, split per operator (LIVE)

**W4 status: live.** Owner decision [decisions/w4-weights.md](decisions/w4-weights.md) (Q3 B, Q4 a, Q5 a,
Q6) is implemented in `popindex/w4weights.py` and selected by `popindex.index.WEIGHTING = "w4"`. It is
wired through `daily_scores`, so `period_score`, month changes, the daily update, queries and checks all
use it. The v1 agreement/GLS rule above survives only for days with no registry-admitted source
(synthetic test worlds). Under W4 (+ G-3) the offline YouGov Spearman is 0.5917, under the frozen 0.6 bar;
the owner accepted this on 2026-11-08 ("1 a") and confirmed on 2026-11-14 ("yes 1a confirmed",
[decisions/w4-yougov.md](decisions/w4-yougov.md)). On each day under W4:

* Each source's kind and operator come from the human-reviewed registry `data/v2/sources.toml`
  (exact source name only; a suffixed name does not inherit an admitted platform's slot). A source
  never admitted to the registry gets no weight; a day with no admitted source at all (synthetic
  test worlds) keeps the v1 weights. Within a kind, weight splits equally per declared operator.
* Inside a kind, the sources of one operator form one unit; sources with identical percentiles
  (exact copies) are merged into one unit first, whatever operator they declare. Inside a unit,
  counts of people are used over counts of actions when both exist. Before the day blend, a
  multi-source operator contributes one rank signal from its sources' percentiles: a trimmed mean
  that drops the lowest and highest n // 3 and averages the rest (two sources: their mean)
  ([decisions/rt-split-floor-gain.md](decisions/rt-split-floor-gain.md)), so splitting one platform
  into noisy pieces cannot steer the score by averaging independent ranks. Today's live registry
  has one source per operator, so this step does not change committed scores.
* Each populated kind gets one equal share, split equally per unit, then equally per source of the
  unit. A kind reported by a single operator gets half a share until a second operator is admitted
  ([decisions/w4-single-operator-kind.md](decisions/w4-single-operator-kind.md)): otherwise one
  platform holds 1/3 of today's index and a one-platform pump lifts a rank-80 person to rank 10.
* No agreement factor, co-movement floor or GLS solve: weights never depend on the data except for
  exact-copy detection, so adding sources under one operator, or copies under a new operator, never
  raises a kind's weight, and no kind exceeds its equal share.

**Definition.** The Definition above uses the owner-approved draft (a) (Q7 a,
research/v2/w4-weights.md), quoted verbatim, in place of v1's sentences on agreement and shares of
the vote.

* **Arbitrage bounds under W4.** With `K` populated kinds, a kind holds at most `1/K` of a day's
  weight and one operator at most its kind's share (`1/(2K)` if it is the kind's lone operator);
  a 1e6x pump on one platform therefore moves `D` by at most that share. `k` Sybil sources under one
  operator split that operator's slot (gain 0 for any `k`, `tests/test_w4weights.py`), and exact
  copies under a fresh operator are merged into the copied unit.

### Step 4: daily score

    D(p, d) = Σ_s w_s · q(s, d, p) / Σ_s w_s      over every source s of day d (q = 0 if p is absent)

* **Missing from a platform counts as 0 there.** Not being on a platform is the least attention it
  can show, so deleting yourself from a weak platform can never raise your score (red team attack d:
  under the old "average only where present" rule, #25 rose to #17 by keeping only their best
  platform). A person missing from a platform is still scored, just lower.
* **Pump can't reach the top**: one platform holds about `1/m` of the weight, so it moves `D` by at
  most about `1/m` (under W4: at most its kind's share). A median person pumped to the top of one of four platforms stays mid-table.
* **Responsiveness**: the mean moves whenever any one platform's rank moves, so a real 50x gain on
  one platform that lifts someone's rank there always raises their score.
* **New platforms**: nothing in this computation knows any platform's name or scale. A source
  invented in 2031 is just another cell family, given weight only once admitted to the registry, where it
  shares its kind's equal slot (W4).

### Step 5: period score (monthly, or any window)

    P(p, [a, b]) = Σ_{d=a..b} D(p, d) / (b − a + 1)     with D(p, d) = 0 on days p appears nowhere

`period_score` is literally the sum of `daily_scores` over the window divided by the number of
calendar days (a day's score depends only on data from its own trailing 30 days, which
`period_score` takes along, so the same day scores the same in any query window), so **monthly-from-daily equals monthly-direct** exactly (same ranking), not just
approximately. Days on which a person appears on no platform count as zero: being invisible
everywhere is the lowest possible attention, and it stops someone from scoring a high average
from a single good day. Everyone with at least one observation in the window is returned.

### Ranking

`rank(scores)` sorts by score descending, ties (and NaN, placed last) broken by `person_id`
ascending, so output is fully deterministic.

### Why a percentile mean rather than log-shares

Log-share relative to the source's daily median is also unit-free, but it is unbounded above:
a 1e6x pump keeps adding `log(1e6)`. Capping it re-introduces a tuning constant. Ranks are
bounded by construction, need no constants, and are invariant to *any* monotone re-scaling of
a platform, not just multiplication.

### Known limits (see redteam/REPORT.md)

* **YouGov agreement under W4**: after G-3 (P on GDELT), offline YouGov Spearman is **0.5917**
  (169 people; was 0.598 under W4 before GDELT re-derivation; v1 weights gave 0.601), under the
  frozen v1 contract's 0.6 bar. The owner accepted a shortfall on 2026-11-08 ("1 a") and confirmed
  on 2026-11-14 ("yes 1a confirmed", [decisions/w4-yougov.md](decisions/w4-yougov.md)); the frozen
  test is not edited and the shortfall is accepted for release. P was not tuned toward it
  (`logbook/b-g3-gdelt.md`). A three-day all-platform month-end pump gains +0.0608 for the live
  index-130 person, inside the design bound 3/30 ([decisions/w4-redteam-repins.md](decisions/w4-redteam-repins.md)).
  After GDELT P, index 130 is a different person (month_change #42 rather than #181; the gain and
  the month_change spread are unchanged). Pump-D + withhold now targets the median person by
  baseline month_change and keeps rank ≥ 20 (measured #45), with a bottom-half sweep that supports
  that floor. The three-day path asserts rank ≥ 20 and A3 (not top 10) on the hardest person of the
  bottom quartile by month_change (measured #59), a band the attack leaves entirely out of the top 20
  (best #27); mid-table alone is not used there (neighbours reach #11). The index-130 person keeps
  every gain bound (measured #8). Measured over every bottom-half person: a pump on D plus
  withholding on the baseline day never reaches the top 20, and a three-day all-platform pump never
  reaches the top 10.
  **Disclosed limit:** the three-day pump can lift 11 of the 105 bottom-half people to #11–#19,
  because option B lets a day be worth up to (1 − that day's score)/30, so people with low daily
  scores have the most headroom. Fixing that would change option B, so it is not done
  ([decisions/month-end-floor.md](decisions/month-end-floor.md), delegated; all tests pass).

* **W7/W8 checks under the live method (G-8, measured 2026-11-14).** Re-ran the pre-registered
  W7 checks and the W8 bias audit with W4 weights + W3 Wikipedia redirect views + W1 reference-pool
  Step 2 live. Thresholds unchanged (`research/v2/W7-preregistration.md`). Per
  [decisions/v2-done.md](decisions/v2-done.md), each FAIL is a **finding**, not a release blocker;
  nothing was tuned to pass. Reports: `research/v2/results/{lopo,surveys,stability,events}.md`,
  `reports/bias-audit.md`. Logbook: `logbook/b-g8-rerun.md`.
  - **LOPO (M1): FAIL** — mean ρ **0.610** (clears 0.60) over 88/88 cells, but **hackernews** mean
    **0.435** &lt; 0.50 floor (`research/v2/results/lopo.md`). Unchanged vs the prior W4 render.
  - **Event recall (M2): PASS (recorded)** — expanded-file recall **0.92** (184/200) stands; not
    re-measured (`decisions/w7-events.md`). Frozen v1 `validate` event recall under the live method
    is **0.878** (36/41 on `events.csv`).
  - **YouGov UK (M3): FAIL** — ρ **0.588** over n = 149 (bar ≥ 0.60). Was 0.590 before W4/W3.
  - **Pantheon HPI (M4): FAIL** — ρ **0.367** over n = 208 (bar ≥ 0.50). Was 0.365 before W4/W3.
  - **Stability (M5): FAIL** — S1 median |Δrank| **10.0** (bar ≤ 5; was 9.0); S2 unexplained jump
    rate **0.236** (33 082/140 280; bar ≤ 0.02; was 0.205). Still uses the 41-row v1 events file.
  - **Bias audit (W8): informational** — top-100 TV(region) ≈ **0.663** (US 36%, Anglo 67%); mean
    pairwise platform gap Pearson ≈ **0.990**. No pass bar; gaps are not score inputs
    ([decisions/w8-bias.md](decisions/w8-bias.md)).

* **Sybil majority**: an attacker who controls many sources that share a fake population, order it
  differently from one another, and all put their client first can still outvote the real
  platforms partly (10 such sources: median person #25 to #9, v1 weights. Under W4 such
  sources get no weight unless admitted, and admitted ones under one operator share one slot). No source-agnostic statistic can
  tell "many independent platforms" from "many fabricated independent-looking platforms"; source
  admission (public, verifiable feeds) is the real defense.
* **Noisy splits**: pieces of a split carrying large *independent* daily noise share fewer moves
  and count partly as independent evidence. The attacker pays for it with noisier pieces; on real
  Wikipedia a 10-way edition split moves the ranking less (tau 0.92) than just distorting Wikipedia
  by one edition's shares (tau 0.85). Co-movement needs history: during the first days of a
  source's data, only same-day similarity protects against splits.
* **Partial copies**: a source that copies the real consensus order and lies only about its
  client agrees with everyone, so it earns a full vote; the lie is bounded like a single-platform
  pump (rank-capped, about `1/m` of the score).
* **Absent = 0** penalizes people a platform cannot measure for technical reasons (e.g. no
  article yet). Sources should report people they track with value 0 rather than drop them.
* Ranks discard magnitude: the gap between #1 and #2 on a platform counts the same as between
  #50 and #51. This is the price of being unit-free and saturating.

## Sources

**Daily fetch (since 2026-12-01).** New days come from each source's own daily output where one exists: the Wikimedia pageview-complete dump, the GDELT GKG daily file, every Hacker News item of the day, and Common Crawl News WARC files. Each is read once and everyone is counted in one pass, so the cost of a day does not depend on how many people are ranked. Bluesky still uses one search per person per day, the recipe its committed history was built with. The definitions of the values are unchanged; parity checks against the committed data and each platform's API, the per-source budgets, and the one known difference (Wikimedia revised 2026-10-15 after the snapshot was pulled) are in [docs/daily-update.md](docs/daily-update.md#daily-fetch-routes-and-budgets).

**What can be checked, per source (evidence since 2026-12-01).** Every live day's counts are committed with the evidence they were counted from, in `data/v2/evidence/<source>/<YYYY-MM>/<day>.json`, linked by sha256 from `data/v2/manifest/<source>.json` (`raw`); a file is never rewritten, and a later different version is added beside it. What that evidence lets an outsider check differs by source, and we state it plainly:

| Source | Evidence committed | How far it can be checked |
|---|---|---|
| `wikipedia` | URL, size and sha256 of the Wikimedia dump file read | Fully: the dump is public and permanent; download it, compare the sha256, recount |
| `gdelt` | URL, size and sha256 of the GDELT day file read | Fully, the same way |
| `ccnews` | URLs of the Common Crawl WARC files read (size and sha256 for files read since 2026-12-01) | Fully: the files are public and permanent; rescan them |
| `hackernews` | The id of every item counted, per person | Fully: each item is public at `news.ycombinator.com/item?id=…` |
| `mastodon` | The count mastodon.social reported per hashtag | Only while the day is in the tag's ~7-day history; after that our saved copy is the only record |
| `bluesky` | Nothing beyond the count | **Not independently checkable.** The value is the number of posts Bluesky's search reports for the name; Bluesky does not give a list of those posts that anyone could recount, so the figure rests on Bluesky's word. It carries 2/15 (about 13%) of a day's weight when all six sources report, and 1/4 on days before November 2026, when four did. Whether to replace this route or drop Bluesky is an open owner decision |

Live days fetched before evidence was recorded have it only where the local cache that produced them still reproduced the committed values exactly (`scripts/backfill_evidence.py`); the rest of 2026-11 has none. Days up to 2026-10-31 come from the committed per-person snapshots, not from evidence files.

Each source is one plugin module in `popindex/sources/` (auto-registered; the scoring above never
names a platform). Every plugin uses one uniform rule for everyone and stores counts only.

| Source | Route | Terms | Coverage |
|---|---|---|---|
| `wikipedia` | Wikimedia pageviews API (`scripts/refresh_wikipedia.py`); value = main-article views + views of redirects that pass the W3 uniqueness rule C2 (`scripts/refresh_wikipedia_redirects.py`, see "W3 name matching") | https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use | 2025-01-01..2026-10-31 |
| `gdelt` | GDELT DOC 2.0 API (`scripts/refresh_gdelt.py`) | https://www.gdeltproject.org/about.html#termsofuse | 2025-01-01..2026-10-31 |
| `hackernews` | Algolia HN search API (`scripts/refresh_hackernews.py`) | https://hn.algolia.com/api | 2025-01-01..2026-10-31 |
| `bluesky` | `app.bsky.feed.searchPosts` (`scripts/refresh_bluesky.py`) | https://bsky.social/about/support/tos | 2025-01-01..2026-10-31 |
| `mastodon` | `GET https://mastodon.social/api/v1/tags/{hashtag}`, keyless; value = distinct `accounts` per UTC day; hashtag = name, NFC, case-folded, letters and digits only (`popindex/sources/mastodon.py`, `scripts/refresh_mastodon.py`) | https://mastodon.social/terms (text at https://mastodon.social/api/v1/instance/terms_of_service) | fediverse users seen by mastodon.social. No backfill: the API keeps ~7 days, so the series starts 2026-11-01 and grows only through the daily update. Nothing inside the v1 window |
| `ccnews` | Common Crawl News WARC files listed in `https://data.commoncrawl.org/crawl-data/CC-NEWS/{YYYY}/{MM}/warc.paths.gz`, keyless, streamed (never stored); value = distinct article URLs per UTC day (by `WARC-Date`) among HTTP-200 HTML responses whose page contains the full name as a whole phrase (name NFC, lower-cased; same "quoted full name" rule as `gdelt`) (`popindex/sources/ccnews.py`, `scripts/refresh_ccnews.py`) | https://commoncrawl.org/terms-of-use (effective 2024-03-07) | news sites crawled by Common Crawl, all languages. Backfill possible to 2016, but each day costs ~13 GB of download, so the committed snapshot holds one complete day, 2026-11-05 (13 WARC files; per-file summaries live in the local `data/raw/ccnews/` cache, with a recorded copy under `tests/fixtures/raw/ccnews/` and sha256 index in `data/v2/raw-cache-manifest.jsonl.gz`); later days come from the daily update. Nothing inside the v1 window |

Key-gated search-intent panels (W2 B2; `opt_in=True`, `scored=False` until W4). Not in the default `update` set or the scored set. Credentials from env only; see `docs/daily-update.md`.

| Source | Route | Terms / docs | Coverage |
|---|---|---|---|
| `naver` | `POST https://openapi.naver.com/v1/datalab/search` (`POPINDEX_NAVER_CLIENT_ID` / `POPINDEX_NAVER_CLIENT_SECRET`); value = relative search `ratio` per day; keyword = full name NFC (`popindex/sources/naver.py`) | https://developers.naver.com/docs/serviceapi/datalab/search/search.md ; https://developers.naver.com/products/terms/ | Korea search intent. Relative per request (W4 anchoring open). No committed snapshot until keys are supplied |
| `yandex` | `POST https://api.wordstat.yandex.net/v1/dynamics` (`POPINDEX_YANDEX_OAUTH_TOKEN`); value = absolute query `count` per day; phrase = full name NFC (`popindex/sources/yandex.py`) | https://yandex.com/support2/wordstat/en/content/api-structure ; https://yandex.ru/support2/wordstat/en/content/api-wordstat | Russia search intent. Daily history ~60 days. No committed snapshot until the token is supplied |

Located sources (W6 location lens only; discovered by `popindex.geo.geo_registry()`, never by the v1 `registry()`):

| Source | Route | Terms | Coverage |
|---|---|---|---|
| `wikipedia_geo` | Wikimedia DP per-country pageviews TSV (`scripts/refresh_wikipedia_geo.py`); value = Σ `gbc` for QID×ISO country×day | https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html (CC0 dumps) | Reader country; 16 not-published countries absent. Committed: 2026-09-15..2026-09-17 |
| `gdelt_geo` | GDELT DOC `timelinesourcecountry` (`scripts/refresh_gdelt_geo.py`); press attention by outlet country | https://www.gdeltproject.org/about.html#termsofuse | Filled when the DOC API is reachable; header-only snapshot until then |

Country/region gates and labels (owner decision `decisions/W6-geo-fixes.md`, "Q1 a, Q2 a, Q3 c"; global index unaffected): not-published countries are dropped from any region (`RU,FR` = `FR`); a region with no Wikimedia reader rows in the window is refused as "press only" (presence-based, no threshold); each published country rank carries `n_people` and a DP-noise rank interval `rank_lo`..`rank_hi` (central 95% over 50 seeded re-draws of Gaussian noise at Wikimedia's 95% half-width for the country's risk tier). `gdelt_geo` still counts articles (press-geo hardening deferred, Q3 c).

### W3 name matching (owner decision `decisions/w3-names.md`)

Owner answer, verbatim: "Q1 P (precision-first), Q2 0.7, Q3 yes, Q4 yes." Only what that answer
allows is built; the approved policy is reachable from code only through `popindex/names/policy.py`
(policy P; policies R and B and any model-based linker L stay research-only in `popindex/resolve.py`,
whose pinned parameters `parameters_sha256` are unchanged).

**Policy P is live on every name-queried source** (Wikipedia redirects, GDELT, CC-News, Mastodon,
Hacker News, Bluesky). Some *committed historical* person-days still hold v1 counts where the
cache has no document text to re-attribute (listed below); live and refresh paths use P. Sample-
and-scale estimates (Bluesky and large HN days): when fewer than `hitsTotal` documents are read,
the stored count is `round(hitsTotal * passing / sampled)` and the raw day record is marked
`estimate=true` (`decisions/w3-context-sources.md`).

* **Wikipedia redirect pageviews (Q3, changes scores).** A Wikipedia redirect's daily views count for
  a person only if the redirect title passes P's uniqueness rule C2: in the committed alias table
  (`data/v2/aliases.csv.gz`) its folded title maps to exactly one QID (that person), is not an enwiki
  disambiguation title, and its global label-collision count, where known, is at most 1. Redirects
  that fail C2 never count. The redirect list is the alias table's `kind=redirect` rows (main
  namespace, no section fragment, the same top-10 language editions as v1). Views come from the same
  pageviews endpoint and window as v1, one request per redirect. The `wikipedia` value is
  main-article views + these redirect views per person and day; the redirect part is kept separately
  in `data/snapshots/wikipedia_redirects.csv.gz` (local raw cache `data/raw/wikipedia/redirects/`,
  gitignored; offline tests use `tests/fixtures/raw/wikipedia/redirects/`), so
  v1's main-article views = `wikipedia.csv.gz` minus that file. Score impact (Spearman, top-50 rank
  changes): `research/v2/results/w3-impact.md`. Tests: `tests/v2/test_w3_policy.py`.
  Known limit: C2 is a title rule, so a unique redirect that names a product, song or relative
  (e.g. "Taylor (fragrance)", "Andrea Finlay" for Taylor Swift) still counts; it cannot be retuned
  without a new sealed evaluation (decision, "does not allow" 4). Its size is in the impact report.
  `wikipedia_geo` (per-country views) is unchanged: main articles only.
* **P on GDELT (Q1, changes scores since b-g3-gdelt).** The `gdelt` snapshot is re-derived from the
  GDELT 1.0 daily GKG files with P (`scripts/refresh_gdelt.py`, `popindex/sources/gdelt_gkg.py`): an
  alias from the committed alias table must equal a **whole entry** of the row's folded PERSONS list
  (no substring match, so "lisa murkowski" never counts for Lisa); `popindex/names/policy.py::
  attribute_document` then counts a unique alias (C2) directly and an ambiguous alias only when exactly
  one candidate's fixed context term (C3) is in the same row's PERSONS + ORGANIZATIONS; each row counts
  once per person, value = sum of NUMARTS. Field choices: `decisions/w3-context-gdelt.md` (delegated).
  This closes red-team R2-8 a. Expected cost, by P's design: people whose name fails C2 ("Drake",
  "Lisa", "Ed Sheeran", ...) keep only rows whose name lists carry one of their context terms.
  Before/after numbers: `logbook/b-g3-gdelt.md`. All committed GDELT days are under P.
* **P on CC-News, Mastodon, Hacker News, Bluesky (Q1, b-g3-text-sources).** Same
  `popindex/names/policy.py` entry point; field/sample choices in
  `decisions/w3-context-sources.md` (delegated). Fixed N = 100, Bluesky `sort=latest`, CC-News
  match+context = `<article>`/`<main>` inner HTML only when present, else ±500 characters around
  each alias span, Mastodon route (a), sample-and-scale as above. **Which days are under P vs v1
  (honest):**
  * **Mastodon** — all committed days (2026-11-01..2026-11-06, outside the v1 window) are under P
    route (a): one-word ambiguous hashtags are 0; multi-word / unique one-word keep `accounts` when
    the folded name or folded hashtag passes C2. Re-derived from the same raw tag payloads (no text).
  * **Hacker News** — refresh/live path applies P (page hits + `title`/`story_text`/`comment_text`,
    or first-100 sample scaled and marked `estimate`). **Unique-name** person-days in the committed
    snapshot agree with P without text and stay. **Ambiguous-name** person-days in the committed
    snapshot (2025-01-01..2026-10-31) remain **v1** until those months are re-fetched with hit text;
    counts are not invented. Ambiguous people.csv names today: Snoop Dogg, Drake, Ed Sheeran,
    Burna Boy, Jung Kook, Avicii, Lisa, Emma Watson, Prince Harry, Steve Jobs, Leo XIV,
    J. K. Rowling, IShowSpeed.
  * **Bluesky** — unique-name committed days stay (P-agree on `hitsTotal`). Ambiguous-name committed
    days remain **v1** (no post text in cache). Live refresh uses the N=100 `sort=latest` sample,
    scaled and marked `estimate` when sampled < hitsTotal.
  * **CC-News** — committed day 2026-11-05 stays **v1** (summaries store URL hashes, not page text;
    re-download is ~13 GB/day). Live `fetch_latest` days after the snapshot use P on stripped HTML.
  * `gdelt_geo` (W6) still uses the v1 PERSONS substring rule (follow-up; not a name-queried
    score source for the global index).
* **Recall floor 0.7 (Q2); escalation declined.** P's relative recall on people with shared names must
  be at least 0.7 on a sealed test split; below it, an entity-linking model (L) may be researched and
  evaluated, not used for scores without a new owner approval. **Disclosed finding:** on the current
  unsealed sample, relative recall (every QID-labelled mention, including other people who share the
  name) is **0.50** [0.41, 0.59] (52/104), below the 0.7 floor
  (`research/v2/results/w3-resolver-eval.md`). Delegated decision
  [`decisions/w3-escalation.md`](decisions/w3-escalation.md) (owner standing rule 2026-11-09): **do not
  escalate to L; policy P stays.** Reasons recorded there: of the 104 QID-labelled ambiguous mentions,
  39 are other people who share the name (no index matcher should credit them), so that denominator
  caps any option at 65/104 = 0.625; on the 65 real mentions of index people, P's recall is **0.80**
  [0.687, 0.879] (`recall_index`); an L-style proxy lowered that figure to 0.615, so L does not fix
  the floor. Re-test on a sealed split still owed; if `recall_index` there is below 0.70, the question
  reopens. The floor is not used by any scoring code. Evidence:
  `research/v2/results/w3-escalation-eval.md`.
* **Labelling (Q4).** Unchanged: protocol B (`decisions/w3-labelling.md`).

## Validation

### Event spikes

An event on day `d` for person `p` counts as detected ("spike") when the highest daily score in
`[d−3, d+3]` exceeds `p`'s median daily score over the 30 days before that window (`[d−33, d−4]`,
clipped to the reference window) by more than 0.03. Days with no score count as 0, exactly as
`period_score` treats days a person appears nowhere. A flat series (max equals median) always
fails, as does any event week whose scores stay within 0.03 of the trailing median. The 0.03
margin is about one typical day-to-day move of a daily score (measured median 0.036 on the v1
snapshots), so the test asks whether the event week moves the person by more than ordinary daily
jitter. Code: `popindex/validate.py::is_spike`; `run()` reports the fraction detected as
`event_recall` over `data/reference/events.csv`. Measured on v1: 35 of 41 events detected (recall
0.854). For calibration, about 0.71 of random person-weeks also clear the bar, because daily scores
are noisy on bursty sources — the test is weak in absolute terms, though it fails flat series and
sub-margin wiggles by construction. Smoothing bursty counts to cut daily-score noise is future work.

### CLI trends (`python -m popindex rank`)

Each row reports the daily score on the latest committed day `D`, plus `day_change = score(D) −
score(D−1)` and `month_change = period_score(D−29…D) − period_score(D−59…D−30)` (option B;
`decisions/redteam-fixes.md`), with a missing day counting as 0 inside each window mean. Rows
are sorted by score descending. `D` is the maximum observation date across the registry snapshots.
The same helper (`popindex.index.month_changes`) feeds the updater's `latest.json` and the
research-query trend rows. Code: `popindex/__main__.py::rank_rows`,
`popindex/queries.py::day_trend_rows`.

The daily updater's headline (`data/scores/latest.json`) is stricter than offline `rank`: it
publishes only the latest day every active scored source that covers that day has already
delivered (stored data, or an explicit `missing` marker whose 30-day retry window has closed),
so a published headline does not move later because a slow platform arrived
([`decisions/w5-update.md`](decisions/w5-update.md) Q4 (a)). `history.csv.gz` still holds every
scored day. Code: `popindex/update.py::_latest_payload`.

### Shared-bias audit (`python -m popindex audit-bias`)

A **read-only** diagnostic (ROADMAP W8; recipe in `research/v2/W8-bias.md`). It never changes
scores and never feeds reference tables into `period_score`. From committed snapshots plus
frozen reference files under `data/reference/` it reports:

* **M1** — composition of the eligible universe and top-100 / top-1000 by field, gender, country,
  UN region, Pantheon occupation, and language footprint, versus UN World Population Prospects
  country/region shares (**R1**) and Pantheon 2025 gender/occupation shares (**R2**): absolute
  gaps, total variation distance, and population-normalised country presence.
* **M2** — leave-one-platform-out: Spearman of full vs leave-i ranks, top-100 pairwise order-flip
  fraction, and change in M1 gaps / Anglo / tech shares when each source is removed.
* **M3** — each platform's own top-100 (raw totals) gap vectors vs the same references; mean gap
  vector and pairwise Pearson/cosine of those vectors (high mean tilt + high correlation ⇒
  shared bias).
* **M4** — monthly series of TV(region), TV(gender), US / Anglo / male / tech+internet shares.

Gaps are **informational only** (no CI fail bar until an owner decision records one). Attribute
joins use `people.csv`, `wikidata_attributes.csv` (Wikidata P21 snapshot), `pantheon.csv`,
`un_m49_regions.csv`, `un_population_2023.csv`, and `pantheon_ref_shares.csv` — each file carries
a provenance comment and a sibling `*.meta.json`. Code: `popindex/audit_bias.py`; writes
`reports/bias-audit.md` (+ `.json`).
