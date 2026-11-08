"""Pre-registered provisional parameters for the owner-approved W1 rules.

Owner decision (`decisions/w1-universe.md`): entry **D**, comparability **C**,
pool rule **A** with **quarterly** refresh, plus a published miss audit.

Exact N, K, shortlist window, and stratification recipe were **not** fixed in
the owner's words. The values below come from the research examples in
`research/v2/w1-universe.md` (top 500 per source; last 30 days; stratified
region × field sample) so the daily pipeline can run with no human input.
They enable universe / shortlist / pool / miss-audit **infrastructure** only;
`popindex/index.py` scoring stays on the v1 live-universe percentile until a
later task locks these numbers and switches Step 2 to the fixed pool.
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
