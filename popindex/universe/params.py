"""Locked parameters for the owner-approved W1 rules.

Owner decision (`decisions/w1-universe.md`): entry **D**, comparability **C**,
pool rule **A** with **quarterly** refresh, plus a published miss audit.

N, K, the shortlist window and the stratification recipe are locked in
`decisions/w1-pool.md` (delegated decision, owner standing rule 2026-11-09):
top 500 per source over the prior quarter, a 500-person region × field sample
(equal allocation, keyed-hash order), yesterday's top 100, last 30 days.
`popindex/index.py` Step 2 ranks admitted sources against this pool.
"""

from __future__ import annotations

# Pool rule A: top N per source over the base period (prior calendar quarter).
TOP_N_PER_SOURCE = 500

# Stratified sample (region × field) drawn from the open universe, unioned
# with the per-source tops. Size chosen to keep the pool API-fetchable.
STRATIFIED_SAMPLE_SIZE = 500

# Shortlist for per-person API platforms: anyone surfaced in this many days.
SHORTLIST_SURFACED_DAYS = 30

# Shortlist: yesterday's bulk-score top K (plus the fixed pool + surfaced).
YESTERDAY_TOP_K = 100

# Pool refresh cadence (owner: more frequent than yearly → quarterly).
POOL_REFRESH = "quarterly"

# Miss-audit: a "high attention" GDELT name needs at least this many articles
# in the day's sample before it is listed as a Wikipedia miss.
MISS_AUDIT_MIN_ARTICLES = 5

# Rule-D SPARQL/dump snapshot: page size for live QLever pagination, and how
# many days a cached materialization stays fresh before a live refresh.
# Research allows daily or weekly refresh of the dated universe snapshot.
SNAPSHOT_PAGE_SIZE = 10_000
SNAPSHOT_REFRESH_DAYS = 7
