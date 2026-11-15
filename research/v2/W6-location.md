# W6: Location sources and per-country scoring

Status: research proposal for ROADMAP-v2.md W6 (location). No code changed. Written 2026-11-07;
sources re-fetched and probes repeated on the Cortex retry the same day (prior attempt failed only
on a judge/workspace-trust error, not on content). Every factual claim carries an inline marker
`[Sn]` that points to **Sources** at the end, where the supporting text is quoted. "Probe" means a
live request this researcher made on 2026-11-07; the request URL is the source. Anything not checked
is marked **unverified**.

Context: the owner approved the *direction* "PIndex #6" (country attribution via Wikimedia
per-country pageviews and GDELT source countries, plus a v2 contract beside the frozen v1
contract). `decisions/W6-location.md` says the scoring rule, the exact v2 contract text and any other
location source are **not** decided yet. This file prepares those decisions. It assumes nothing
about the answers.

## In one sentence

For any place (a country or a group of countries), add up each platform's located counts for that
place and then rank people exactly as the global index does, so a place's score depends only on the
attention inside it, and redrawing or renaming borders can never change anyone's score.

---

## 1. Which sources give location

### 1.1 Summary table

| Source | What "location" means | Granularity | Coverage | History | Access / licence | Rate limit / size | Noise / privacy floor | Fit |
|---|---|---|---|---|---|---|---|---|
| **Wikimedia DP per-country pageviews** | country of the **reader** (attention *from* B) | country × project × page × day, with Wikidata QID [S1][S7] | all countries except 16 "not published" [S1][S6] | 2015-07-01 onward, in 3 datasets with different mechanisms [S4] | keyless static TSV files [S7]. Licence: dumps.wikimedia.org Analytics datasets are CC0 [S8] (**unverified** that the same notice is mirrored on `analytics.wikimedia.org/published` itself; the files are the Foundation's Analytics release) | one file per day, ~17 MB [S7]. No API rate limit applies (static files) | Gaussian zCDP. Rows released only above 90/550/1000 by country risk tier. Per-device cap of 10 unique pageviews/day [S1][S5] | **Best**: per person, per reader country, daily, keyless |
| **Wikipedia language editions** (v1 per-article API, one call per sitelink) | language of the **edition**, not a place | edition × article × day | ~all editions | Dec 2007 (dumps) [S20]. v1 uses the REST API | keyless, CC0 [S8] | already in v1 | none (exact counts) | **Proxy only**: languages span countries (en.wikipedia: US, GB, IN… [S9]) |
| **GDELT DOC 2.0 `sourcecountry` / `timelinesourcecountry`** | country of the **news outlet** (press *in* B) [S10] | country × day (the v1 route already gets daily raw counts) | as monitored. Smaller press systems under-represented [S10] | rolling 3 months by default [S10]. The v1 script gets data from 2025-01-01 via explicit `startdatetime` (repo: `scripts/refresh_gdelt.py`) | keyless, "unlimited and unrestricted use", citation required [S11] | "one every 5 seconds" (probe [S12]) | none, but machine-translation and geocoding errors (**unverified** size) | **Good second source** for "press attention in B" |
| **GDELT GKG mentioned locations** (`V1LOCATIONS` / `V2ENHANCEDLOCATIONS`) | places **mentioned** in the article [S13] | country / ADM1 / city; FeatureID already in each `V1LOCATIONS` block [S13][S14] | global | GKG 2.0 since 2015 (**unverified** here) | same terms as GDELT [S11] | raw files every 15 min (**unverified** here) | aggressive extraction "may have a slightly elevated level of false positives" [S13] | **Wrong question**: tells where a story is *about*, not who paid attention |
| **Google Trends regions** | region of the **searcher** | country, ISO 3166-2 subregion [S17] | Google-using countries | API: rolling 1,800 days, up to 2 days ago [S17] | website: no official API. Official API is an alpha for a "quite small" set of approved testers [S18], still by application in Oct 2026 [S19] | website rescales 0–100 per request [S17] | sampled data [S16][S23]. Each point divided by region-time total searches, then scaled 0–100 [S15] | **Keyed, ask owner** (SPEC: no scraping around terms) |

### 1.2 Wikimedia differentially-private per-country pageviews

- **What it is.** Daily rows of `country, project, page_id, page_title, item_id (Wikidata QID),
  count` [S1]. The probe of the 2026-11-05 file shows exactly that shape, e.g.
  `Argentina AR es.wikipedia 327209 José_Mourinho Q79983 141` [S7]. Our `person_id`s are Wikidata
  QIDs (`data/reference/people.csv`), so a person's count in country B is a plain sum over their QID's
  rows across projects. **No name resolution is needed.** This is the only source here that joins on
  QID directly.
- **Granularity.** Country (ISO 3166-1 alpha-2 in the second column) × project × page × day [S1][S7].
  No subnational data.
- **History.** Three datasets [S4]: 2015-07-01 to 2017-02-08 (Laplace, scale 300, release threshold
  3500) [S3]; 2017-02-09 to 2023-02-05 (Laplace, scale 30, threshold 450) [S2]; 2023-02-06 to present
  (Gaussian zCDP) [S1]. The current and 2017–2023 historical releases include `item_id` (Wikidata
  QID) [S1][S2]; the pre-2017 release lists only `country, project, page_id, page_title, gbc` and has
  **no** `item_id` [S3], so a QID join needs an extra page_id/title map for that era. The v1 window
  (2025-01-01..2026-10-31) lies wholly in the current dataset, so there's no change of method inside
  it. Earlier backfills would cross two method breaks, and the release floor changes which people
  appear at all.
- **Freshness.** The directory listing has files through `2026-11-06.tsv`, modified
  2026-11-07 02:43 (probe [S7]). So the lag is about one day, which suits the daily update (W5).
- **Privacy mechanism and floors.** Only the first 10 unique pageviews per device per day count,
  via a client-side cookie [S5]. Noise is Gaussian zCDP with sensitivity 10. Rows are released only
  above **90** (lower-risk countries), **550** (medium) or **1000** (higher-risk) pageviews [S1].
  Only pages with >150 *global* pageviews that day enter the computation at all [S1]. The 95%
  error bounds are about ±36 (lower risk), ±177 (medium) and ±353 (higher risk) [S1]. Reported
  quality: "more than 95% of the counts has a relative error below 50% … the global spurious rate is
  below 0.01%, and below 3% for all but 3 countries" [S5]. The live README for the current release
  states the same ≥95% within 50% relative error bar, with spurious rate ≤0.05% and drop rate ≤0.5%
  [S1].
- **Coverage gaps (known bias).** No data at all for the 16 "not published" countries:
  Afghanistan, Belarus, China, Cuba, Eritrea, Hong Kong, Iran, Macao, Myanmar, North Korea, Russia,
  Saudi Arabia, Syria, Turkmenistan, Vietnam and Venezuela [S6]. Thirteen "higher risk" countries
  (e.g. Egypt, Pakistan, Türkiye, UAE) need ≥1000 views before a row appears [S6][S1], so
  only their most-read people show up. The 2026 protection list also names a "medium risk" tier
  (threshold 550) including Bangladesh, Ethiopia, Iraq and others [S6]. A person-country row exists
  only when that person is read a lot in that country, so in small countries the table is a short
  list of the top names. For everyone else the source says "absent", which the v1 rule scores as 0
  (lowest rank).
- **Unit.** These are *device-capped unique* pageviews [S5], not the raw pageviews v1's
  `wikipedia` source counts. Ranks inside a cell don't care about units (METHOD.md step 2). But
  summing the DP country rows does **not** reproduce v1's global Wikipedia count, so "Σ countries =
  v1 global" cannot hold exactly for Wikipedia (see §2).
- **Other biases.** Geolocation is by the reader's network location (**unverified** for this
  dataset; VPN users get assigned to the VPN's country). Wikipedia readership itself is skewed
  toward countries with high Wikipedia use (en.wikipedia's top reader countries in Dec 2020: US
  `views_ceil` 3,200,021,000, GB 868,568,000, IN 677,964,000 [S9]).
- **Access cost.** About 17 MB per day [S7]. 670 days of backfill is ~11 GB of download. Streaming
  each file and keeping only universe QIDs makes the committed snapshot tiny. This is the same
  "stream, never store" pattern the `ccnews` source uses (METHOD.md, Sources table). It's resumable
  per day, so it fits the 60-minute-attempt rule.
- **Related, weaker endpoints.** The pageviews REST API also has `top-by-country` (countries per
  project per month, bucketed) and `top-per-country` (top-1000 articles per country per day,
  `views_ceil` only) [S22][S9]. A top-1000 list doesn't give a count for every person, so it's
  not a per-person source.

### 1.3 Wikipedia language editions as a location proxy

- v1 already sums all editions per person. Splitting by edition gives a **language** breakdown at no
  extra cost.
- **Language is not location.** Wikimedia itself said "projects roughly map to languages … and
  countries and languages are very different. This is especially important for languages that are
  spoken in many countries, such as English, French, Spanish, Chinese" [S4]. en.wikipedia is read
  heavily in the US, GB, India, Canada, Australia, Germany and the Philippines [S9].
- One could apportion edition views to countries with each edition's country mix [S9], but that
  assumes every article's readers are spread like the edition's average. That's false exactly for
  the people we care about (a Nigerian musician on en.wikipedia is read disproportionately in
  Nigeria). **Unverified** at scale. It would also invent numbers, which the DP dataset makes
  unnecessary since 2015.
- **Verdict.** Useful as a separate **language lens** (scored with the same rule as places, §2). Not
  useful as a country source.

### 1.4 GDELT: source country and mentioned locations

- **Source country** filters "articles published in outlets located in a particular country", and
  `TimelineSourceCountry` "breaks coverage volume down by source country" [S10]. GDELT warns that
  "smaller countries with less developed media systems will necessarily be less represented" [S10].
  It also uses FIPS 10-4 country codes, not ISO [S13][S10], so a fixed crosswalk is needed (FIPS
  `UK` = ISO `GB`, etc.; the crosswalk is **unverified** here).
- **Meaning.** This is *press attention produced in B*, not *readers' attention in B*. It's a
  legitimate but different quantity. Domestic outlets in B cover A because B's audience cares,
  so it's a reasonable proxy, but it's a proxy.
- **Access.** Keyless, free for any use with citation [S11]. The API asks for "one every 5
  seconds" (probe [S12]; my probes were throttled, so I couldn't check whether
  `timelinesourcecountry` returns raw counts or shares: **unverified**). Cost estimate: one
  `timelinesourcecountry` call per person per window is ~210 × 5 s ≈ 18 min per window. The
  alternative, one `sourcecountry:XX` + `timelinevolraw` call per person per country, is ~210 × ~200
  × 5 s ≈ 58 h, so it's impractical without the bulk files.
- **Mentioned locations (GKG).** The codebook documents `V1LOCATIONS` as "a list of all locations
  found in the text" with type (1=COUNTRY … 5=WORLDSTATE) and "2-character FIPS10-4 country code",
  and notes an aggressive extractor "may have a slightly elevated level of false positives" [S13].
  **FeatureID is already part of each `V1LOCATIONS` block** (GNS/GNIS id or a textual country/ADM1
  code) [S13]. The enhanced field the codebook names `V2ENHANCEDLOCATIONS` is "identical to the
  V1LOCATIONS field with the primary exception of an extra field appended to the end of each
  location block after its FeatureID that lists the approximate character offset"; the V2.1 codebook
  also adds `Location ADM2Code` between ADM1 and latitude [S13]. (GDELT 2.0 file/BigQuery headers
  often label that enhanced column `V2Locations` — GDELT's own FeatureID crosswalk blog queries
  `SPLIT(V2Locations, ';')` [S14] — but that name does **not** appear as a field heading in the
  cited codebook.) GDELT recommends aggregating on FeatureID because names vary [S14]. This answers
  "where is the story about", not "where was attention paid". **Verdict:** not an attention-location
  source. Possibly useful later for name resolution (W3: a "John Smith" story set in Nigeria) —
  **unverified** idea.

### 1.5 Google Trends regions

- Trends data come from "a random, unbiased sample of Google searches" [S16]; Google's own FAQ also
  says "only a sample of Google searches are used" [S15]. "Each data point is divided by the total
  searches of the geography and time range it represents", then scaled 0–100 [S15]. The website
  rescales every request to 0–100 [S17]. Privacy noise can create one-off spikes on low-volume
  queries [S15].
- **Good news for our method.** Within one region-day cell, dividing every person's searches by the
  same regional total is a strictly increasing transform. So percentile ranks inside the cell are
  unchanged (METHOD.md step 2). The normalization that makes Trends awkward elsewhere doesn't hurt
  a rank-based index. The *website's* per-request rescaling isn't monotone across requests with
  different comparison sets, so only the API's "consistently scaled" values [S17] would be usable.
- **Access.** The official API (region + ISO 3166-2 subregion, 1,800 days, daily, up to 2 days ago
  [S17]) is an alpha open to a "quite small" set of testers [S18] and was still by application in
  October 2026 [S19]. SPEC.md: keyed or paid access → ask the owner, no scraping. **Not usable
  without an owner decision and an approved application.**

---

## 2. How to score per country without breaking the three criteria

### 2.1 What "arbitrage-free" must mean for places

Translating SPEC.md's "no inconsistent routes" to geography:

- **(G1) Partition invariance.** Splitting country B into B1 and B2 (or merging them, or relabelling
  a code) must not change the score of any region that contains all of B. Only regions that cut
  through B may change.
- **(G2) Consistent aggregation.** The score of a region R must be one fixed function of the
  attention inside R. It must not depend on how R was assembled (from countries, continents or a
  ready-made "Europe" bucket).
- **(G3) Bounded geo-pumping.** Fake attention routed through one small country (VPN, bot farm)
  must gain no more in any larger region than the same fake counts would gain anywhere else. In
  particular, small countries must not become cheap "rotten boroughs".
- **(G4) Time consistency.** Monthly-from-daily equals monthly-direct for every region (the v1
  property carried over).
- **(G5) Global index untouched by location games** unless the owner decides the global index is
  itself built from located data.

### 2.2 Options

**Option A: sum counts, then rank ("sum-then-rank").**
For region R (any set of country codes) and source s, the region count is
`v(s, d, p, R) = Σ_{c∈R} v(s, d, p, c)`. Then run the *unchanged* v1 pipeline (percentile per cell,
agreement/redundancy weights, daily mean, period average) on these region counts.

- G1 and G2 hold **exactly, by construction**. The pipeline only ever sees the summed counts.
  Any partition or relabelling of countries inside R leaves every sum identical, so every score is
  bit-for-bit identical. A region is just a set of codes.
- G3 holds. A pump in Iceland adds its fake counts to every region containing Iceland, the same as
  fake counts anywhere else. Inside Iceland alone it's rank-capped like any single-platform pump
  (METHOD.md step 2). Small countries get no extra vote.
- G4 holds because the period score is still the average of daily scores.
- **Simple.** It's the global idea restricted to attention from that place.
- **Scalable.** It needs zero changes to `popindex/index.py`. A thin wrapper filters, sums and hands
  ordinary v1 `Observation`s to `period_score`. A new located platform is one more plugin.
- Per-capita normalization is irrelevant. Dividing every person's count in B by B's population
  doesn't change ranks inside B.
- Cost: with only two located sources (Wikimedia DP, GDELT source country), a country index has
  m = 2, so one platform moves a person's country score by up to about half (METHOD.md step 4: about
  `1/m`). That's weaker protection than the global index's m = 6. Also, the DP floor means small
  countries list only their top names (§1.2).

**Option B: score each country separately, then take a weighted average of country scores.**
Global or regional = `Σ_c share_c · score_c`, with share = population, internet users or attention
share.

- **Breaks G1.** Counterexample with three people and q = r/(n+1). Country X (one unit) has counts
  A = 101, B = 100, C = 100 → q: A 0.75, B 0.375, C 0.375. Relabel X into halves X1 (A 101, B 50,
  C 60) and X2 (A 0, B 50, C 40), each with weight ½. Then A = (0.75 + 0.25)/2 = **0.5** and B =
  (0.25 + 0.75)/2 = **0.5** (C = 0.5). The same reality with a border drawn through it raises B from
  0.375 to 0.5 and drops A from first to a tie.
- **Breaks G3.** Every country's score carries its weight regardless of how much attention it
  holds. With equal country weights, a pump in a tiny country is worth as much as one in India. The
  weights themselves (population vs users) are a tunable choice an attacker or a lobby can aim at.
- **Upside.** "Average popularity across countries" rewards breadth, and some readers find that
  intuitive. The upside doesn't survive G1.

**Option C: treat each (platform, country) pair as its own source in the global index.**
E.g. `wikipedia@FR`, `wikipedia@DE`, … feed the global weights.

- This **is** the v1 "sub-source split" attack, done by us. The global index survives it only through
  the co-movement similarity rule (METHOD.md step 3, `sim_move` with a 0.1 floor). METHOD.md's Known
  limits says splits "carrying large *independent* daily noise … count partly as independent
  evidence". The current DP pipeline adds Gaussian noise "to each row of the dataset" [S1]; that
  per-row noise is the kind of independent daily noise the Known-limits note warns about, so country
  shards are a bad case for the co-movement defence (exact independence across countries is inferred
  from the mechanism, not a quoted guarantee).
- Countries become voters, so G3 fails like option B. Relabelling or splitting a country changes
  the number of voters, so G1 fails.
- Upside: no new code path. **Reject.**

**Option D: breadth metrics ("top-10 in N countries").**
Counting countries rewards splitting (G1 fails at once) and has a tunable cutoff (top-k). **Reject.**
At most show it as a descriptive, non-scoring column.

### 2.3 How the located scores relate to the global index

Option A gives a clean rule *inside* the located data: the **World** region of the location lens
is exactly the sum of all its countries (G2). The open question is whether the *headline global
index* must equal that World region.

- **A1: global index stays v1; location is a separate lens.** Global uses v1 sources and counts
  (unchanged, frozen contract). The located World is labelled "attention from located sources" and is
  documented as a different measurement. It can't equal v1 global for Wikipedia because the units
  differ (device-capped unique vs raw pageviews, §1.2) and 16 countries are missing [S6]. G5 holds
  completely: no geo game touches the headline ranking.
- **A2: global index redefined as the World region of the lens.** This gives strict additivity, but
  the headline loses Wikipedia readers in China, Russia, Iran and the 13 others, and loses every
  unlocated source (HN, Bluesky, Mastodon, CC-News). A fix is an explicit `unknown` bucket per source
  (= total − Σ located). For Wikipedia that bucket would mix units and can go negative from DP
  noise, so it's ill-defined. A2 would also be a method change to the frozen v1 definition.

### 2.4 Comparison

| Criterion | A (sum-then-rank) + A1 | A + A2 | B (average of country scores) | C (country shards) |
|---|---|---|---|---|
| Simple to say | yes | yes | yes | no |
| Zero core changes | yes | no (global inputs change) | no (new aggregator) | yes |
| G1 split/relabel | exact | exact | **fails** (worked example) | **fails** |
| G2 consistent aggregate | exact within lens | exact | fails | n/a |
| G3 small-country pump | bounded, no amplification | same | **amplified** | **amplified** |
| G4 monthly-from-daily | exact | exact | exact | exact |
| G5 headline safe from geo games | yes | no | no | no |
| Coverage gaps (16 countries) | only in lens | in headline | in headline | in headline |
| Pump bound inside one country | ~1/2 (m = 2) | ~1/2 | ~1/2 | n/a |

### 2.5 Smaller design points (each also listed as an owner question)

- **Weights per region.** Running the v1 pipeline on region counts recomputes the agreement and
  redundancy weights per region. That's simplest and keeps zero core change. The alternative is
  reusing the day's global weights for located sources, which keeps a small region's two-source
  weights stable but needs a core hook. Recommendation: recompute (zero core change).
- **Absent rows.** A person with no DP row in country B is "absent", scoring 0 there (v1 rule). This
  is uniform for everyone, so it's consistent. It also means the table can't distinguish "not read"
  from "read less than 90 times".
- **Excluded countries.** Never impute. Queries for the 16 not-published countries [S6] should
  return "no located data" rather than a ranking built only from GDELT.
  *Built since (b-geo-approved, owner decision `decisions/W6-geo-fixes.md`, "Q1 a, Q2 a, Q3 c"):*
  not-published countries are also dropped from mixed regions (`RU,FR` = `FR`); any country with
  no Wikimedia reader rows in the window is refused as "press only"; and each country rank is
  published with the number of people ranked and a DP-noise rank interval (Monte Carlo re-draws
  of Gaussian noise at the [S1] 95% half-widths 35.7 / 176.5 / 352.5). Press-geo hardening
  (distinct outlets, domain weighting) is deferred (Q3 c). Red-team record: redteam/REPORT.md
  R2-9 G5–G8.
- **Code system.** Use ISO 3166-1 alpha-2 for all places. Map GDELT's FIPS 10-4 [S13] through
  one frozen crosswalk committed as data.

---

## 3. What a v2 contract needs (alongside v1, never editing v1)

Proposed for owner review. **Nothing here is approved.** `decisions/W6-location.md` explicitly says
the contract text needs a later review.

1. **Types: new file `popindex/types_v2.py`, frozen at a new tag `contract-v2`.**
   - `LocatedObservation(person_id, source, date, value, location)`, a frozen dataclass.
     `location` is an ISO 3166-1 alpha-2 code, upper case. It could subclass v1 `Observation` with
     `location: str | None = None`, so v1 functions accept it, but then v1 scoring would silently
     sum located rows into a global count. A **separate class** with an explicit `.to_v1()` (drop
     location after summing) is safer. Owner question Q5.
   - `LocatedSource` protocol: `.name`, `.location_scheme = "ISO3166-1"`,
     `.fetch(person_ids, start, end) -> list[LocatedObservation]`. Discovered by a separate
     `geo_registry()`, so located-only sources (`wikipedia_geo`, `gdelt_geo`) never enter the v1
     `registry()` and the v1 global index stays bit-identical.
2. **Interface: `popindex/geo.py`.**
   `region_scores(observations, region: set[str], start, end) -> dict[person_id, float]` =
   v1 `period_score` on region-summed counts. Also `region_daily_scores(...)`. `popindex/index.py`
   is untouched.
3. **Frozen acceptance tests: `tests/acceptance_v2/`** (`tests/v2/` already holds W3 alias tests,
   so a distinct directory avoids mixing frozen and unfrozen tests):
   - *split invariance*: rewrite country `XX` rows into two new codes (random split of each count),
     and the score of the region containing both equals the original, exactly;
   - *relabel invariance*: a consistent permutation of codes leaves every region score unchanged;
   - *consistent aggregate*: World from countries equals World from a precomputed sum, exactly;
   - *v1 untouched*: adding any located source leaves `python -m popindex rank` output byte-identical;
   - *small-country pump*: a 1e6× pump in a one-country slice moves that country's rank to the top
     at most, and moves any larger region by no more than the same counts placed in any other
     country;
   - *unit-free*: per-capita scaling of one country changes nothing in that country's ranking;
   - *monthly-from-daily* for regions;
   - *no imputation*: a not-published country returns empty, not a GDELT-only ranking.
4. **CLI.** `rank --country FR`, `--region FR,DE,IT` (plus existing `--date/--month/--from/--to`),
   `history --person P --country FR`.
5. **METHOD.md.** One added sentence for the Definition, keeping it ≤120 words, e.g. "A country's (or
   any group of countries') ranking uses the same recipe on attention counted from that place."
6. **Red team (W9/W10) hooks.** Geo spoofing via VPN, small-country pumps, and DP-noise-sized
   "spurious row" injection. Each gets a test in `tests/redteam/`.

---

## 4. Recommendation

1. **Scoring rule: Option A (sum-then-rank) with A1 (global stays v1, location is a separate lens).**
   It's the only option where splitting, merging or relabelling countries provably changes nothing
   (exact, not approximate). It gives small countries no extra vote, keeps the headline ranking out
   of reach of geo games, and needs zero changes to `popindex/index.py`.
2. **Sources at launch:** Wikimedia DP per-country pageviews (reader country, daily, QID-joined,
   keyless) as the main located source, and GDELT `sourcecountry` as the second, labelled "press in
   country B". Both are inside the approved #6 direction.
3. **Not now:** GDELT mentioned locations (wrong question). Google Trends regions need an owner
   decision and an approved alpha application. Language editions only as a separate, optional
   "language lens" with the same rule.
4. **Contract:** separate `LocatedObservation` type, separate `geo_registry()`, frozen tests in
   `tests/acceptance_v2/`, new tag `contract-v2`. v1 files untouched.
5. **Honest caveats to publish with any country ranking:** two sources only (weaker pump bound),
   DP floors hide the long tail in small and higher-risk countries, and 16 countries have no reader
   data.

---

## Questions for the owner

Each question has options, trade-offs and a recommendation. The idea in one plain sentence is under
"In one sentence" at the top.

**Q1. How is a country's (or region's) score computed?**
- (a) *Sum-then-rank:* add up each platform's counts from that place, then use the global recipe.
  Splitting or renaming countries changes nothing, and small countries get no extra vote. Only two
  located platforms at first.
- (b) *Average of per-country scores* (weighted by population or users). It rewards breadth, but
  drawing a new border changes people's scores (worked example in §2.2), small countries become
  cheap to game, and the weights are a tunable choice.
- (c) *Each country as its own platform in the global index.* No new code, but it's the sub-source
  split attack done by us, and DP noise is the case v1's split defence handles worst.
- **Recommendation: (a).**

**Q2. Must the headline global ranking equal the sum of all countries?**
- (a) *No:* global stays exactly v1, and location is a separate lens whose "World" is the sum of its
  countries. Geo games can't touch the headline. The two "world" numbers differ and must be
  labelled.
- (b) *Yes:* global is rebuilt from located data. It's strictly additive, but the headline loses
  China, Russia, Iran and 13 other countries on Wikipedia, plus every platform without location,
  and it changes the v1 method.
- **Recommendation: (a).**

**Q3. Which location sources are in at launch?**
- (a) Wikimedia DP per-country pageviews only. Cleanest (reader location, QID join), but m = 1 means
  no cross-check inside a country.
- (b) (a) + GDELT source country, labelled "press in country B". m = 2, and both are in the approved
  #6 direction. Press location is a proxy for audience location.
- (c) (b) + Google Trends regions. Adds search intent (m = 3), but needs an alpha application and a
  key from the owner's Google account, and access isn't guaranteed.
- **Recommendation: (b) now. Decide (c) separately if the owner wants to apply for the alpha.**

**Q4. Should GDELT's "press in country B" count as attention in country B?**
- (a) Yes, as one of the platforms in the country score. More evidence per country, but it mixes
  "readers in B" with "journalists in B".
- (b) Only in a separate "press" view per country. It's purer, but each view then has one platform
  (m = 1).
- (c) Exclude.
- **Recommendation: (a), labelled clearly.** Domestic coverage follows domestic audience
  interest, and the second platform halves the single-platform pump bound.

**Q5. Shape of the v2 contract type.**
- (a) Separate `LocatedObservation` class with `.to_v1()` and a separate `geo_registry()`. No chance
  of located rows leaking into the v1 global count, at the cost of a little more code.
- (b) Subclass of v1 `Observation` with optional `location`. Drop-in compatible, but v1 scoring
  would silently sum located rows if one were registered in the v1 registry.
- **Recommendation: (a)**, frozen as tag `contract-v2` with tests in `tests/acceptance_v2/` (§3).

**Q6. Source weights inside a country: recompute per region, or reuse the day's global weights?**
- (a) Recompute: zero core change, but with two platforms the weights are less stable.
- (b) Reuse global weights: more stable, but needs a hook in `popindex/index.py`.
- **Recommendation: (a).**

**Q7. Countries without reader data (16 not published by Wikimedia).**
- (a) Return "no located reader data" for them. Honest, but leaves visible gaps.
- (b) Fall back to GDELT-only rankings. It covers them, but with a different meaning and m = 1.
- **Recommendation: (a)**, never impute.

**Q8. Add a "language lens" (per Wikipedia edition), scored by the same sum-then-rank rule?**
- (a) Yes, as an extra query (`--language es`). It's free, exact and has history to 2007, but
  language isn't place.
- (b) No. Keeps the product focused.
- **Recommendation: (b) for now.** Revisit after the country lens ships.

---

## Sources

- [S1] https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html. Fields:
  "country (excluding countries with a "not published" risk classification on the Country and
  Territory Protection List) … item_id (If existing, the cross-project Wikidata QID for the page …)
  … gbc (the differentially-private number of pageviews this page_id received)". "Noise type:
  Gaussian zCDP - Sensitivity: 10 unique pageviews … Ingestion threshold: 150 global pageviews …
  Release threshold: For lower risk, 90 pageviews. For medium risk, 550 pageviews. For higher risk,
  1000 pageviews. For lower risk countries, pageview counts are 95% likely to be within 35.7
  pageviews of the true value. For medium risk countries, the 95% confidence interval is 176.5
  pageviews. For higher risk countries, the 95% confidence interval is 352.5 pageviews."
- [S2] https://analytics.wikimedia.org/published/datasets/country_project_page_historical/00_README.html.
  "Noise type: Laplace - Noise scale: 30 - Privacy budget: epsilon = 1 - Ingestion threshold: 150
  global pageviews (from Wikimedia REST API) - Release threshold: 450 pageviews".
- [S3] https://analytics.wikimedia.org/published/datasets/country_project_page_historical_pre_2017/00_README.html.
  "Time range: 1 July 2015 - 8 Feb 2017 … Noise type: Laplace - Noise scale: 300 - Privacy budget:
  epsilon = 1 … Release threshold: 3500 pageviews".
- [S4] https://diff.wikimedia.org/2023/06/21/new-dataset-uncovers-wikipedia-browsing-habits-while-protecting-users.
  "projects roughly map to languages in the Wikimedia ecosystem, and countries and languages are
  very different. This is especially important for languages that are spoken in many countries, such
  as English, French, Spanish, Chinese, and more." … "the Foundation has released almost 8 years of
  pageview data, partitioned by country, project, and page … 1 July 2015 – 8 Feb 2017 … 9 Feb 2017 –
  5 Feb 2023 … 6 Feb 2023 – present".
- [S5] https://arxiv.org/html/2308.16298v3 (Wikimedia/Tumult Labs paper). "each day, we include the
  first 10 unique pageviews … if a user visits more than 10 distinct pages in a day, all pageviews
  after the 10th visits will not be included." "When noise is added to these zero counts, it is
  likely that they will end up with positive (though comparatively small) counts. We refer to these
  as *spurious* counts." "more than 95% of the counts has a relative error below 50%, the drop rate
  above 150 is below 0.1%, the global spurious rate is below 0.01%, and below 3% for all but 3
  countries."
- [S6] https://foundation.wikimedia.org/wiki/Legal:Country_and_Territory_Protection_List. "75 to 100
  — not published: For reasons of user and editor safety, the Wikimedia Foundation does not publish
  aggregated data about them." Not published: "Afghanistan, Belarus, China, Cuba, Eritrea, Hong Kong,
  Iran, Macao, Myanmar, North Korea, Russia, Saudi Arabia, Syria, Turkmenistan, Vietnam, and
  Venezuela." Higher risk: "Azerbaijan, Bahrain, Djibouti, Egypt, Nicaragua, Pakistan, Palestine,
  Sudan, Tajikistan, Türkiye, United Arab Emirates, Uzbekistan, and Yemen."
- [S7] https://analytics.wikimedia.org/published/datasets/country_project_page/ (probe 2026-11-07).
  Listing: `2026-11-05.tsv  2026-11-06 02:47  17M` and `2026-11-06.tsv  2026-11-07 02:43  17M`. First
  bytes of `2026-11-05.tsv`: `Argentina AR es.wikipedia 3094323 Juana_Viale Q9016209 90` …
  `Argentina AR es.wikipedia 327209 José_Mourinho Q79983 141` … `Australia AU en.wikipedia 1199173
  Samuel_Alito Q11138 196`.
- [S8] https://dumps.wikimedia.org/other/analytics/. "All Analytics datasets are available under the
  Creative Commons CC0 dedication." (Confirmed on the dumps Analytics index; the DP files themselves
  live under analytics.wikimedia.org/published, which does not repeat this notice on the directory
  page.)
- [S9] https://wikimedia.org/api/rest_v1/metrics/pageviews/top-by-country/en.wikipedia/all-access/2020/12.
  `{"country":"US","views":"1000000000-9999999999","rank":1,"views_ceil":3200021000},{"country":"GB",…"rank":2,"views_ceil":868568000},{"country":"IN",…"rank":3,"views_ceil":677964000},{"country":"CA",…"rank":4,"views_ceil":394251000}`.
- [S10] https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/. "SourceCountry. Searches for articles
  published in outlets located in a particular country … You can also use their 2-character FIPS
  country code". "TimelineSourceCountry … breaks coverage volume down by source country … smaller
  countries with less developed media systems will necessarily be less represented than larger
  countries". "By default the DOC API searches the last 3 months of coverage monitored by GDELT."
- [S11] https://www.gdeltproject.org/about.html. "all datasets released by the GDELT Project are
  available for unlimited and unrestricted use for any academic, commercial, or governmental use of
  any kind without fee." "any use or redistribution of the data must include a citation to the GDELT
  Project and a link to this web[site]".
- [S12] https://api.gdeltproject.org/api/v2/doc/doc?query=%22Taylor%20Swift%22&mode=timelinesourcecountry&timespan=2d&format=json
  (probe 2026-11-07, response body). "Please limit requests to one every 5 seconds or contact … for
  larger queries. All high-traffic users should switch to our ngrams dataset".
- [S13] https://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf
  (GKG codebook V2.1; supersedes the shorter V2.pdf for this field). "V1LOCATIONS … This is a list
  of all locations found in the text … The algorithm is run in a more aggressive stance here than
  ordinary in order to extract every possible locative referent, so may have a slightly elevated
  level of false positives." "Location Type … 1=COUNTRY … 2=USSTATE … 3=USCITY … 4=WORLDCITY …
  5=WORLDSTATE". "Location CountryCode. (text) This is the 2-character FIPS10-4 country code for
  the location." "Location FeatureID. (text OR signed integer) This is the numeric GNS or GNIS
  FeatureID for this location OR a textual country or ADM1 code" (so FeatureID is already inside
  `V1LOCATIONS`). "V2ENHANCEDLOCATIONS. … This field is identical to the V1LOCATIONS field with the
  primary exception of an extra field appended to the end of each location block after its FeatureID
  that lists the approximate character offset of the reference to that location in the text. … The
  only other modification from V1LOCATIONS is the addition of a single new field “Location
  ADM2Code” …". The codebook does **not** define a field heading named `V2Locations` (that name
  appears only in a Counts cross-reference note and in data/BigQuery headers — see [S14]).
- [S14] https://blog.gdeltproject.org/geographic-featureid-common-name-crosswalk. "we strongly
  recommend using the FeatureID field (drawn from the GNS/GNIS featureid) for all geographic
  analysis, since it resolves to the same unique identifier regardless of the name used in the
  text." The same post's sample BigQuery uses the file/BigQuery column name `V2Locations`
  (`REGEXP_EXTRACT(SPLIT(V2Locations,';'), …)`), which is the practical name of the enhanced
  locations column even though the codebook heading is `V2ENHANCEDLOCATIONS` [S13].
- [S15] https://support.google.com/trends/answer/4365533?hl=en. "While only a sample of Google
  searches are used in Google Trends, this is sufficient because we handle billions of searches per
  day." "Each data point is divided by the total searches of the geography and time range it
  represents to compare relative popularity. … The resulting numbers are then scaled on a range of 0
  to 100 based on a topic's proportion to all searches on all topics." "To protect your privacy, we
  incorporate statistical noise that includes small and random fluctuations that don't represent
  actual search behavior. … These apparent one-off spikes should not be interpreted as real search
  activity".
- [S16] https://newsinitiative.withgoogle.com/resources/trainings/basics-of-google-trends. "Google
  Trends data is pulled from a random, unbiased sample of Google searches, which means we don't have
  exact numbers for any terms or topics."
- [S17] https://developers.google.com/search/blog/2025/07/trends-api. "The API will provide
  consistently scaled search interest data, going back 1800 days (5 years), including daily, weekly,
  monthly, and yearly aggregations; it'll also offer geo restriction (region and sub-region)." "On
  the Trends website, the results are scaled from 0 to 100 every time you request data." "The data
  goes all the way up to just 2 days ago." "The API will offer region and subregion breakdowns, as
  defined in the ISO 3166-2 standard."
- [S18] https://searchenginejournal.com/google-trends-api-alpha-mueller-confirms-small-pilot-group/554078.
  "Google says the new Trends API is opening to a "quite small" set of testers at first, with access
  expanding over time." "Google's own announcement also describes access as "very limited" during the
  early phase."
- [S19] https://risingtrends.co/blog/google-trends-api (secondary source, 2026-10-08). "The official
  Google Trends API is still an alpha as of October 2026, 14 months after its July 2025
  announcement. Access is by application only".
- [S20] https://dumps.wikimedia.org/other/pageview_complete/readme.html. "Pageview complete is our
  best effort to provide a comprehensive timeseries of per-article pageview data for Wikimedia
  projects. Data spans from December 2007 to the present".
- [S21] https://phabricator.wikimedia.org/T267283. "because there are so many pages that get just a
  few pageviews and even an article with 0 pageviews would have a 3% chance of clearing 28 pageviews
  after noise, the resulting dataset is dominated by pageview counts that are not accurate." (Why
  the release floors in [S1] are high; context for the "absent = below floor" caveat.)
- [S22] https://github.com/mediawiki-utilities/python-mwviews/blob/main/src/mwviews/api/pageviews.py.
  `'top-by-country': 'https://wikimedia.org/api/rest_v1/metrics/pageviews/top-by-country',
  'top-per-country': 'https://wikimedia.org/api/rest_v1/metrics/pageviews/top-per-country'`; "Get
  top-1000 articles with highest pageview counts for a country (across all projects)".
- [S23] https://arxiv.org/html/2104.03065v3. "only a small sample of Google searches are actually
  used in Google Trends."

Repo references (not web sources): `METHOD.md` (steps 2–5, Known limits), `decisions/W6-location.md`,
`scripts/refresh_gdelt.py` (v1 uses `mode=timelinevolraw` with `startdatetime` from 2025-01-01),
`data/reference/people.csv` (QID person ids).

---

## Review

Citation and arbitrage audit of this file, 2026-11-07 (task `rv-w6-location`, attempt 2).
Focused re-check of every `[Sn]` against the live page/PDF; SPEC.md three criteria re-read for
§2. Prior attempt's Review row for [S13] incorrectly marked the GKG claim as supporting after a
wording fix that still mis-attributed the identity sentence to a non-existent codebook field
`V2Locations`.

### What was checked

| Source | Check | Result |
|---|---|---|
| [S1] current DP README | fields, Gaussian zCDP, floors 90/550/1000, ingestion 150, error bars, utility bars, "noise … to each row" | supports |
| [S2] historical README | Laplace scale 30, threshold 450, dates, `item_id` | supports |
| [S3] pre-2017 README | Laplace scale 300, threshold 3500; no `item_id` in feature list | supports |
| [S4] Diff blog | languages ≠ countries; three date ranges | supports |
| [S5] arxiv 2308.16298v3 | first-10 unique pageviews; ≥95% / spurious / drop metrics | supports |
| [S6] protection list | 16 not-published; higher-risk / medium-risk examples | supports |
| [S7] directory + TSV probe | ~17M daily files; sample QID rows | supports (prior probe; not re-downloaded this pass) |
| [S8] dumps Analytics | CC0 notice | supports; still **unverified** that `analytics.wikimedia.org/published` reprints CC0 |
| [S9] top-by-country Dec 2020 | US/GB/IN/CA `views_ceil` | supports |
| [S10] GDELT DOC 2.0 | SourceCountry / TimelineSourceCountry / FIPS / 3-month default | supports |
| [S11] GDELT about | unlimited use + citation | supports |
| [S12] DOC probe | "one every 5 seconds" | supports |
| [S13] GKG codebook | **Fail then fix:** V2.pdf / V2.1.pdf have **no** field heading `V2Locations`. Identity sentence ("identical to the V1LOCATIONS field with … an extra field") is about **`V2ENHANCEDLOCATIONS`**; the extra field is a **character offset after FeatureID**, and FeatureID is **already** in `V1LOCATIONS`. V2.1 also documents ADM2Code. | supports **after** re-source to V2.1 + rename/quote fix below |
| [S14] FeatureID blog | recommend FeatureID; sample SQL uses column name `V2Locations` | supports (practical column name; not a codebook heading) |
| [S15]–[S17] Trends | sample, 0–100 normalize, privacy spikes, 1800 days, ISO 3166-2 | supports |
| [S18] SEJ | "quite small" / "very limited" | supports |
| [S19] risingtrends | alpha Oct 2026, by application | supports (secondary) |
| [S20]–[S23] | Dec 2007 pageviews; Phab floor rationale; mwviews endpoints; Trends sample paper | supports |
| Scoring vs SPEC | A+A1: G1–G5 hold; B breaks G1 (worked example) and amplifies G3; C/D fail G1/G3 as stated; doc flags which options are **not** arbitrage-free | recommendation still sound |

### What was changed

1. **[S13] GKG locations (judge fail):** removed the false claim that codebook field `V2Locations` is "V1LOCATIONS plus FeatureID". Corrected §1.4, the summary-table row, and the [S13] quote block to use `V1LOCATIONS` + `V2ENHANCEDLOCATIONS`, state that FeatureID is already in V1, and that the extra field is a character offset (plus ADM2 in V2.1).
2. **Re-sourced [S13]** from `…Codebook-V2.pdf` to `…Codebook-V2.1.pdf` (same GDELT docs tree; V2.1 carries the fuller enhanced-locations text including ADM2).
3. **[S14]** quote extended to note that GDELT's own crosswalk blog queries the file/BigQuery column `V2Locations`, so the practical column name is attested without pretending the codebook defines that heading.
4. Prior attempt's Review row that marked [S13] "supports after wording fix" is superseded by this section (that earlier "fix" still misnamed the field and misstated the extra field).

### Remaining doubts

- Whether a successful `timelinesourcecountry` JSON payload is raw counts or shares remains **unverified** (throttled on probe [S12]).
- CC0 for the DP files themselves is inferred from dumps.wikimedia.org Analytics [S8]; the published directory page does not repeat the notice.
- Geolocation = reader network location / VPN assignment for this dataset remains **unverified** in-doc.
- Exact FIPS→ISO crosswalk table is still **unverified** here (needed before build).
- [S19] is a secondary commercial blog; primary access status is better taken from Google's own alpha page [S17].
- Option A's country lens with `m = 2` meets SPEC's *bounded* inflation only weakly (about `1/2` per METHOD.md step 4); the doc already flags that — not a citation error.
- Whether every GKG 2.0 mirror uses the header label `V2Locations` vs the codebook name `V2ENHANCEDLOCATIONS` is attested for BigQuery/[S14] SQL but not exhaustively for every CSV dump mirror.
