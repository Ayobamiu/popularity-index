# v2 tools (built on this branch)

Reference for every finished v2 tool and check on this branch, and for the
owner-approved method changes behind them:

* [Daily update](#daily-update-python--m-popindex-update) (W5) and the
  [W1 open universe](#w1-open-universe-popindexuniverse) step it runs;
* [rank / history queries](#rank-queries-popindexqueriespy) by date, range,
  month, person and country/region, with CSV/JSON export (W6);
* [name resolution](#name-resolution-w3) and its measured precision/recall (W3);
* the [W7 checks](#w7-checks): leave-one-platform-out, the expanded
  pre-registered event check, YouGov UK, Pantheon HPI and stability;
* the [shared-bias audit](#shared-bias-audit-w8) (W8);
* the [new sources](#new-sources-w2) (`mastodon`, `ccnews`, key-gated `naver` / `yandex`);
* the [approved method changes](#owner-approved-method-changes), each linked
  to its `decisions/` file.

The scoring recipe itself is in [`METHOD.md`](../METHOD.md) (code:
`popindex/index.py`, W4 weights in `popindex/w4weights.py`). Run everything
from the repo root with `uv run`. Queries, checks and the audit are offline on
committed snapshots. The updater's `--offline`, `--as-of`, and `--gaps` paths
never hit the network. Every command in this file is run by
`tests/test_docs_v2_commands.py` (the bias audit, ~25 s, is on the slow list),
and every pasted output block is compared with a live run.

---

## Daily update (`python -m popindex update`)

Fetches each source's due days (plus a 7-day look-back for late/corrected
numbers), appends **immutable vintages**, rebuilds derived partitions,
recomputes `data/scores/latest.json` + `history.csv.gz`, then runs the W1
universe step (below). The headline date in `latest.json` is the latest day
every active scored source that covers it has delivered (stored data, or an
explicit `missing` marker whose 30-day retry window has closed) —
[`decisions/w5-update.md`](../decisions/w5-update.md) Q4 (a); history still
lists every scored day. No prompts; unknown flags or bad dates exit 2.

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
| `pool/current.json` + `pool/<YYYY-Qn>.csv` (+ `.meta.json`) | Fixed reference pool = **only** top 500/source over the prior quarter ∪ 500-person stratified region×field sample (equal allocation, keyed-hash order) drawn from **rule-D membership** (rule A; not a `people.csv` dump). Refreshed on quarter boundaries; committed versions 2025-Q1..2026-Q4 (rebuild: `uv run python scripts/build_reference_pool.py`). **Used by `index.py` Step 2** ([`decisions/w1-pool.md`](../decisions/w1-pool.md)). |
| `miss-audit/latest.md` (+ `.json`, `open.csv`, `resolved.csv`) | Published check: high-attention GDELT names with no Wikipedia match, and days-to-entry when they later join. |

**Rule-D snapshot is mandatory** before the update may claim `entry_rule: D`.
Resolution (no human input; first match wins): injected path/rows (tests) →
`POPINDEX_W1_SNAPSHOT` → `data/v2/universe/snapshots/latest.csv(.gz)` →
`.popindex-cache/universe/rule-d-latest.csv.gz` → one live streamed QLever SPARQL query
(when not `--offline` / not under pytest). **Bootstrap / self-heal:** a live
cron on a fresh checkout with no dump or cache fetches SPARQL once and
persists the full materialization to the cache (refreshed every 7 days;
a drop-in file is only ever placed by hand), so later offline runs need no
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
(2026-11-09, W4 weights live); `tests/test_docs_v2_commands.py` fails if
any of them drifts from a live run.

### One day (`--date`)

```sh
uv run python -m popindex rank --date 2026-09-15 --top 5
```

```
rank  person           score
   1  Donald Trump    0.9899
   2  Elon Musk       0.9775
   3  Dolly Parton    0.9615
   4  Sam Altman      0.9615
   5  Vladimir Putin  0.9556
```

### Period (`--from` / `--to`)

```sh
uv run python -m popindex rank --from 2026-09-01 --to 2026-09-30 --top 5
```

```
rank  person         score
   1  Donald Trump  0.9889
   2  Elon Musk     0.9692
   3  Sam Altman    0.9290
   4  Taylor Swift  0.8891
   5  Dolly Parton  0.8663
```

### Calendar month (`--month`)

```sh
uv run python -m popindex rank --month 2026-09 --top 5
```

```
rank  person         score
   1  Donald Trump  0.9889
   2  Elon Musk     0.9692
   3  Sam Altman    0.9290
   4  Taylor Swift  0.8891
   5  Dolly Parton  0.8663
```

### One person (`--person`)

```sh
uv run python -m popindex rank --month 2026-09 --person "Taylor Swift"
```

```
rank  person         score
   4  Taylor Swift  0.8891
```

### Daily history

```sh
uv run python -m popindex history --person Q26876 --from 2026-09-01 --to 2026-09-07
```

```
date        score
2026-09-01  0.9437
2026-09-02  0.8229
2026-09-03  0.8033
2026-09-04  0.9082
2026-09-05  0.9153
2026-09-06  0.9200
2026-09-07  0.9153
```

### CSV / JSON export

```sh
uv run python -m popindex rank --month 2026-09 --top 3 --format csv
```

```
person,person_id,score,rank
Donald Trump,Q22686,0.9888625592417062,1
Elon Musk,Q317521,0.9691548183254344,2
Sam Altman,Q7407093,0.9290086887835702,3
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
    "score": 0.9437203791469194
  },
  {
    "person": "Taylor Swift",
    "person_id": "Q26876",
    "date": "2026-09-02",
    "score": 0.8228672985781991
  },
  {
    "person": "Taylor Swift",
    "person_id": "Q26876",
    "date": "2026-09-03",
    "score": 0.8033175355450237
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
under `research/v2/results/`. Results below are the **G-8 re-run**
(2026-11-14) under the live method (W4 weights + W3 redirects + W1 pool).
FAILs are findings, not blockers ([`decisions/v2-done.md`](../decisions/v2-done.md));
nothing was tuned. Disclosed in `METHOD.md` Known limits.

### Leave-one-platform-out (`popindex/check_lopo.py`)

```sh
uv run python -m popindex.check_lopo
```

- **Pre-registered bar (M1):** mean Spearman ρ over non-skipped (source,
  month) cells ≥ **0.60**, every source's monthly mean ≥ **0.50**, and
  skipped share ≤ **10%**.
- **Current result** ([`research/v2/results/lopo.md`](../research/v2/results/lopo.md),
  G-8 2026-11-14): **FAIL** — mean ρ 0.610
  (clears 0.60) over 88/88 cells, but **hackernews** mean 0.435 &lt; 0.50
  floor. Others: bluesky 0.755, gdelt 0.611, wikipedia 0.640. (Only sources with observations in the reference window are held
  out; live-only sources such as mastodon/ccnews are excluded.) Same as the prior W4 render.

### YouGov UK and Pantheon HPI (`popindex/check_surveys.py`)

```sh
uv run python -m popindex.check_surveys
```

- **YouGov UK (M3) bar:** Spearman(full-window period scores, `fame_pct`) ≥
  **0.60** over ≥ **100** people.
- **Current (G-8 2026-11-14):** **FAIL** — ρ = 0.588 over n = 149
  ([`research/v2/results/surveys.md`](../research/v2/results/surveys.md); was 0.590 pre-W4/W3).
- **Pantheon HPI (M4) bar:** Spearman(full-window period scores, `hpi`) ≥
  **0.50** over ≥ **100** matched people.
- **Current (G-8 2026-11-14):** **FAIL** — ρ = 0.367 over n = 208 (same report; was 0.365).

### Stability (`popindex/check_stability.py`)

```sh
uv run python -m popindex.check_stability
```

- **S1 bar:** median person-day |Δrank| ≤ **5**.
- **S2 bar:** share of person-days with |Δrank| &gt; **20** and no event within
  ±7 days ≤ **0.02**. Both must pass.
- **Current (G-8 2026-11-14)** ([`research/v2/results/stability.md`](../research/v2/results/stability.md)):
  **FAIL** — S1 median jitter **10.0** (&gt; 5; was 9.0); S2 unexplained jump rate
  **0.236** (33 082 / 140 280) (&gt; 0.02; was 0.205). Still measured against the
  committed v1 events file (41 rows) as coded. The expanded 200-row file
  (`data/reference/events_v2.csv`) exists for M2 but is not wired into S2; notes
  estimate the S2 rate would stay ≥ ~0.21 even at 200 rows.

Under W4 the frozen v1 YouGov US Spearman is 0.598, accepted by the owner
below its 0.60 bar and confirmed 2026-11-14
([`decisions/w4-yougov.md`](../decisions/w4-yougov.md)).

### Expanded pre-registered event check (`popindex/check_events.py`)

```sh
uv run python -m popindex.check_events
```

- **What it is (M2 + selection rules E1–E14):** a frozen file of 200 dated
  events, `data/reference/events_v2.csv` (SHA-256 `d13c32ca…5495b`, checked by
  the tests), across 40 countries and 9 fields, scored with the unchanged v1
  spike rule. Bar: recall ≥ **0.80**; 150–200 rows; ≥ 20 countries; ≤ 5 per
  person; ≥ 10 per field and per quarter (E6).
- **Current status** ([`research/v2/results/events.md`](../research/v2/results/events.md)):
  **PASS, by owner decision.** Recall **0.92** (184/200).
- **Disclosed in [`decisions/w7-events.md`](../decisions/w7-events.md)** (owner
  answer "A", confirmed 2026-11-14 against `h-w7-events`):
  - E6 fails for the truncated quarter 2026-Q4 (9 events, bar 10). It is
    **waived for 2026-Q4 only**; the bar of 10 is unchanged and the report
    still lists the shortfall.
  - Recall was **not computed blind**: it was first seen in commit `8277829`
    (2026-11-07), in the same commit as the first freeze, contrary to the
    pre-registration. Publish labelled "not blind: computed in the same commit
    as the first freeze". The file is byte-identical across the three freezing
    commits; the owner accepted the single measurement of record.
- The command **does not re-run recall** (the decision forbids re-measuring);
  it re-renders `events.md` / `events.json` from the recorded measurement.
  `validate` still reports only the four v1 keys on the 41-row v1 file.

---

## Name resolution (W3)

Owner decision [`decisions/w3-names.md`](../decisions/w3-names.md) ("Q1 P
(precision-first), Q2 0.7, Q3 yes, Q4 yes"); labels per
[`decisions/w3-labelling.md`](../decisions/w3-labelling.md) and
[`decisions/w3-label-adjudication.md`](../decisions/w3-label-adjudication.md).
Escalation to a model-based matcher (L) was declined in
[`decisions/w3-escalation.md`](../decisions/w3-escalation.md) (delegated; P stays;
evidence `research/v2/results/w3-escalation-eval.md`, re-run with
`uv run python research/v2/w3_escalation/eval_escalation.py`). Context matching
plan (now built): `research/v2/W3-context-matching.md`.

* **What changes scores today:** **Policy P is live on all name-queried
  sources** (not redirects alone). Wikipedia redirect views count for a person
  only when the redirect title names exactly one person (uniqueness rule C2;
  `popindex/names/policy.py`). Impact on ranks:
  [`research/v2/results/w3-impact.md`](../research/v2/results/w3-impact.md).
* **GDELT (since b-g3-gdelt, merge `c4f3d69`):** names match only as whole
  entries of a GKG row's PERSONS list, through
  `popindex/names/policy.py::attribute_document`; an ambiguous alias needs
  exactly one candidate's P context term in the same row's PERSONS +
  ORGANIZATIONS (delegated details:
  [`decisions/w3-context-gdelt.md`](../decisions/w3-context-gdelt.md)). This
  closes red-team R2-8 a
  (`test_committed_gdelt_mononym_leak_closed`,
  `test_p_gdelt_rule_closes_namesake_and_substring`).
* **CC-News, Mastodon, Hacker News, Bluesky (since b-g3-text-sources, merge
  `c37aedf`):** same `popindex/names/policy.py` entry point; sample size N=100,
  Bluesky `sort=latest`, CC-News `<article>`/`<main>` else ±500 chars, Mastodon
  route (a), sample-and-scale
  `round(hitsTotal * passing / sampled)` marked `estimate` when sampled <
  hitsTotal
  ([`decisions/w3-context-sources.md`](../decisions/w3-context-sources.md)).
  Some historical days remain under v1 where committed caches hold no document
  text (METHOD.md, "W3 name matching"); live/refresh paths use P.
* **Measured precision / recall** (research tool, never imported by scoring):

```sh
uv run python -m popindex resolve-eval
```

Evaluates policies R (any alias), P (precision-first, the approved one) and B
(weighted split) on 320 hand-labelled mentions (`data/v2/labels/mentions.csv`;
1 `CANT_TELL` row held out) and writes
[`research/v2/results/w3-resolver-eval.md`](../research/v2/results/w3-resolver-eval.md)
(+ `.json`). Use `--out-md` / `--out-json` to write elsewhere. Committed result:

| Policy | Precision (95% CI) | Relative recall (95% CI) | Recall on shared names (n=104) |
|---|---|---|---|
| R | 65.2% [59.8, 70.2] | 84.2% [79.1, 88.2] | 62.5% [52.9, 71.2] |
| **P** (approved, live) | 82.3% [76.9, 86.6] | 78.9% [73.4, 83.6] | **50.0% [40.6, 59.4]** |
| B, weighted | 78.4% [73.3, 83.1] | 79.2% [74.0, 84.0] | 50.5% [40.6, 60.1] |

Intervals are Wilson (R, P) or a seeded bootstrap (B). **Disclosed:** P's relative
recall on shared-name rows (**0.50** [40.6, 59.4], n=104) is below the owner's 0.7
floor (Q2). Escalation to L was researched and **declined**
([`decisions/w3-escalation.md`](../decisions/w3-escalation.md)): on the 65 real
mentions of index people, P's recall is 0.80; an L proxy lowered that figure. The
floor is meant for a sealed test split (still owed); nothing in scoring uses it.
METHOD.md "W3 name matching" and `w3-resolver-eval.md` carry the full finding.
The resolver's parameters were written after the labels existed, so "fixed before
seeing the labels" is **not verified**; they are pinned by `parameters_sha256` in
`tests/v2/test_resolver.py`.

---

## Shared-bias audit (W8)

```sh
uv run python -m popindex audit-bias --out-dir /tmp/bias-audit
```

Read-only: never changes scores. Writes `bias-audit.md` + `.json` (default
directory `reports/`) comparing who the index ranks with UN population shares
and Pantheon gender/occupation shares (M1), how that moves when each platform
is removed (M2), whether platforms share the same tilt (M3), and monthly
series (M4). Method: `METHOD.md`, "Shared-bias audit". Committed report
([`reports/bias-audit.md`](../reports/bias-audit.md), **G-8 re-run 2026-11-14**
under live W4+W3+W1): top-100 total-variation distance by UN region ≈ 0.66
(US 36%, Anglo 67%, Asia under-represented); gender close to Pantheon
(TV ≈ 0.01); mean pairwise correlation of the platforms' gap vectors ≈ 0.990,
so the platforms share the same tilt. Gaps are informational only: no pass bar
([`decisions/w8-bias.md`](../decisions/w8-bias.md)).

---

## New sources (W2)

Each is one plugin in `popindex/sources/`, admitted with a kind and operator in
[`data/v2/sources.toml`](../data/v2/sources.toml) (review steps:
[`docs/admission.md`](admission.md)). Routes, terms and coverage: `METHOD.md`,
"Sources". Decision: [`decisions/W2-platforms.md`](../decisions/W2-platforms.md).

| Source | Kind / operator | What it counts | Data on this branch |
|---|---|---|---|
| `mastodon` | social_post_mentions / mastodon | distinct accounts using the name hashtag per day on mastodon.social (keyless) | from 2026-11-01; the API keeps ~7 days, so it grows only via the daily update |
| `ccnews` | news_mentions / commoncrawl | distinct Common Crawl News article URLs containing the full name per day (keyless) | one complete day, 2026-11-05; each day costs ~13 GB of streamed download |
| `naver` | consumption / naver | Naver DataLab relative search ratio | none; opt-in, needs `POPINDEX_NAVER_CLIENT_ID` / `POPINDEX_NAVER_CLIENT_SECRET` |
| `yandex` | consumption / yandex | Yandex Wordstat query counts | none; opt-in, needs `POPINDEX_YANDEX_OAUTH_TOKEN` |

`mastodon` and `ccnews` run in the default `update` and are scored on the
days they have data (outside the v1 window, so v1 results are unchanged).
`naver` / `yandex` are `opt_in` and `scored=False`: they run only with
`update --sources naver,yandex`, skip with a log line when keys are missing,
and do not enter scores until relative-ratio anchoring is decided. Offline check of the skip path (exits 0, prints
`naver: skipped (missing API credentials; …)`; needs a rule-D snapshot like
any update):

```sh
uv run python -m popindex update --offline --sources naver,yandex --date 2026-11-07
```
 Google
Trends (alpha) is not built: it has no public API schema. B4 platforms
(Dailymotion, Bilibili) need written permission; drafts for the owner are in
[`docs/v2/permission-requests.md`](v2/permission-requests.md).

---

## Owner-approved method changes

| Change | What it does | Decision |
|---|---|---|
| **W1 entry rule D, comparability C, pool A (quarterly)** | Anyone with a Wikipedia article in any language can enter; a rule-D snapshot is mandatory, else the update fails loudly (no fallback to the seed list). The fixed reference pool and the miss audit are built every run; `index.py` Step 2 ranks admitted sources against the pool in force on the day (N = 500, sample 500, K = 100 locked by delegated decision). | [`decisions/w1-universe.md`](../decisions/w1-universe.md), [`decisions/w1-pool.md`](../decisions/w1-pool.md) |
| **W4 kinds and weights (live)** | Each source declares a kind and operator at admission; each populated kind gets an equal share, split per operator, then per source; a lone-operator kind gets half a share. Adding sources never adds weight. | [`decisions/w4-weights.md`](../decisions/w4-weights.md), [`decisions/w4-single-operator-kind.md`](../decisions/w4-single-operator-kind.md) |
| **Exact-name admission (G-9)** | A source matches the kind registry by exact name only; a suffixed name does not inherit an admitted platform's slot. Unreviewed sources get weight 0. Multi-feed routes under one operator must each be admitted explicitly. | [`decisions/exact-name-admission.md`](../decisions/exact-name-admission.md) |
| **Operator rank signal (multi-source)** | Before the day blend, a multi-source operator contributes one rank signal from its sources' percentiles: trimmed mean dropping n // 3 from each end (n=2: mean of the pair; n=3: median). Restores split-under-floor absolute gain caps 11 and 5 after GDELT P without raising other red-team ceilings or breaking language-edition floors. Live one-source operators unchanged. | [`decisions/rt-split-floor-gain.md`](../decisions/rt-split-floor-gain.md) |
| **W4/W11 Definition** | `METHOD.md`'s Definition is the owner-approved draft (a), verbatim. | [`decisions/w4-weights.md`](../decisions/w4-weights.md) |
| **YouGov 0.598 under W4 accepted** | The frozen v1 YouGov check sits just below 0.60 under W4; the owner accepted it ("1 a") and confirmed 2026-11-14 ("yes 1a confirmed"). | [`decisions/w4-yougov.md`](../decisions/w4-yougov.md) |
| **v2 done definition** | v2 is done when everything is built and measured honestly; every failing pre-registered check is disclosed; a FAIL is a finding, not a blocker; never tune method to a benchmark. Owner accepted with "go". | [`decisions/v2-done.md`](../decisions/v2-done.md) |
| **Red-team re-pins under W4** | v1-era red-team numbers re-pinned with W4 design bounds asserted in the same test; no threshold loosened. | [`decisions/w4-redteam-repins.md`](../decisions/w4-redteam-repins.md) |
| **Month-end top-20 floor after P** | Index-130 target swapped under GDELT P (month_change #181 → #42), a target-selection artifact. Pump-D + withhold: median-by-month_change target keeps rank ≥ 20 + bottom-half sweep. Three-day: rank ≥ 20 + A3 not-top-10 on the hardest person of the bottom quartile by month_change (#59); sweep asserts top-20 for that whole quartile (best #27) and A3 for the bottom half; index-130 keeps every bound. Option B and every gain bound unchanged. | [`decisions/month-end-floor.md`](../decisions/month-end-floor.md) |
| **Month-end fix (option B)** | `month_change` = last 30 days' period score minus the 30 before, everywhere it is produced (CLI, `latest.json`, queries), so trends no longer depend on where a calendar month ends; a month-end pump moves `month_change` by at most the measured caps in `tests/redteam/test_r2_month_end_pump.py`. | [`decisions/redteam-fixes.md`](../decisions/redteam-fixes.md) |
| **Late-data fix (option b)** | Duplicate rows: last value wins (counted as `n_duplicates`). People present yesterday but absent today get `missing` rows, retried for 30 days, never scored as 0. | [`decisions/redteam-fixes.md`](../decisions/redteam-fixes.md) |
| **W3 name matching (policy P, redirects via C2)** | See [Name resolution](#name-resolution-w3). | [`decisions/w3-names.md`](../decisions/w3-names.md), [`decisions/w3-context-gdelt.md`](../decisions/w3-context-gdelt.md), [`decisions/w3-context-sources.md`](../decisions/w3-context-sources.md) |
| **W6 location lens** | Per-country attention with the same recipe (sum-then-rank). | [`decisions/W6-location.md`](../decisions/W6-location.md) |
| **Geo fixes (Q1 a, Q2 a, Q3 c)** | Press-only countries refused; unpublished countries dropped from regions; each country rank shows `n_people` and a DP-noise rank range. Press-geo hardening deferred. | [`decisions/W6-geo-fixes.md`](../decisions/W6-geo-fixes.md) |
| **W2 platforms (B2, B4)** | Key-gated `naver` / `yandex` built, inactive until keys; B4 permission letters drafted. | [`decisions/W2-platforms.md`](../decisions/W2-platforms.md) |
| **W7 events (E6 waiver)** | See [the event check](#expanded-pre-registered-event-check-popindexcheck_eventspy). | [`decisions/w7-events.md`](../decisions/w7-events.md) |
| **W5 update policies (delegated)** | Revisions: latest value wins (built). Wikipedia stays on REST until a route check passes (built). Headline publishes only days every active source has delivered (built; G-6). `data/raw/` untracked going forward (built; G-5); sha256 index in `data/v2/raw-cache-manifest.jsonl.gz`. | [`decisions/w5-update.md`](../decisions/w5-update.md) |
| **W8 bias audit (delegated)** | Audit compares top-100/1000 with UN population and Pantheon; informational only, never a score input. | [`decisions/w8-bias.md`](../decisions/w8-bias.md) |

Known open holes the approved fixes do not close (each has a test that records
the attack still working; see [`redteam/REPORT.md`](../redteam/REPORT.md)):
a mixed region with a press-only published country (G8r, e.g. `LU,FR`) and
press-geo outlet spam (G7).

