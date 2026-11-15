# Decision W1-pool: reference pool size N, shortlist K, stratification, and how Step 2 uses the pool

**Delegated decision (owner standing rule 2026-11-09)**

**Date:** 2026-11-14
**Task:** `b-g1-pool` (fixes gap G-1 in [research/v2/final-gaps.md](../research/v2/final-gaps.md))
**Builds on:** [decisions/w1-universe.md](w1-universe.md). The owner approved entry rule D, comparability **C** (percentile against a fixed, versioned reference pool), and pool rule **A** (top N per source over a base period plus a region × field stratified sample), refreshed **quarterly**.
**Research:** [research/v2/w1-universe.md](../research/v2/w1-universe.md) (option 3 "Percentile against a fixed reference pool", Trade-offs table, Recommendation §2), [research/v2/w1-discovery-results.md](../research/v2/w1-discovery-results.md) (live counts 2026-11-05).

## Why this is delegated, not an owner question

The owner already chose C and A-quarterly. What was left are the numbers and the recipe inside rule A, plus how Step 2 does the arithmetic. None of the options below breaks SPEC.md's three criteria, changes the frozen v1 contract, drops a workstream, or changes what the index measures. So under the standing rule this is decided here, not asked.

## Not chosen by a benchmark

These values were **not** chosen by checking which one scores best on YouGov or on events ([decisions/v2-done.md](v2-done.md): never tune to a benchmark). No alternative was scored before choosing. The reasons below come only from the research (API budget, top resolution, representativeness, simplicity). The one measurement taken afterwards (logbook/b-g1-pool.md) is reported as a finding, not used to choose.

## Questions and options

### 1. N: top people per source in the base quarter

| Option | Trade-offs |
|---|---|
| N = 100 | Cheapest pool. But many people sit above the pool's best on a busy source and tie at the top (research "Top resolution"), so #1 is often undecidable on that source. |
| **N = 500** (research example, already provisional in `params.py`) | Covers the heavy-attention head on each source, which the research says is needed to keep "#1" decidable. Union across ~4–6 sources plus a 500-person sample stays at a few thousand people, inside the per-person API budget the research gives ("a few thousand people"). |
| N = 2,000 | Finer resolution at the top. But the union over sources plus the sample exceeds the daily per-person API budget, and it adds fetch cost for no gain in the frozen ordering logic. |

**Choice: N = 500.**

### 2. Stratified sample: size and recipe (region × field)

| Option | Trade-offs |
|---|---|
| No sample (tops only) | Simplest. But the pool then only holds people who are already heavy on some source. People from regions or fields under-covered by those sources have no reference near their level, which weakens W1's "everyone has an equal chance". |
| Proportional sample (each stratum by its share of the universe) | Matches the universe's shape. But rich-Wikipedia regions dominate the 4.85M rule-D universe (research: the Wikidata universe is skewed). Small regions get almost no reference members, which repeats the bias W8 audits. |
| **Equal allocation, 500 people: round-robin over (region, field) strata; inside a stratum, order by sha256(pool version + "\|" + QID)** | Every region × field cell gets a turn before any cell gets a second. The keyed hash is a fixed, published, mechanical shuffle that changes each quarter. Nobody can pick their place in it. Unlike the old provisional rule (sort by QID), it is not biased towards old, low-numbered Wikidata items, which skew famous and Western. Costs: strata are not sized by population. |
| Sample size 2,000 | Better lower-tail coverage. But it pushes the daily API shortlist past the budget. |

**Choice: 500 people, equal allocation over region × field strata, keyed-hash order within a stratum, key = pool version (e.g. `2027-Q1`).** Region and field come from the rule-D snapshot (`region`, `field` columns), with `people.csv` overriding when both know a QID. Unknown → `unknown`.

### 3. K: yesterday's top K on the per-person API shortlist (entry rule D)

| Option | Trade-offs |
|---|---|
| K = 20 | Cheap. But someone rising fast on bulk sources and outside the pool waits a quarter before the API platforms see them. |
| **K = 100** (provisional value) | Covers anyone near the top of yesterday's bulk score at a cost of ≤100 extra fetches a day. The fixed pool and the 30-day surfaced window cover the rest. |
| K = 1,000 | Wider net, but it competes with the pool for the API budget. |

**Choice: K = 100.** The surfaced window stays **30 days**, as in the research example.

### 4. Base period and refresh

Pool rule A says "over a base period". The owner said quarterly.

**Choice:**
- The pool for calendar quarter Q is built from the **previous calendar quarter**.
- It is refreshed mechanically by `python -m popindex update` on the first run of each quarter (`pool.needs_refresh`), with no human step. The update then rescores, so the new quarter's days are published against the new pool from the start.
- Each version is a committed file, `data/v2/universe/pool/<YYYY-Qn>.csv` plus `.meta.json`.
- A day is scored against the version of its own quarter, or the latest earlier version if a refresh failed. Days before the first version use no pool.
- The first quarter of committed data (2025-Q1) has no prior quarter. Its pool is bootstrapped from 2025-Q1 itself, flagged in its meta.

### 5. Step 2 arithmetic: how a cell is ranked against the pool

| Option | Trade-offs |
|---|---|
| **Pool rank: (L + E/2 + 1/2) / (n + 1)**. n = pool members the source reports in that (source, day) cell, L = how many are below the value, E = how many equal it. | One formula. For a pool member it equals v1's r/(n+1) inside the pool exactly, so the v1 behaviour (unit-free, saturating, ties averaged) is kept. Anyone outside the pool lands between the pool members around them and moves nobody else. It stays strictly inside (0, 1). |
| Interpolate the pool's raw counts (a CDF over values) | Uses magnitudes between pool members, so it no longer depends only on order. It adds a scale choice (log or linear), which works against SPEC "simple". |
| Minimum pool members per cell (e.g. 20), else live percentile | Avoids coarse percentiles on thin cells. But it adds a parameter, and in thin cells joiners can move others again. |

**Choice: the pool rank formula.** It applies only on sources admitted by the kind registry (the W4 production path). It applies to a (source, day) cell that holds at least one pool member. A cell with no pool member (no reference exists yet, e.g. a source admitted mid-quarter) keeps v1's r/(n+1) inside the cell. Synthetic test worlds (unregistered source names, or no real pool members) therefore score exactly as before.

## SPEC.md criteria

- **Simple:** one formula, three numbers (N = 500, sample 500, K = 100), one published pool file per quarter.
- **Scalable:** the pool is a few thousand people whatever the universe size. Scoring a person costs one binary search against the pool's values in each cell.
- **Arbitrage-free:**
  - It is still rank-based and saturating: past the pool's top member, more fake views buy nothing.
  - Joiners and spam entrants outside the pool cannot move anyone else's score. This holds by construction, and `tests/test_reference_pool_scoring.py` tests it.
  - Splitting a platform is unaffected, because the pool is a set of people, not of sources.
  - The pool for a quarter is fixed from the previous quarter's data, so pumping during the quarter cannot change the bar in that quarter.

## Measured effect (finding, not a selection criterion)

On the committed data (2025-01-01..2026-10-31, 210 people, 4 sources), all 210 people are members of every quarter's pool, because each is in some source's top 500. So the pool rank equals v1's r/(n+1) in every cell:
- top-20 is unchanged;
- `validate` is unchanged: yougov_spearman 0.598149, event_recall 0.878049;
- no red-team pin moved.

Counterfactual (300 fake joiners with 10⁹ views a day on Wikipedia): real people's scores move by up to 0.146 under v1's live percentile and by **0.0** under the pool. Details are in [logbook/b-g1-pool.md](../logbook/b-g1-pool.md).

**Disclosed gap:** no rule-D snapshot (the 4.85M-row dump) is committed or cached in this checkout, so the committed historical pool versions hold only the top-N half. Their meta says "stratified sample not drawn". The live update draws the sample from its snapshot at the next quarterly refresh (2027-Q1). Because no committed person would have been drawn (500 of 4.85M), this does not change the committed scores.

## The idea in one plain sentence

Everyone is scored against the same fixed list of a few thousand people (each platform's top 500 from last quarter plus 500 people drawn evenly across regions and fields), so newcomers can be ranked without moving anyone else, and the list is renewed automatically every quarter.
