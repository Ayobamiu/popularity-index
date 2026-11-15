# Popularity Index v2 — workstream summary (W1–W11)

Plain status of each ROADMAP-v2 workstream: what was decided, what was built, what was measured, and what is still open. Figures match `research/v2/results/` and `reports/` as of **2026-11-14** unless noted. Owner-pending release items are listed once under **Owner-pending** and again under the matching workstream.

**Owner-pending (blocks “fully shipped”, not the disclosure bar in `decisions/v2-done.md`):** B2 API keys (Naver / Yandex); sending the B4 permission emails; B5 (TikTok / Meta); installing the daily scheduler on the owner machine; merging v2 to the release branch. (Mastodon / ccnews kind+operator admission signed off 2026-11-14, task `h-v2-signoff` — [`decisions/admission/mastodon.md`](../../decisions/admission/mastodon.md), [`decisions/admission/ccnews.md`](../../decisions/admission/ccnews.md).)

**Every failing pre-registered check (also in `METHOD.md` Known limits):**

| Check | Measured | Bar | Date | Notes |
|---|---|---|---|---|
| YouGov US Spearman (frozen v1 `validate`) | **0.5917** | ≥ 0.6 | live W4 + G-3 | **Owner-accepted** shortfall (`decisions/w4-yougov.md`); was 0.598 pre-GDELT-P; frozen test unchanged |
| LOPO mean ρ | 0.610 | ≥ 0.60 | 2026-11-14 | mean clears; overall **FAIL** because HN floor fails |
| LOPO hackernews mean ρ | **0.435** | ≥ 0.50 | 2026-11-14 | **FAIL** |
| YouGov UK Spearman | **0.588** (n=149) | ≥ 0.60 | 2026-11-14 | **FAIL** |
| Pantheon HPI Spearman | **0.367** (n=208) | ≥ 0.50 | 2026-11-14 | **FAIL** |
| Stability S1 median \|Δrank\| | **10.0** | ≤ 5 | 2026-11-14 | **FAIL** |
| Stability S2 unexplained jump rate | **0.236** (33082/140280) | ≤ 0.02 | 2026-11-14 | **FAIL** |
| W3 policy P recall_all (ambiguous) | **0.50** | ≥ 0.7 (owner Q2) | 2026-11-14 | disclosed; escalation declined; sealed-split re-test owed |

Per `decisions/v2-done.md` (owner `"go"`): a FAIL is a finding, not a release blocker; never tune the method to pass a check.

---

## W1 — Open universe

**Decided (owner):** entry rule D, comparability C, pool rule A refreshed quarterly, plus a published miss audit — [`decisions/w1-universe.md`](../../decisions/w1-universe.md). **Delegated:** N=500, sample 500 (region×field), K=100, Step 2 pool formula — [`decisions/w1-pool.md`](../../decisions/w1-pool.md).

**Built:** `popindex/universe/` (entry, surface, shortlist, pool, miss_audit, snapshot); wired into `python -m popindex update`; `index.py` Step 2 ranks admitted sources against the pool in force; committed pool versions under `data/v2/universe/pool/`; `scripts/build_reference_pool.py`.

**Measured:** committed 210 people all sit in every quarter’s pool, so scores stay bit-identical to pre-pool (`yougov_spearman` 0.598, `event_recall` 0.878 under live method). Red-team (2026-11-14): wiki-top spam admits 200/200; spam *inside* the pool drops every real score that day; joiners *outside* the pool move scores 0 (`logbook/rt-g9-attacks.md`).

**Still open:** pool-contamination defence (uncorroborated wiki-top / snapshot joiners in top-N); historical pool versions hold only the top-500 half (no rule-D snapshot for the stratified sample at bootstrap); owner merge of v2.

---

## W2 — More platforms

**Decided (owner):** B2 and B4 yes; keys “soon”; B5 “I will find out” — [`decisions/W2-platforms.md`](../../decisions/W2-platforms.md). Mastodon / ccnews kind+operator **signed off** 2026-11-14 (task `h-v2-signoff`, owner `"1a, 2a"`) — [`decisions/admission/mastodon.md`](../../decisions/admission/mastodon.md) (kind `social_post_mentions`, operator `mastodon`), [`decisions/admission/ccnews.md`](../../decisions/admission/ccnews.md) (kind `news_mentions`, operator `commoncrawl`).

**Built:** keyless plugins `popindex/sources/mastodon.py`, `ccnews.py`; key-gated opt-in `naver.py`, `yandex.py` (`POPINDEX_NAVER_*`, `POPINDEX_YANDEX_OAUTH_TOKEN`); registry rows in `data/v2/sources.toml`; B4 permission drafts in `docs/v2/permission-requests.md`. Commands: `python -m popindex update` (default includes mastodon/ccnews); `--sources naver,yandex` for keyed panels.

**Measured:** mastodon data from 2026-11-01; ccnews one complete day 2026-11-05; naver/yandex have no live data until keys (offline skip path exits 0).

**Still open:** B2 keys from owner; send B4 emails; B5 decision; Google Trends alpha (no public API schema).

---

## W3 — Names

**Decided (owner):** policy P, recall floor 0.7, Wikipedia redirects yes, change scores yes — [`decisions/w3-names.md`](../../decisions/w3-names.md); labeller B — [`decisions/w3-labelling.md`](../../decisions/w3-labelling.md); adjudication “not needed” — [`decisions/w3-label-adjudication.md`](../../decisions/w3-label-adjudication.md). **Delegated:** keep P, do not escalate to L — [`decisions/w3-escalation.md`](../../decisions/w3-escalation.md); GDELT context fields — [`decisions/w3-context-gdelt.md`](../../decisions/w3-context-gdelt.md); CC-News / Mastodon / HN / Bluesky sample and Mastodon route — [`decisions/w3-context-sources.md`](../../decisions/w3-context-sources.md).

**Built:** `popindex/names/` (aliases, policy, `attribute_document`); Wikipedia redirect views under uniqueness rule C2; **G-3 FIXED** — P on GDELT (merge `c4f3d69`, whole-entry PERSONS + row context; snapshot re-derived) and on CC-News / Mastodon / HN / Bluesky (merge `c37aedf`; live/refresh under P; sample-and-scale N=100 marked `estimate`). Commands: `python -m popindex resolve-eval`; impact via `scripts/w3_impact.py`.

**Measured (2026-11-14 / resolver tables; GDELT re-derive 2026-11-14):** policy P precision **82.3%**, relative recall **78.9%**; ambiguous recall_all **0.50** (< 0.7); recall_index **0.80** on real index-person mentions (`research/v2/results/w3-resolver-eval.md`, `w3-escalation-eval.md`). Redirect views: median +0.65% of main views; full-window Spearman before/after **0.99990** (`research/v2/results/w3-impact.md`). After P on GDELT: Lisa 495,850 → 1,301; offline yougov_spearman **0.5917** (owner-accepted shortfall); R2-8 a closed (`test_committed_gdelt_mononym_leak_closed`).

**Still open:** sealed-split re-test of recall_index; re-fetch ambiguous HN/Bluesky committed person-days and CC-News 2026-11-05 under P (historical honesty, METHOD.md); move `gdelt_geo` off v1 substring; bind social counts to stable IDs if handle-keyed attribution is ever used (stolen-handle finding).

---

## W4 — Kinds of counts and weights

**Decided (owner):** taxonomy (b), following as daily change, equal weight per populated kind, split per operator, prefer people counts, drop agreement factor, Definition draft (a), admission review / Bpin — [`decisions/w4-weights.md`](../../decisions/w4-weights.md). YouGov 0.598 under W4 accepted (“1 a”, confirmed 2026-11-14) — [`decisions/w4-yougov.md`](../../decisions/w4-yougov.md). **Delegated:** lone-operator kind half-share — [`decisions/w4-single-operator-kind.md`](../../decisions/w4-single-operator-kind.md); red-team re-pins — [`decisions/w4-redteam-repins.md`](../../decisions/w4-redteam-repins.md); month-end top-20 floor — [`decisions/month-end-floor.md`](../../decisions/month-end-floor.md). Related owner fixes: month-end B, late-data b — [`decisions/redteam-fixes.md`](../../decisions/redteam-fixes.md).

**Built:** `popindex/w4weights.py`, `popindex/kinds.py`, registry `data/v2/sources.toml`; `index.py` `WEIGHTING = "w4"` live for registry-admitted sources. Admission keys on exact name + operator (R2-10 suffix hole closed).

**Measured:** offline YouGov US Spearman **0.5917** after G-3 (169 people; was 0.598 pre-GDELT-P); month-end pump gain still inside design bound 3/30 (the two top-20 floors that failed after GDELT P are resolved: index 130 had swapped to a person already at month_change #42; pump-D keeps median-by-month_change rank ≥ 20 + bottom-half sweep; three-day restores rank ≥ 20 + A3 not-top-10 on the median by month_change (#22) and on the hardest person beyond the 3/30 design bound below #20 (#87), with the sweep asserting top-20 for that whole band (`rt-restore-month-end`); three-day pump can lift some bottom-half people to #11–#19 (disclosed), [`decisions/month-end-floor.md`](../../decisions/month-end-floor.md)). R2-10 C7–C9 weight **0** after operator fix.

**Still open:** none for the weighting recipe itself; residual weight-gaming / L4 backfill *content* pump noted in red-team (W9/W10).

---

## W5 — Daily update

**Decided (owner):** late-data option b — [`decisions/redteam-fixes.md`](../../decisions/redteam-fixes.md). **Delegated:** Q1 latest revision, Q2 untrack `data/raw/`, Q3 keep Wikipedia REST until route check, Q4 publish only days every source has delivered — [`decisions/w5-update.md`](../../decisions/w5-update.md).

**Built:** `popindex/update.py`, `popindex/storage.py`; vintages under `data/v2/vintages/`; CLI `python -m popindex update [--date|--offline|--sources|--as-of|--gaps]`; lag guard `_publishable_headline_day`; raw untracked + `data/v2/raw-cache-manifest.jsonl.gz`. Scheduling documented in `docs/daily-update.md` (cron / launchd); **no scheduler installed**.

**Measured:** offline headline waits for every covering source then advances (tests); CLI offline headline expectation `2026-10-31` for v1 sources; R2-6 backfill order bit-identical (2026-11-14).

**Still open:** owner installs the daily scheduler; fresh clones must re-download raw (or use fixtures).

---

## W6 — Research queries (date, period, location)

**Decided (owner):** PIndex #6 direction + v2 contract text “exactly as written” (“W6: a.”) — [`decisions/W6-location.md`](../../decisions/W6-location.md); geo fixes Q1 a, Q2 a, Q3 c — [`decisions/W6-geo-fixes.md`](../../decisions/W6-geo-fixes.md). **Delegated (Q4/Q8):** GDELT press in same country score; no language lens for now (same file).

**Built:** `popindex/queries.py`, `popindex/geo.py`, `popindex/sources_geo/`; `popindex/types_v2.py` + `tests/acceptance_v2/`; CLI `rank` / `history` with `--date`, `--from/--to`, `--month`, `--person`, `--country`, `--region`, `--format`, `--out`.

**Measured:** docs capture (2026-11-09, W4 live) e.g. 2026-09-15 top-1 Donald Trump 0.9899; month 2026-09 top-1 0.9889 (`docs/v2-tools.md`). Press-only countries refused; DP rank ranges printed. Red-team G7 / G8r still open (press-geo outlet spam; mixed region with press-only published country).

**Still open:** deferred press-geo hardening (Q3 c); Google Trends regions. (G-7 closed: annotated tag `contract-v2` exists on commit `2811798`, owner 1a via task `h-v2-signoff` 2026-11-14.)

---

## W7 — Stronger checks

**Decided (owner):** E6 waive for 2026-Q4 only; publish recall 0.92 labelled not-blind — [`decisions/w7-events.md`](../../decisions/w7-events.md). Thresholds fixed in `research/v2/W7-preregistration.md` before measuring. Done-definition: FAILs are findings — [`decisions/v2-done.md`](../../decisions/v2-done.md).

**Built:** `popindex/check_lopo.py`, `check_surveys.py`, `check_stability.py`, `check_events.py`; `data/reference/events_v2.csv` (200 rows), `yougov_uk.csv`, `pantheon.csv`. Commands: `python -m popindex.check_{lopo,surveys,stability,events}`.

**Measured (G-8 re-run 2026-11-14 under live W4+W3+W1):** see table at top. Event recall M2 **0.92** (184/200) **PASS** recorded / not re-measured; v1 `validate` event_recall **0.878** (36/41).

**Still open:** none as blockers; all FAILs stand as disclosed findings. Stability still uses 41-row v1 `events.csv` for S2 (wiring `events_v2` would not clear the 0.02 bar).

---

## W8 — Shared bias

**Decided (delegated):** both R1+R2 references, informational only, commit Wikidata attributes, top-100/1000, separate LOPO section, document China gap — [`decisions/w8-bias.md`](../../decisions/w8-bias.md).

**Built:** `popindex/audit_bias.py`; command `python -m popindex audit-bias --out-dir reports`.

**Measured (2026-11-14):** top-100 TV(region) ≈ **0.663** (US 36%, Anglo 67%); gender TV ≈ 0.008; mean pairwise platform gap Pearson ≈ **0.990** (`reports/bias-audit.md`). Informational; no pass bar.

**Still open:** R3 Wikidata-universe prior once open universe is fully populated; M5 location-lens bias cut once geo coverage grows; China Mainland source path (documented limit).

---

## W9 — Red team round 2 (untested v1 attacks)

**Decided (owner / delegated):** Sybil and noisy-split handled by W4 operator slots; month-end option B; late-data option b — [`decisions/redteam-fixes.md`](../../decisions/redteam-fixes.md), [`decisions/w4-weights.md`](../../decisions/w4-weights.md), [`decisions/w4-redteam-repins.md`](../../decisions/w4-redteam-repins.md).

**Built:** REPORT entries R2-1…R2-4 and matching `tests/redteam/` (`test_r2_sybil_swarm.py`, `test_r2_split_under_floor.py`, `test_r2_month_end_pump.py`, `test_r2_late_data.py`); re-test suite under live W4.

**Measured:** Sybil / split / month-end / late-data attacks closed by the approved fixes (tests assert defence). R2-6 backfill order **bit-identical**; staggered split **tau 1.0** under W4 (2026-11-14).

**Still open:** L4 backfill *content* pump residual; see W10 for discovery / alias / weight / geo holes still open. Acceptance 2026-11-14 also showed 3 fails in `test_r2_split_under_floor` (Wikipedia noisy split tau 0.823 vs pre-pool BOUND) — re-pin under live W1 pool owed (`logbook/b-summary.md`).

---

## W10 — Red team round 2 (new surfaces)

**Decided:** same W4 / W5 / W6 geo-fix decisions as above; R2-10 operator-keyed admission built under G-9 part 1.

**Built:** attacks + tests for discovery spam (R2-7), alias hijack (R2-8), weight gaming (R2-5 / R2-10), late data (R2-4), geo spoof (R2-9 / G4–G9); G-9 part 2: `test_r2_discovery_spam_built.py`, `test_r2_stolen_handles.py`, `test_r2_backfill_order.py`. Write-ups in `redteam/REPORT.md`.

**Measured (2026-11-14):** discovery spam → built universe **200/200**; pool spam drops real scores; live Bluesky stolen-handle **0** move; prospective handle-keyed takeover Weeknd #109→#93 (Swift #4→#51); R2-10 C7–C9 still closed (weight 0).

**Still open:** pool contamination defence; handle→stable-ID binding if handle-keyed counts ship; geo G7 / G8r; residual weight-gaming holes noted in REPORT.

---

## W11 — Definition (merged with W4)

**Decided (owner):** Definition draft (a) — the short Definition now in `METHOD.md` — [`decisions/w4-weights.md`](../../decisions/w4-weights.md) Q7 a. Live weighting is W4 (this workstream’s computation side).

**Built:** Definition text in `METHOD.md`; scoring path `popindex/index.py` + `w4weights.py` matches it for registry-admitted days.

**Measured:** same live-method figures as W4 / W7 (YouGov US 0.598 accepted; other W7 FAILs disclosed).

**Still open:** none beyond the shared owner-pending release list.
