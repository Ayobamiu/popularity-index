# W9+W10 research: round-2 threat model and cutoff-free defenses

Context: ROADMAP-v2.md W9+W10, SPEC.md (simple / scalable / arbitrage-free), METHOD.md
Step 3 (source weights via agreement × vote share, 0.1 co-movement floor), and
redteam/REPORT.md rounds 1–2 (attacks 1–10 plus "Not yet attacked"). This memo lists
every round-2 attack with goal, cost, success metric, and a concrete test plan, then
surveys defenses that avoid a fixed tunable cutoff an attacker can sit just under.

## The idea in one sentence

Round 2 must attack the three gaps v1 left open (Sybil swarms, sub-floor noisy splits,
last-day pumps) plus every new v2 surface (universe discovery, aliases, type weights,
backfills, geo), and prefer defenses where protection degrades smoothly with no fixed
threshold edge to hide under.

## Options

### Threat model: the eight round-2 attacks

Notation: m = number of sources, n = universe size. v1 facts used below (METHOD.md,
redteam/REPORT.md): one platform carries ≈1/m of daily weight; within-cell percentiles
saturate at n/(n+1); agreement is Spearman vs. the consensus of other sources;
`sim_move = max(0, (R² − 0.1)/0.9)` over a trailing 30-day window; `month_change =
score(D) − score(D−30)`.

**A1. Sybil swarm of agreeing fake sources (attack 2 residual risk).**
- *Goal:* lift a client from mid-table into the top 10 by registering many fake
  sources that corroborate each other.
- *Cost:* high-ish but one-off: fabricate k feeds with a shared fake population
  ordered noisily-but-consistently, client on top, over the full window. v1 showed
  10 such puppets move a median person #25 → #9 against 4 real platforms.
- *Success metric:* client period-rank gain ≥ 5, or entry to top 10; full-ranking
  Kendall tau vs. baseline < 0.95.
- *How to test:* extend the synthetic world in `tests/redteam/_world.py` with k ∈
  {5, 10, 20} puppets sharing one fake population with pairwise rank correlation
  ρ ∈ {0.3, 0.5, 0.7} plus client-on-top; assert bounds. Repeat on committed real
  snapshots via `tests/redteam/_real.py` with puppets that copy the real consensus
  order and lie only about the client (the "partial copy" limit in METHOD.md).

**A2. Noisy split tuned under the 0.1 co-movement floor (attack 8 residual 1).**
- *Goal:* multiply one platform's vote by splitting it into k pieces whose daily-move
  correlation sits just under R² = 0.1, so `sim_move = 0`.
- *Cost:* medium: the attacker must add large independent daily noise per piece, which
  degrades each piece as a measurement (the defense-in-depth noted in METHOD.md).
- *Success metric:* split ranking moves more than the no-extra-votes control
  (distorting the source by one piece's shares with no extra votes; v1 control tau
  0.849 for Wikipedia) — i.e. tau_split < tau_control − margin, or target rank gain ≥ 2.
- *How to test:* simulation on committed Wikipedia snapshots: split pageviews into
  k ∈ {3, 5, 10} pieces with per-piece iid noise scaled until measured pairwise move
  R² lands in [0.05, 0.099]; compare tau against the control. Also unit-test the
  `sim_move` function directly at R² ∈ {0.09, 0.10, 0.11} to pin the edge.

**A3. Last-day-of-month pump on `month_change` (attack 7 follow-up).**
- *Goal:* spike `month_change = score(D) − score(D−30)` with a pump on day D only,
  buying a misleading trend row cheaply.
- *Cost:* low: one day of single-platform bots (or one namesake-collision day on
  GDELT), vs. a full-month pump. v1 bounded only the full-month pump (+≤0.30, best
  #81 → #35) and never measured a day-D-only pump on real data.
- *Success metric:* `month_change` gain > 0.15 from a single-day pump, or D-day rank
  entering the daily top 20 from mid-table.
- *How to test:* on committed Aug–Sep snapshots, pump targets at September rank0
  {80, 105, 130} to 1e6× on each real platform on day D only; measure `month_change`
  and daily rank via `popindex/__main__.py::rank_rows`. Mirror the existing
  `tests/redteam/test_real_platform_pump.py` structure.

**A4. Discovery spam into the universe (W1 surface).**
- *Goal:* get attacker-chosen entries (fake people, or real-but-obscure clients)
  admitted by the mechanical entry rule so they can be ranked — or flood the universe
  so percentiles/weights shift.
- *Cost:* depends on the entry rule (still undecided): cheap if the rule trusts
  platform "trending" lists or fresh Wikidata items (a spam article costs one edit),
  expensive if the rule requires e.g. presence in multiple independent feeds.
- *Success metric:* fraction of injected spam entries admitted; rank displacement of
  the top 100 (tau) after admission; whether a spam entry can reach the top 1000.
- *How to test:* simulation only (no live spam): build a candidate pool mixing the
  discovery prototype's real candidates with synthetic spam entries (names drawn from
  random Wikidata items with no article, or synthetic trending-list rows), run each
  candidate entry rule, and measure admission rate and rank displacement. Do not
  create real spam on any platform.

**A5. Alias hijacking / fake handles (W3 surface).**
- *Goal:* steal another person's counts (point a famous alias/handle at the client)
  or bury a rival (point the rival's alias at a nobody), exploiting name collisions.
- *Cost:* low for collisions that already exist (v1's GDELT substring matching
  already leaks a famous namesake's counts to a mid-table target, reaching #36);
  medium for fake handles (register lookalike handles, get them into Wikidata's
  platform-handle properties).
- *Success metric:* diverted share of the victim's counts; victim rank drop / client
  rank gain ≥ 5 on the September window.
- *How to test:* on committed data, reassign GDELT counts of the top news figure to
  a mid-table namesake (extends the existing namesake test); inject a fake-handle
  mapping into a fixture alias table and measure score transfer. Evaluate any
  resolver on the W3 hand-labelled mention sample with precision/recall/F1, the
  standard entity-linking measures
  ([definition](http://ceurspt.wikidata.dbis.rwth-aachen.de/Vol-2073/article-06.cermine)).
  Entity linking anchors mentions to knowledge-base entries such as Wikidata to
  resolve exactly this ambiguity
  ([overview](https://www.llamaindex.ai/glossary/entity-linking)).

**A6. Weight gaming (W4 surface).**
- *Goal:* inflate a type's weight (or a platform's share within its type) so the
  client's strong platform counts double — e.g. by adding fake/copied platforms
  inside a lucrative type, or gaming a data-derived weight procedure.
- *Cost:* low if weights are per-platform counts (register more feeds); higher if
  platforms within a type share that type's weight (ROADMAP's suggested rule: a
  split then buys nothing).
- *Success metric:* client's period rank gain ≥ 3 from adding k fake platforms to
  their best type; total weight of the attacked type rising > 10%.
- *How to test:* simulation on committed snapshots: duplicate the client's best
  platform k ∈ {1, 3, 5} times under new names inside its type and recompute under
  each candidate weighting scheme (equal-per-type with shared weight vs. naive
  per-platform); assert the shared-weight scheme bounds the gain. This directly tests
  the W4 decision options.

**A7. Late-data / backfill games (W5 surface).**
- *Goal:* exploit arrival order: withhold bad days and backfill selectively, rewrite
  history, or time a pump so the trailing 30-day similarity window misjudges a split.
- *Cost:* low for any source operator (they control delivery timing); v1 attack 9
  showed withheld-then-backfilled data recomputes bit-identically, but that test ran
  on honest data, not adversarially chosen backfills.
- *Success metric:* score/rank difference between on-time and adversarial backfill
  orderings > 1e-9 (exactness break), or target rank gain ≥ 2 from a timed pump
  during the window when a new source has < 30 days of history.
- *How to test:* on committed snapshots, (i) deliver September in adversarial orders
  (reverse, bad-days-last) through the `update` path with fixtures and diff scores;
  (ii) inject a split whose pieces start staggered so co-movement history is missing,
  and measure tau vs. the full-history case (attacks the "first days" gap in
  METHOD.md's Known limits).

**A8. Geo spoofing (W6 surface).**
- *Goal:* inflate a client's country-specific score (or poison the global score via
  a regional shard) with fake geo-tagged attention; VPN/bot traffic attributed to a
  target country.
- *Cost:* low–medium: bot traffic through target-country exits; cheaper against
  sources whose geo signal is coarse (language edition ≈ region) than against
  per-country counted feeds.
- *Success metric:* client rank gain ≥ 5 in the target country's ranking; global rank
  gain ≥ 2 via the poisoned shard.
- *How to test:* simulation on committed data: reallocate a share s ∈ {1%, 5%, 20%}
  of a client's Wikipedia pageviews into one target country (or one language
  edition) and recompute per-country and global ranks; assert bounded movement. Note
  Wikimedia's per-country data is differentially private with noise added
  ([paper](https://arxiv.org/pdf/2308.16298),
  [announcement](https://diff.wikimedia.org/2023/06/21/new-dataset-uncovers-wikipedia-browsing-habits-while-protecting-users/)),
  which both limits small-spoof precision and adds a noise floor the test must
  account for. GDELT exposes per-article `sourcecountry` and
  `timelinesourcecountry` breakdowns usable as the news geo signal
  ([client docs](https://pypi.org/project/gdeltdoc/1.8.0/)).

### Defense survey: no tunable cutoff to sit under

ROADMAP W9+W10 requires preferring defenses with no fixed statistical threshold,
since v1's 0.1 floor is itself attack A2's target. The options below are ordered
from closest to the current method to most structural.

**D1. Smooth the existing floor into a continuous discount (keep the statistic,
remove the edge).**
Replace `sim_move = max(0, (R² − 0.1)/0.9)` with a smooth monotone map with no
kink — e.g. `sim_move = R²` directly, or a logistic/sigmoid in R². There is then no
R² value an attacker can sit "just under": every reduction in co-movement buys only
a proportionally smaller redundancy discount, and the A2 tuning exercise has no
cliff to exploit. Same treatment for any future floor. Cost: honest platform pairs
with small positive R² (v1 max 0.084) would attract a small nonzero similarity; the
GLS vote-share step already handles small similarities gracefully, and the change
is source-agnostic (SPEC scalability holds). This is the minimal fix and composes
with every option below.

**D2. Rank-based and bounded-combination rules (no magnitude threshold at all).**
v1 already uses this philosophy in Steps 2 and 4: percentiles bound every
contribution to (0, 1) with no capping constant (METHOD.md "Why a percentile mean
rather than log-shares": capping a log-share would re-introduce a tuning constant).
The same trick generalises: medians and other quantiles have a 50% breakdown point
— half the inputs must be corrupt before the output leaves the honest range —
versus 0% for the mean
([reference](https://bandarlampung.imigrasi.go.id/atp/api/crawl-website.php?url=https%3A%2F%2Fwikipedia.org%2Fwiki%2FRobust_statistics)),
with no threshold parameter. Candidates: replace weighted-mean daily scores with a
weighted median across sources; replace the trailing-window R² with a rank
correlation of moves. Trade-off: medians discard more information (all magnitudes,
then all but the middle order) and can be jumpy with few sources; SPEC's
"responsiveness" note favours means. Recommend testing a weighted median as a
shadow metric before any switch.

**D3. Data-derived or randomised thresholds (the edge moves, so it can't be aimed at).**
Where a cutoff is unavoidable (e.g. universe entry, alias acceptance), derive it
from the data by a pre-registered procedure (e.g. "admit entries above the median
spam-score of last month's admitted set") or randomise it per day/query within a
published band. The attacker then faces uncertainty rather than a fixed line:
sitting at the old edge succeeds only with some probability, and overshooting
wastes budget. This matches ROADMAP W4's "derived from data by a pre-registered
procedure" direction for weights. Trade-off: randomised rules hurt exact
reproducibility unless the seed is committed (commit a daily seed in the snapshot);
data-derived rules can drift if the attacker poisons the derivation set slowly —
which becomes a new attack to red-team (slow-poison the median).

**D4. Sybil-resistance literature: make identities or agreement costly.**
The founding result is negative: without a logically centralised authority, Sybil
attacks are always possible except under extreme assumptions of resource parity
([Douceur 2002](https://www.microsoft.com/en-us/research/publication/the-sybil-attack?ref=blog.kleros.io)).
Practical defenses therefore import scarcity from outside the method: proof-of-work
ties influence to expended computation, proof-of-stake to punishable capital
([survey](https://www.cube.exchange/what-is/sybil-resistance),
[mechanisms](https://www.tokenomics.net/glossary/sybil-resistance/)).
Graph-based detectors (SybilGuard
([paper](https://www.comp.nus.edu.sg/~yuhf/sybilguard-sigcomm06.pdf)),
SybilRank
([paper](http://dl.acm.org/doi/10.5555/2228298.2228319))) bound fake identities by
the number of "attack edges" (trust links from honest nodes), assuming fake
accounts connect sparsely to real users — SybilRank ranked users by likelihood of
being fake and ~90% of its top-200K suspects on Tuenti warranted suspension
([abstract](http://dl.acm.org/doi/10.5555/2228298.2228319)).
Mapping to our setting: sources are the identities, and cross-source corroboration
on real people plays the role of attack edges — but v1's METHOD.md already records
the honest limit (no source-agnostic statistic separates "many independent
platforms" from "many fabricated independent-looking platforms"), so the structural
defense stays **source admission** (public, verifiable feeds reviewed in code) plus
at most one vote per admitted source. The literature supports a cutoff-free
addition: weight a source by a *continuous* function of its corroboration graph
(e.g. trust propagation à la SybilRank over the source–person bipartite graph with
honest seeds = long-tenured feeds) rather than an admit/reject threshold.

**D5. Robust combination of correlated estimators (generalise Step 3's GLS step).**
Step 3's vote-share matrix inverse already avoids per-pair thresholds by handling
all similarities jointly; M-estimators (Huber-style: quadratic core, linear tails)
extend the same idea to downweighting outliers smoothly rather than rejecting them
past a cutoff
([background](http://wikidoc.org/index.php/Robust_statistics)).
Candidate: an iteratively reweighted combination where each source's weight falls
smoothly with its distance from the consensus, with the scale (e.g. MAD) estimated
from the day's data — no fixed constant. Trade-off: iterative schemes must keep
attack-10 route exactness (day scores depending only on trailing data) and stay
≤300 code lines per SPEC; complexity budget is real.

## Recommendation

1. **For the owner (decision gate):** adopt the principle "every discount is smooth
   and every cutoff is either removed or derived from committed data by a published
   rule" — D1 immediately for `sim_move`, D3's pre-registered-derivation rule for
   W1 entry and W4 weights, and keep source admission (D4's structural defense) as
   the Sybil backstop. One plain sentence for the owner: *replace every fixed trip
   wire in the scoring with a smooth slope, so attackers gain a little for a little
   effort instead of everything for sitting one inch under a line.*
2. **Round-2 build order:** A3 and A7-ffirst-days first (cheapest for real attackers,
   testable on committed snapshots now); A2 together with the D1 smoothing fix
   (attack and defense are one task); A1/A6 as simulations against each W4 weighting
   candidate (they inform the W4 decision); A4/A5/A8 once the W1/W3/W6 prototypes
   exist (attack the prototype, not the spec).
3. **Do not adopt:** randomised cutoffs as the primary defense (reproducibility cost,
   and SPEC's determinism expectation), or a weighted median as the daily combiner
   without a shadow-metric trial (responsiveness risk with m ≤ 6 sources).

## Attack plan

Concrete round-2 red-team tasks, each producing a `redteam/REPORT.md` write-up and a
passing test in `tests/redteam/`, per ROADMAP W9+W10:

| # | Attack | Harness | Primary assertion (defense holds iff…) |
|---|---|---|---|
| R2-1 | A1 Sybil swarm, k=5/10/20, ρ=0.3–0.7 | synthetic `_world.py` + real `_real.py` | client rank gain ≤ 2, never top 10 |
| R2-2 | A2 sub-floor split, R² ∈ [0.05, 0.099] | committed Wikipedia snapshots | tau_split ≥ tau_control − 0.02 |
| R2-3 | A1-partial-copy: consensus order + lie about client | committed all-source snapshots | bounded like single-platform pump (rank0 ≥ 20) |
| R2-4 | A3 day-D-only pump, each platform | Aug–Sep snapshots + `rank_rows` | month_change gain ≤ 0.15, daily rank outside top 20 |
| R2-5 | A6 fake platforms inside best type, k=1/3/5 | snapshots × weighting candidates | shared-weight scheme: gain ≤ 1 rank, type weight +≤5% |
| R2-6 | A7 adversarial backfill orders + staggered split starts | `update` fixtures + snapshots | bit-identical scores across orders; tau ≥ 0.9 |
| R2-7 | A4 discovery spam vs. each entry rule | discovery prototype + synthetic spam | spam admission < 5%, top-100 tau ≥ 0.98 |
| R2-8 | A5 alias hijack + fake handle | GDELT fixtures + alias-table fixture | rank transfer ≤ single-pump bound; resolver F1 reported |
| R2-9 | A8 geo reallocation s=1/5/20% | Wikipedia country/edition simulation | country rank gain bounded; global gain ≤ 1 at s ≤ 5% |
| R2-10 | D1 validation: smooth `sim_move` vs. floored | same as R2-2 + validation suite | R2-2 passes with margin; YouGov/event checks unchanged |

Ordering: R2-4, R2-6 first (no decisions needed); R2-2/R2-10 with the D1 fix;
R2-1/R2-3/R2-5 alongside W4; R2-7/R2-8/R2-9 once W1/W3/W6 prototypes land. All
simulation harnesses must use committed data or seeded RNGs — deterministic,
offline, no live spam or fake accounts on real platforms.

## Sources

- ROADMAP-v2.md (W9+W10), SPEC.md, METHOD.md Step 3, redteam/REPORT.md — project
  files, no URL (in-repo).
- Douceur, "The Sybil Attack" (IPTPS 2002) —
  [publication page](https://www.microsoft.com/en-us/research/publication/the-sybil-attack?ref=blog.kleros.io),
  [PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2002/01/IPTPS2002.pdf?ref=blog.iota.org).
- Yu et al., "SybilGuard: Defending Against Sybil Attacks via Social Networks"
  (SIGCOMM 2006) —
  [PDF](https://www.comp.nus.edu.sg/~yuhf/sybilguard-sigcomm06.pdf).
- Cao et al., "Aiding the Detection of Fake Accounts in Large Scale Social Online
  Services" / SybilRank (NSDI 2012) —
  [abstract](http://dl.acm.org/doi/10.5555/2228298.2228319).
- Sybil-resistance mechanisms survey (PoW/PoS/scarcity) —
  [Cube](https://www.cube.exchange/what-is/sybil-resistance),
  [Tokenomics glossary](https://www.tokenomics.net/glossary/sybil-resistance/).
- Robust statistics: breakdown points (median 50%, mean 0%), M-estimators —
  [Robust statistics](https://bandarlampung.imigrasi.go.id/atp/api/crawl-website.php?url=https%3A%2F%2Fwikipedia.org%2Fwiki%2FRobust_statistics),
  [M-estimators detail](http://wikidoc.org/index.php/Robust_statistics).
- Entity linking: concept —
  [LlamaIndex glossary](https://www.llamaindex.ai/glossary/entity-linking);
  precision/recall/F1 measures —
  [CEUR evaluation note](http://ceurspt.wikidata.dbis.rwth-aachen.de/Vol-2073/article-06.cermine).
- Wikimedia per-country pageview data with differential privacy —
  [paper (arXiv)](https://arxiv.org/pdf/2308.16298),
  [Wikimedia announcement](https://diff.wikimedia.org/2023/06/21/new-dataset-uncovers-wikipedia-browsing-habits-while-protecting-users/).
- GDELT DOC 2.0 API `sourcecountry` / `timelinesourcecountry` fields —
  [gdeltdoc PyPI docs](https://pypi.org/project/gdeltdoc/1.8.0/).
