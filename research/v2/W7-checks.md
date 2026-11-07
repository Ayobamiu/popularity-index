# W7 research: stronger checks and pre-registration

Task: `r-w7-checks` (researcher). Date: 2026-11-07. No code was changed.
Inputs read: `ROADMAP-v2.md` (W7), `SPEC.md` (Validation), `METHOD.md` (Validation),
`popindex/validate.py`, `popindex/sources/__init__.py`, `data/reference/events.csv` (41 rows),
`data/reference/people.csv` (210 people), `data/reference/yougov.csv` + `yougov_raw.jsonl`
(169 people), `data/reference/WINDOW` (2025-01-01..2026-10-31), `tests/acceptance/test_real_world.py`,
`logbook/2026-11-05-research-universe-yougov.md`, `research/sources.md`.

Every external claim has a URL in `## Sources` (cited as [S1], [S2], ...). Claims marked
**(local)** were measured in this repo or on live pages on 2026-11-07 with the command or probe
shown. Claims marked **(unverified)** have not been checked against a primary source.

Normative companion (thresholds and selection rules, committed before any measurement):
`research/v2/W7-preregistration.md`.

## The idea in one sentence

Check the index five independent ways — each platform's ranking is predictable from the other
platforms, big news moves scores, British as well as American surveys agree, the history books
agree, and quiet days stay quiet — with every pass mark fixed before measuring, so the index can
never be tuned to pass its own tests.

## What exists today (local facts)

* v1 validation is `popindex/validate.py::run()`, returning `n_people`, `yougov_spearman`,
  `n_events`, `event_recall`. The frozen acceptance test pins `yougov_spearman >= 0.6` and
  `event_recall >= 0.8` (`tests/acceptance/test_real_world.py`).
* Four source plugins: `bluesky`, `gdelt`, `hackernews`, `wikipedia` (auto-discovered by
  `popindex/sources/__init__.py::registry()`).
* `yougov.csv` covers 169 of the 210 people (US panel, `namespace:"us"`).
* `events.csv` holds 41 events over 41 distinct people and 21 countries — but skewed: politics
  19, sport 7, music 6, business 3, religion 3, literature 1, internet 1, tech 1, and **film_tv 0**
  despite film_tv being the largest universe field (48 people). Dates span only 2025-01-16 to
  2026-04-20, about a quarter of the 22-month window. Every row cites a Wikipedia Current Events
  day page (`portal_url`). **(local:** `collections.Counter` over the two CSVs**)**
* The v1 spike rule: the highest daily score within ±3 days of the event must clear the trailing
  30-day median by more than 0.03 (`popindex/validate.py::is_spike`, `METHOD.md` "Event spikes").

## Options

### A. Leave-one-platform-out (LOPO)

The idea: rebuild the index from all platforms except one, and ask whether it predicts the
held-out platform's ranking. This is the standard held-out-prediction pattern behind
leave-one-out cross-validation [S1], applied to sources instead of rows, and it directly tests
SPEC.md's "no inconsistent routes" clause.

* **A1 — Granularity.** (a) Whole-window: one Spearman per platform (4 numbers; hides
  instability). (b) Monthly: 22 numbers per platform; each month has enough observations per
  person to rank on. (c) Daily: 669 numbers per platform; daily counts on sparse sources
  (Hacker News mentions) are mostly ties, so daily rank correlations would be noise-dominated.
  Recommendation: **monthly**, the finest grain where every source still ranks most people.
* **A2 — Held-out target.** (a) The held-out source's monthly totals per person (raw values
  summed; 0 where absent). Simple, exactly "the held-out platform's ranking".
  (b) Its daily percentile maps averaged over the month. Reuses index machinery but bakes our
  own percentile transform into the target, weakening independence. Recommendation: **(a)**.
* **A3 — Aggregation and pass bars.** Candidates: mean over all (platform, month) cells; minimum
  over platforms of per-platform means; median. A pure mean lets one unpredictable platform hide;
  a pure minimum lets one noisy month fail everything. Recommendation: **both gates** — mean over
  cells ≥ 0.60 (SPEC.md's frozen survey bar, applied to cross-platform agreement) **and** every
  platform's monthly mean ≥ 0.50 (the large-effect threshold for correlations in Cohen's
  conventions [S4]), so no platform is entirely unpredictable from the rest.
* **A4 — People set and missing data.** Union of both sides' people with 0 where a side lacks the
  person (matches the index's own "absent = 0" rule, `METHOD.md` step 4). Cells with fewer than
  50 people are skipped and reported, so degenerate months can't pass or fail silently.
* Not optional: weights must be **recomputed without the held-out source**, since agreement
  weights depend on the source set (`METHOD.md` step 3). Scoring with frozen full-set weights
  would leak the held-out platform into its own prediction.

Spearman here and everywhere below is Pearson of average ranks with ties sharing a rank — the
definition `popindex/validate.py::spearman` already implements, matching the standard
rank-correlation definition [S2].

### B. Event recall on the expanded set

* **B1 — Spike rule.** (a) Keep the v1 `is_spike` rule unchanged. (b) Raise the 0.03 margin.
  (c) Require the peak to fall after (not just near) the event date. The frozen acceptance test
  pins recall ≥ 0.80 on `events.csv`, which the expanded file replaces in place — keeping the
  rule keeps v1 and v2 recall directly comparable, and the jump from 41 to ≥150 events tightens
  the test on its own (a 0.80 bar on 150 rows needs ≥120 hits). Recommendation: **(a)**.
* **B2 — Which rows count.** (a) All rows, as v1 does. (b) `primary`-role rows only. Secondary
  rows (11 of the current 41, e.g. a record broken *by someone else*) are genuinely weaker
  attention shocks, but excluding them after seeing which ones spike would be cherry-picking.
  Recommendation: **all rows count; primary-only recall is reported as a diagnostic** with no
  threshold (fixed in the pre-registration).

### C. YouGov UK

* **Access (verified live 2026-11-07).** The v1 US route works unchanged with a one-line host
  swap: fetching `https://yougov.co.uk/topics/entertainment/explore/public_figure/<Slug>` [S11]
  redirects to `https://yougov.com/en-gb/topics/public_figure/<Slug>`, whose server-rendered
  state carries the same `/rating_data/scores/` JSON (`fame`, `popularity`, `interviews`) and
  `"namespace":"uk"`. The UK ratings listing pages (e.g. [S10]) additionally print a
  "Data collection period" quarter label (currently "Third quarter of 2026"), which fixes the v1
  caveat that the quarter label was missing from page HTML. YouGov collects ratings data daily
  and publishes a quarterly average [S10].
* **Coverage (local).** The v1 slug-guessing procedure re-run against the UK host hits **148 of
  the 210 people** (all `namespace:"uk"`, all `/en-gb/` URLs; fame 14–98, interviews 908–3633).
  **(local:** `/tmp/yg_uk_sweep.py`, 1.5 s pacing, raw hits in `/tmp/yg_uk.jsonl`**)**. Name audit:
  146 of 148 YouGov entity names match the universe person exactly after normalisation; the two
  diffs are benign (`Kim Jong-un` vs `Kim Jong Un`; `Tenzin Gyatso` listed as `Dalai Lama`).
  28 misses have US rows (e.g. Zendaya, LeBron James) and may exist under UK slugs the guesser
  didn't try — the builder should retry them with wider variants before giving up. 7 hits
  (Mbappé, Zidane, Mo Farah, Tendulkar, Ninja, IShowSpeed, Lilly Singh) have no US row: the UK
  panel covers people the US one doesn't, which is precisely why W7 wants both.
* **Threshold.** Same instrument, same frozen SPEC bar: Spearman ≥ 0.60 over ≥100 covered people
  (148 clears the floor with headroom).

### D. Pantheon HPI (agreement with long-run fame)

* **What it is.** Pantheon (MIT Media Lab / Datawheel) ranks famous biographies by the Historical
  Popularity Index (HPI), which combines the number of Wikipedia language editions with
  pageview-based measures and an age adjustment; the construction is described in the data
  descriptor paper [S9] and the API field reference [S8].
* **Download (verified 2026-11-07).** The datasets page [S5] offers three Pantheon 2.0 person
  releases; the latest is the 2025 person dataset,
  `https://storage.googleapis.com/pantheon-public-data/person_2025_update.csv.bz2` [S6],
  12,354,476 bytes compressed, **126,582 rows** with columns including `wd_id`, `name`,
  `occupation`, `l` (language count) and `hpi`. **(local:** `curl` + `bzip2 -dc | head`**)**.
  Recommendation: use the 2025 release (latest full release overlapping our window).
* **Licence.** The permissions page [S7] licenses Pantheon under **Creative Commons
  Attribution-ShareAlike 4.0** [S13]. Compliance for the builder: keep the attribution and
  licence next to the derived file (`source_url` per row plus a header comment citing Yu et al.
  2016 [S9] and the CC BY-SA 4.0 URL). No owner decision needed: this is a standard
  attribution-compliant audit use, and survey/audit data never enters the score (ground rules,
  `ROADMAP-v2.md`).
* **Matching by Wikidata QID.** The file's `wd_id` column *is* the Wikidata entity ID (confirmed
  by the API identifier reference [S8]), so matching is an exact join on `person_id` — no fuzzy
  name matching and no new ambiguity. **Coverage (local): 208 of 210**; the only misses are
  Caitlin Clark and Kai Cenat, both recent-rise figures. **(local:** exact `wd_id` join in
  Python**)**
* **Threshold.** HPI measures long-run historical fame, a related but distinct construct from
  current attention, so the bar sits one step below the survey bar: Spearman ≥ 0.50 (Cohen's
  large-effect threshold [S4]) over ≥100 matched people.

### E. Stability (ranks shouldn't jump without events)

* **E1 — Level.** (a) Rank level: day-to-day changes in each person's rank. Matches the roadmap
  wording exactly and is unit-free. (b) Score level: day-to-day changes in daily scores.
  Recommendation: **rank level as primary** (what the roadmap asks for); score-level movement
  can be added later without changing these checks.
* **E2 — Unconditional vs event-conditioned.** Pure "ranks never move" would punish genuine
  event-driven jumps, so two complementary metrics: **jitter** (typical daily movement,
  unconditional) and **unexplained jumps** (large moves with no nearby event). Kendall's tau
  between consecutive days [S3] was considered as a single summary but rejected: one number
  can't separate healthy event response from noise.
* **Recommended metrics (fixed in the pre-registration).** Daily ranks over all 210 people
  (missing day = 0, `rank()` tie-breaks): **S1 jitter** = median |rank(d) − rank(d−1)| ≤ 5;
  **S2 unexplained jumps** = share of person-days moving > 20 ranks with no event for that
  person within ±7 days ≤ 0.02. The 5/20 values are ≈2.5%/≈10% of the 210-person list —
  day-to-day order should be near-static, with headroom for event-driven moves via the exemption.

### F. Expanded event set (≥150 events)

* **Discovery.** v1's route — crawling Wikipedia Current Events portal day pages [S12] and
  matching universe names — produced all 41 existing rows and stays the primary source. It
  cannot be the only source: the portal under-covers entertainment (film_tv has 0 of 41 events),
  so per-field quotas force supplementation with dated-news search for gap fields. Every
  supplementary row still needs a dated report from an established outlet; portal-less rows say
  so explicitly in `verification`.
* **Quotas (fixed in the pre-registration).** ≥150 rows total (existing 41 kept unchanged);
  ≥10 events for **every** field including film_tv; persons from ≥20 countries; ≥10 events per
  quarter (temporal spread — v1 covers only ~3.5 of 22 months); max 5 rows per person (no
  single-person domination); closed eligible-type list; mechanical discovery order with
  deterministic tie-breaks; documented exclusions (rumours, recurring slots, out-of-window
  dates). Selection happens before any measurement, with the file hash logged at freeze time.

## Recommendation

1. **LOPO:** monthly cells, held-out side = monthly raw totals, union-with-zero people set
   (skip cells under 50 people), weights recomputed without the held-out source; pass = cell
   mean ≥ 0.60 and every platform mean ≥ 0.50.
2. **Event recall:** keep the v1 spike rule and the frozen 0.80 bar on the frozen ≥150-row file;
   report primary-only and per-field recall as diagnostics.
3. **YouGov UK:** rebuild the v1 scraper against the `/en-gb/` pages (148/210 covered, quarter
   label available); pass = Spearman ≥ 0.60 over ≥100 people.
4. **Pantheon:** exact QID join against the 2025 person dataset (208/210 matched), CC BY-SA 4.0
   attribution kept with the file; pass = Spearman ≥ 0.50 over ≥100 people.
5. **Stability:** rank-level jitter (median ≤ 5) plus unexplained-jump rate (≤ 0.02 with the
   ±7-day event exemption); both must pass.
6. **Event set:** expand per the pre-registered quotas and closed discovery procedure; freeze and
   log the file hash before the first validation run.
7. The exact, normative version of all of the above is `research/v2/W7-preregistration.md`
   (committed 2026-11-07, before measurement). Thresholds change only by owner decision.

## Sources

* [S1] scikit-learn, `LeaveOneOut` cross-validator (held-out-prediction pattern):
  https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.LeaveOneOut.html
* [S2] SciPy, `scipy.stats.spearmanr` (rank correlation definition):
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html
* [S3] SciPy, `scipy.stats.kendalltau` (considered, not chosen):
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kendalltau.html
* [S4] CBU statistics wiki, Cohen (1988) conventions — correlation 0.1 / 0.3 / 0.5 as
  small / medium / large: http://imaging.mrc-cbu.cam.ac.uk/statswiki/FAQ/effectSize
* [S5] Pantheon data download page (2.0 releases 2019/2020/2025; 1.0 files; paper citation):
  https://pantheon.world/data/datasets
* [S6] Pantheon 2025 person dataset, direct download (12.4 MB bz2, 126,582 rows):
  https://storage.googleapis.com/pantheon-public-data/person_2025_update.csv.bz2
* [S7] Pantheon permissions (CC Attribution-ShareAlike 4.0): https://pantheon.world/en/data/permissions
* [S8] Pantheon API reference (`wd_id` = Wikidata entity ID; HPI/L field definitions):
  https://pantheon.world/en/data/api
* [S9] Yu et al. (2016), Pantheon data descriptor paper: https://arxiv.org/abs/1502.07310
  (linked from [S5]; cite as doi:10.1038/sdata.2015.75)
* [S10] YouGov UK ratings listing (methodology: daily collection, quarterly average; "Data
  collection period" label): https://yougov.co.uk/ratings/entertainment/fame/people/all
  (redirects to https://yougov.com/en-gb/ratings/people?sortBy=fame)
* [S11] YouGov UK per-person page pattern (verified: `namespace:"uk"`, embedded scores JSON),
  e.g. https://yougov.co.uk/topics/entertainment/explore/public_figure/Taylor_Swift
  (redirects to https://yougov.com/en-gb/topics/public_figure/Taylor_Swift)
* [S12] Wikipedia Portal:Current events (event discovery source, as in v1):
  https://en.wikipedia.org/wiki/Portal:Current_events
* [S13] Creative Commons Attribution-ShareAlike 4.0 licence:
  https://creativecommons.org/licenses/by-sa/4.0/
