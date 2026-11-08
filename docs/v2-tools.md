# v2 tools (built on this branch)

Reference for the finished v2 tooling that does not wait on owner method
decisions: the daily updater (W5), research rank/history queries (W6), the
W7 outside checks, and the W1 open-universe pipeline (entry / pool /
shortlist / miss audit). Scoring itself is unchanged (`METHOD.md`,
`popindex/index.py`) until provisional pool N/K are owner-locked for a
Step 2 switch.

Run everything from the repo root with `uv run`. Rank/history and the W7
checks are offline on committed snapshots. The updater's `--offline`,
`--as-of`, and `--gaps` paths never hit the network.

---

## Daily update (`python -m popindex update`)

Fetches each source's due days (plus a 7-day look-back for late/corrected
numbers), appends **immutable vintages**, rebuilds derived partitions,
recomputes `data/scores/latest.json` + `history.csv.gz`, then runs the W1
universe step (below). No prompts; unknown flags or bad dates exit 2.

| Flag | Meaning |
|---|---|
| `--date D` | Act as if today is D (`YYYY-MM-DD`, UTC). Default: the clock. |
| `--offline` | Never fetch; diff from cache only; skip sources with no cache. Scores still recompute. |
| `--sources a,b` | Update only these registered sources (scores still cover every **scored** source with v2 state). Default excludes opt-in / key-gated plugins. |
| `--as-of X` | Read-only: print the index as known on day X as JSON. Writes nothing. |
| `--gaps` | Read-only: print outstanding gaps per source. Writes nothing. |

**Idempotency.** A second run for the same `--date` is a no-op on vintages
(status `noop` / `up-to-date`) aside from wall-clock fields in `data/v2/runs/`.

**Resume.** A killed run leaves per-day cache entries and a progress file
`data/v2/runs/<D>.progress.json`. Re-run the same command with the same
`--date`: cached units are not re-fetched; half-written vintages are healed
via manifest repair + derived rebuild.

**Vintage layout, revisions, gaps.** Append-only
`data/v2/vintages/<source>/<YYYY-MM>/…csv.gz` with a per-source manifest;
changed values become `revised` rows (with `prev_value`) in a **new** vintage
(never an edit in place). Gaps are days with no value for anyone (explicit
`missing`, never scored as 0) and are retried for 30 days.

Full operator guide (schedule, recovery table, env overrides
`POPINDEX_V2_DIR` / `POPINDEX_DERIVED_DIR` / `POPINDEX_SCORES_DIR` /
`POPINDEX_CACHE`, and W2 B2 key-gated sources `naver` / `yandex`):
**[docs/daily-update.md](daily-update.md)**. Do not duplicate that file here.

Offline examples (no network):

```sh
uv run python -m popindex update --gaps --date 2026-11-07
uv run python -m popindex update --as-of 2026-11-02
uv run python -m popindex update --offline --date 2026-11-07
```

`--as-of` / `--gaps` work on an empty v2 tree (empty index / "no gaps"). A
first non-offline (or cache-seeded offline) run creates vintages under
`data/v2/`; bulky derived/cache trees are normally left uncommitted (see the
daily-update doc).

---

## W1 open universe (`popindex/universe/`)

Owner decision [`decisions/w1-universe.md`](../decisions/w1-universe.md):
entry **D**, comparability **C**, pool rule **A** refreshed **quarterly**,
plus a published miss audit. Wired into every `update` run (not into
`--as-of` / `--gaps`). Idea in one sentence: anyone with a Wikipedia article
in any language can be ranked, scored later against a fixed panel so
newcomers cannot move anyone else's score.

| Artifact under `data/v2/universe/` | Role |
|---|---|
| `members.csv.gz` | Rule **D** membership. Primary fill: dated SPARQL/dump snapshot (`admitted_via=sparql-snapshot`). Optional: v1 `people.csv` seed, Wikimedia top-list humans as redundant shortlist surface. |
| `snapshot.json` | Last snapshot ingest meta (source, n_rows, retrieved). |
| `snapshots/latest.csv(.gz)` | Optional drop-in dump of rule-D QIDs (kept out of git when large). |
| `population.json` | Population size: SPARQL COUNT when known, else snapshot row count / materialized size. |
| `surfaced/<D>.csv` | That day's surfaced human QIDs (feeds the shortlist window). |
| `shortlist/<D>.csv` | Mechanical API shortlist = pool ∪ last-30-days surfaced ∪ yesterday's top 100. |
| `pool/current.json` + `pool/<YYYY-Qn>.csv` | Fixed reference pool = **only** top 500/source over the prior quarter ∪ stratified region×field sample drawn from **rule-D membership** (rule A; not a `people.csv` dump). Refreshed on quarter boundaries. |
| `miss-audit/latest.md` (+ `.json`, `open.csv`, `resolved.csv`) | Published check: high-attention GDELT names with no Wikipedia match, and days-to-entry when they later join. |

**Rule-D snapshot is mandatory** before the update may claim `entry_rule: D`.
Resolution (no human input; first match wins): injected path/rows (tests) →
`POPINDEX_W1_SNAPSHOT` → `data/v2/universe/snapshots/latest.csv(.gz)` →
`.popindex-cache/universe/rule-d-latest.csv.gz` → live paginated QLever SPARQL
(when not `--offline` / not under pytest). **Bootstrap / self-heal:** a live
cron on a fresh checkout with no dump or cache fetches SPARQL once and
persists the full materialization to the cache **and**
`data/v2/universe/snapshots/latest.csv.gz`, so later offline runs need no
human dump drop. One live SPARQL success **or** one dropped dump file is
enough; after that the daily job needs no human input. If none of those
sources yields a non-empty snapshot (e.g. `--offline` with empty cache), the
W1/update step **fails loudly** (exit 2) — it does **not** seed `people.csv`
or admit wiki-tops as the universe. Seed / wiki-tops remain optional overlays
only **after** snapshot ingest. Full ~4.85M dump stays out of git; refresh
cadence provisional `SNAPSHOT_REFRESH_DAYS=7`.

**Provisional parameters** (research examples; not in the owner's verbatim
words — see `popindex/universe/params.py`): `TOP_N_PER_SOURCE=500`,
`STRATIFIED_SAMPLE_SIZE=500`, `SHORTLIST_SURFACED_DAYS=30`,
`YESTERDAY_TOP_K=100`. **`popindex/index.py` is unchanged**; v1 still
percentiles inside the live observation set. A later task switches Step 2
to the fixed pool once N/K are locked.

Offline update still runs the W1 step when a snapshot file/cache is present
(pool/shortlist/miss-audit; no network). Surface signals (wiki-tops / GDELT
names for shortlist + miss audit) soft-fail if APIs are down; set
`POPINDEX_W1_SURFACE=cache` to skip the live surface fetch. Under pytest the
live SPARQL/surface fetch is skipped; tests inject
`tests/fixtures/universe/rule-d-snapshot.csv` (also via `POPINDEX_W1_SNAPSHOT`
in `tests/conftest.py`).

```sh
uv run python -m popindex update --offline --date 2026-11-07
# then inspect: data/v2/universe/miss-audit/latest.md
#               data/v2/universe/pool/current.json
#               data/v2/universe/shortlist/2026-11-07.csv
```

---

## Rank queries (`popindex/queries.py`)

`rank` and `history` score committed snapshots offline via `period_score` /
`daily_scores` / `rank` only (no scoring of their own). `--person` takes a
Wikidata QID or a name (case-insensitive; a unique substring match works).
`--format json|csv` and `--out FILE` export the same rows.

### Location lens (`--country` / `--region`)

Owner-approved W6 contract (`decisions/W6-location.md`, research §3): located
sources live in `popindex.geo.geo_registry()` (`wikipedia_geo`, `gdelt_geo`) and
never enter the v1 `registry()`, so global scores stay bit-identical. A country
or region query **sums** each platform's counts over the ISO codes, then runs
the unchanged v1 recipe (sum-then-rank).

```sh
uv run python -m popindex rank --date 2026-09-15 --country FR --top 5
uv run python -m popindex rank --date 2026-09-15 --region FR,DE,IT --top 5
uv run python -m popindex history --person Q26876 --from 2026-09-15 --to 2026-09-17 --country US
```

Not-published Wikimedia countries (e.g. `--country CN`) exit 2 with "no located
reader data".

Owner-approved geo-spoofing fixes (`decisions/W6-geo-fixes.md`, "Q1 a, Q2 a, Q3 c"):

* **Press-only countries are refused.** A country (or region) whose only located
  rows in the window are press (`gdelt_geo`, no Wikimedia reader rows) exits 2
  with "press only: …" instead of a GDELT-only ranking (e.g. `--country LU` on the
  committed snapshot). The gate is presence-based, not a count threshold.
* **Not-published countries are dropped from mixed regions.** `--region RU,FR`
  scores exactly like `--country FR`.
* **Every country rank shows its uncertainty.** Country/region `rank` rows carry
  `n_people` (people ranked in that region) and `rank_lo`..`rank_hi`, the central
  95% of the person's rank when Wikimedia's DP noise is re-drawn 50 times
  (Gaussian, σ = the README's 95% half-width / 1.96: 35.7, 176.5 or 352.5 views
  by risk tier, read off the country's smallest released row; fixed seed, so
  output is reproducible). Press rows are not DP and stay fixed. The table view
  prints them as "DP rank range … of N".
* **Not built (Q3 c, deferred):** `gdelt_geo` still counts articles, so a few
  outlets geolocated to a country can still move its ranking (red-team G7). Refresh: `scripts/refresh_wikipedia_geo.py`,
`scripts/refresh_gdelt_geo.py` (default `--route bulk` = GKG 1.0 + domain→country
lookup; `--route doc` = TimelineSourceCountry when the DOC API is not 429'd).
FIPS codes live in `data/reference/fips_to_iso3166.csv`; English series-name
aliases in `data/reference/country_name_to_iso3166.csv`.

Outputs below were captured on this branch from the committed data
(2026-11-07).

### One day (`--date`)

```sh
uv run python -m popindex rank --date 2026-09-15 --top 5
```

```
rank  person           score
   1  Donald Trump    0.9901
   2  Elon Musk       0.9727
   3  Dolly Parton    0.9637
   4  Sam Altman      0.9608
   5  Vladimir Putin  0.9576
```

### Period (`--from` / `--to`)

```sh
uv run python -m popindex rank --from 2026-09-01 --to 2026-09-30 --top 5
```

```
rank  person         score
   1  Donald Trump  0.9902
   2  Elon Musk     0.9656
   3  Sam Altman    0.9187
   4  Dolly Parton  0.9169
   5  Taylor Swift  0.9120
```

### Calendar month (`--month`)

```sh
uv run python -m popindex rank --month 2026-09 --top 5
```

```
rank  person         score
   1  Donald Trump  0.9902
   2  Elon Musk     0.9656
   3  Sam Altman    0.9187
   4  Dolly Parton  0.9169
   5  Taylor Swift  0.9120
```

### One person (`--person`)

```sh
uv run python -m popindex rank --month 2026-09 --person "Taylor Swift"
```

```
rank  person         score
   5  Taylor Swift  0.9120
```

### Daily history

```sh
uv run python -m popindex history --person Q26876 --from 2026-09-01 --to 2026-09-07
```

```
date        score
2026-09-01  0.9378
2026-09-02  0.8775
2026-09-03  0.8640
2026-09-04  0.9019
2026-09-05  0.9061
2026-09-06  0.9155
2026-09-07  0.9100
```

### CSV / JSON export

```sh
uv run python -m popindex rank --month 2026-09 --top 3 --format csv
```

```
person,person_id,score,rank
Donald Trump,Q22686,0.9901859937328933,1
Elon Musk,Q317521,0.9656085230263255,2
Sam Altman,Q7407093,0.9186958719906183,3
```

```sh
uv run python -m popindex history --person "Taylor Swift" --from 2026-09-01 --to 2026-09-03 --format json
```

```
[
  {
    "person": "Taylor Swift",
    "person_id": "Q26876",
    "date": "2026-09-01",
    "score": 0.9377779055104177
  },
  {
    "person": "Taylor Swift",
    "person_id": "Q26876",
    "date": "2026-09-02",
    "score": 0.8774643003380335
  },
  {
    "person": "Taylor Swift",
    "person_id": "Q26876",
    "date": "2026-09-03",
    "score": 0.8640228666358809
  }
]
```

Legacy `rank --top N [--json]` (latest day + day/month change) is unchanged
and still the v1 contract path.

---

## W7 checks

Thresholds are fixed in
[`research/v2/W7-preregistration.md`](../research/v2/W7-preregistration.md)
before measuring. Each check exits 0 whether it passes or fails and writes
under `research/v2/results/`. Results below are the committed reports on this
branch (honest: every check currently **FAIL**s).

### Leave-one-platform-out (`popindex/check_lopo.py`)

```sh
uv run python -m popindex.check_lopo
```

- **Pre-registered bar (M1):** mean Spearman ρ over non-skipped (source,
  month) cells ≥ **0.60**, every source's monthly mean ≥ **0.50**, and
  skipped share ≤ **10%**.
- **Current result** ([`research/v2/results/lopo.md`](../research/v2/results/lopo.md)):
  **FAIL** — mean ρ 0.611 (clears 0.60) over 88/88 cells, but **hackernews**
  mean 0.438 &lt; 0.50 floor. Others: bluesky 0.742, gdelt 0.611, wikipedia
  0.653. (Only sources with observations in the reference window are held
  out; live-only sources such as mastodon/ccnews are excluded.)

### YouGov UK and Pantheon HPI (`popindex/check_surveys.py`)

```sh
uv run python -m popindex.check_surveys
```

- **YouGov UK (M3) bar:** Spearman(full-window period scores, `fame_pct`) ≥
  **0.60** over ≥ **100** people.
- **Current:** **FAIL** — ρ = 0.590 over n = 149
  ([`research/v2/results/surveys.md`](../research/v2/results/surveys.md)).
- **Pantheon HPI (M4) bar:** Spearman(full-window period scores, `hpi`) ≥
  **0.50** over ≥ **100** matched people.
- **Current:** **FAIL** — ρ = 0.365 over n = 208 (same report).

### Stability (`popindex/check_stability.py`)

```sh
uv run python -m popindex.check_stability
```

- **S1 bar:** median person-day |Δrank| ≤ **5**.
- **S2 bar:** share of person-days with |Δrank| &gt; **20** and no event within
  ±7 days ≤ **0.02**. Both must pass.
- **Current** ([`research/v2/results/stability.md`](../research/v2/results/stability.md)):
  **FAIL** — S1 median jitter **9.0** (&gt; 5); S2 unexplained jump rate
  **0.205** (28 753 / 140 280) (&gt; 0.02). Measured against the committed
  v1 events file (41 rows); the expanded ≥150-row set is not built yet and
  would not flip S2 (see the result notes).
