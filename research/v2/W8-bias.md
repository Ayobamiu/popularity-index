# W8: Shared bias and reference distributions

Status: research proposal for ROADMAP-v2.md W8 (shared bias). No code changed. Written
2026-11-07. Every factual claim carries an inline marker `[Sn]` that points to **Sources** at the
end, where the supporting text is quoted. "Probe" means a live request this researcher made on
2026-11-07; the request URL is the source. Anything not checked is marked **unverified**. Local
composition counts from committed `data/reference/*.csv` are labelled **local measure** (reproducible
offline; not an external citation).

Context: ROADMAP W8 says every check can pass while every platform still over-represents the same
groups (English-speaking, Western, tech), and asks for (i) a bias audit of top-100/1000 composition
vs reference distributions, (ii) leave-one-platform-out movement of the ranking, (iii) tracking over
time, and (iv) research on how much W2 (non-Western/non-English platforms) and W6 (location) reduce
that bias. SPEC.md forbids using surveys to *compute* the score; they may only *audit* it. The v1
contract stays frozen.

## In one sentence

Publish a recurring, offline bias report that compares who sits in the top ranks (by field, gender,
region and language) with fixed external reference tables, and measure how much each platform moves
the ranking when removed — then cut shared bias by adding independent audiences (W2) and a location
lens (W6), never by bending the score toward a target mix.

---

## 1. Why shared bias is a separate failure mode

v1's platforms already agree enough to pass survey and event checks, but they largely watch the
**same kinds of people**:

| v1 source | Who it sees | Shared-skew risk |
|---|---|---|
| Wikipedia pageviews | readers of language editions; English is by far the largest edition (~7.26M articles vs ~3.16M German, ~2.79M French as of the fetched list) [S1] | geotagged Wikipedia content historically concentrated in Europe and North America (84% in a 2011 Oxford study summarised by MIT Technology Review) [S2]; editors carry "English Bias, a Western Bias, a gender bias towards males" [S3]; readers are ~two-thirds men across surveyed languages [S4] |
| GDELT DOC 2.0 | global online news, machine-translated across 65 languages [S5] | "smaller countries with less developed media systems will necessarily be less represented" [S5] |
| Hacker News | English-speaking tech / startup curiosity culture (guidelines: "good hackers", politics/sports/celebrities usually off-topic) [S6] | field skew toward tech; language English-only |
| Bluesky | public AppView search (v1) | English-heavy social crowd (audience demographics **unverified** here; treated as overlapping Western social media) |

Leave-one-platform-out (W7) and YouGov agreement only test **internal consistency** and one
survey's fame map. If Wikipedia, GDELT, HN and Bluesky all over-weight US/UK entertainment and
tech, LOPO Spearman stays high and YouGov (US/UK) still correlates — while Asia (~59% of world
population in 2023) and Africa (~18%) stay under-represented in the top ranks relative to people on
Earth [S7]. That is the W8 failure mode: **checks pass, shared skew remains**.

Pantheon itself is built from multilingual Wikipedia and still warns that Wikipedia contributors
are "not considered to be a representative sample of the world population" and carry English,
Western and male biases [S3]. HPI tries to correct English *pageview* dominance via non-English
views and multi-language presence [S20], but that does not undo geographic content inequality
documented elsewhere [S2][S21]. So agreeing with Pantheon HPI (W7 M4) is useful for *long-run fame*
but is **not** a geographic-fairness proof.

---

## 2. How to detect shared bias (offline, from committed data)

The audit is a **report**, not a scoring input. Inputs are already (or can be) committed under
`data/`: ranks from `python -m popindex rank`, `data/reference/people.csv`, Pantheon subset,
Wikidata attribute snapshots, and UN population tables. No live human labels.

### 2.1 Attribute table per person (frozen snapshot)

| Attribute | Source | Join key | Notes |
|---|---|---|---|
| Field | `people.csv` `field` | `person_id` | already committed (9 fields) |
| Country / region | `people.csv` `country` → UN M49 region bucket | ISO-2 | country is already there; region map is a fixed committed crosswalk |
| Gender | Wikidata `P21` (sex or gender) [S8] | QID = `person_id` | SPARQL endpoint [S9]. Probe 2026-11-07 returned male/female for sample QIDs. Snapshot the labels; do not call live in the daily score job |
| Occupation (fine) | Pantheon `occupation` / `industry` / `domain` [S10][S11] | `wd_id` | 208/210 matched in committed `pantheon.csv` |
| Language footprint | count of Wikipedia sitelinks, or share of pageviews by edition | QID | optional; language ≠ country [S12] |

**Local measure (2026-11-07) of the 210-person reference list:** US 57 (27%), Anglo-sphere
`US+CA+GB+IE+AU+NZ` = 105 (50%), a hand "Western Europe + Anglo + NZ/AU" set ≈ 67%, China 5,
India 10, Africa (NG+ZA+KE+ET+EG+…) 11. Fields: film_tv 48, music 41, sport 37, politics 27,
internet 17, literature 13, business 11, tech 9, religion 7. Pantheon occupations on the matched
208 skew to ACTOR (41) and SINGER (34). These numbers describe the *hand-picked v1 universe*, not
yet the open-universe top-1000 — W1 will change the base; the audit recipe stays the same.

### 2.2 Concrete audit metrics (all computable offline)

Fix the recipe **before** looking at pass/fail numbers (same spirit as W7 pre-registration).

**M1 — Composition vs reference (top-k).**
For k ∈ {100, 1000} (and for the full scored universe when W1 opens it):

- Share of people in top-k by: field, gender, country, UN region, Pantheon occupation/domain.
- Compare to each frozen reference distribution R (see §3) with:
  - **Absolute gap** per bucket: `p_top[b] − p_ref[b]`.
  - **Total variation distance** `TV = ½ Σ_b |p_top[b] − p_ref[b]|` (0 = identical, 1 = disjoint).
  - **Population-normalised presence** for countries: `(share in top-k) / (share of world pop)` [S7].
- Report separately for (a) the *eligible universe* composition and (b) the *top-k of scores*, so
  entry-rule bias (W1) is not confused with ranking bias.

**M2 — Platform leave-one-out sensitivity (shared-bias cousin of W7 LOPO).**
Rebuild ranks without platform i. Report:

- Spearman of full ranks vs leave-i-out ranks (how much the *headline* depends on i).
- Kendall-tau distance / fraction of pairwise order flips among the top-100.
- Change in M1 gaps when i is removed (does dropping HN shrink the tech share? does dropping
  Wikipedia shrink the Western share?).

If removing *any* one platform barely moves composition gaps, the remaining platforms still share
the skew — that is the smoking gun W8 wants. W7 LOPO asks "does the rest predict the held-out
platform?"; W8 asks "does removing a platform change *who* is over-represented?"

**M3 — Cross-platform agreement of demographic tilt.**
For each platform, take that platform's own top-100 (by its ranks alone) and compute M1 gaps vs the
same references. Then report the **mean gap vector** and the **pairwise cosine / correlation of gap
vectors**. High mean Western/male/tech gap *and* high correlation across platforms ⇒ shared bias.
Low correlation ⇒ platforms disagree on who they elevate (healthier for arbitrage-freeness and for
diversity).

**M4 — Time series.**
Commit one audit JSON/CSV per scored day (or week). Plot TV(region), TV(gender), US-share,
Anglo-share, tech+internet field share. No human input; the daily job only appends.

**M5 — Location-lens diagnostics (once W6 ships).**
Using Wikimedia DP per-country pageviews [S22][S13] and GDELT `sourcecountry` [S5], report top-k
composition *inside* selected countries/regions. This separates "global feed is Western" from
"Nigerian readers also prefer Western names" (self-focus is documented in Wikipedia readership
research [S4], Diff's Nigeria election example [S12], and geographic content research [S14]).

None of M1–M5 enter `period_score`. SPEC: surveys and external fame lists audit only [ROADMAP
ground rules; SPEC Validation].

---

## 3. External reference distributions to compare against

Use **more than one** reference. Each answers a different question; none is "ground truth popularity."

| ID | Reference | What it represents | Attributes | Access / licence | Fit for W8 |
|---|---|---|---|---|---|
| **R1** | UN World Population Prospects 2024, population by country (and UN regions) [S7][S15] | people on Earth | country, region; sex totals available in WPP sex files | official UN CSV / OWID-processed CSV [S7]; cite UN DESA | **Country/region fairness vs humanity.** Not a fame prior |
| **R2** | Pantheon 2.0 / 1.0 biographies (2025 person file: 126,582 rows; 1.0: 11,341 with >25 languages) [S10][S11][S16] | globally famous *biographies* that already cleared a multilingual Wikipedia bar | gender, birth country (modern borders), occupation / industry / domain, HPI, L [S3][S10] | CC BY-SA 4.0 [S17]; QID join via `wd_id` | **Fame-shaped** baseline. Corrects "our list is weirder than Wikipedia-fame", not "Wikipedia-fame is fair" |
| **R3** | Wikidata humans with ≥1 Wikipedia sitelink (W1 rule (b); ~4.85M) stratified by `P21` / `P27` / `P106` [S8][S18][S19] | the open-universe prior if W1 picks that rule | gender, citizenship, occupation | SPARQL [S9] or dump; snapshot required | **Universe prior.** Shows ranking distortion relative to who can enter |
| **R4** | Language-speaker / edition-size priors | linguistic attention capacity | language | Ethnologue cited by language-geography work [S14]; Wikipedia edition sizes [S1] | **Language lens**, not country |

**Do not use as score targets:** YouGov fame %, Pantheon HPI ranks, or population shares. ROADMAP:
surveys audit only. Baking R1–R4 into weights would create a tunable target an attacker (or we)
could aim at, and would violate "no human input in the daily index" if anyone retunes the target.

**Recommended default comparisons for the first report:** R1 (region/country) + R2 (gender +
occupation/domain) + R3 (once W1 universe exists). Always show R1 and R2 side by side: a top-100
that matches Pantheon but not population is "Wikipedia-famous shaped"; one that matches neither is
"our stack's private skew."

---

## 4. How much can W2 and W6 reduce the bias?

No end-to-end before/after measurement exists yet (W2 keyed platforms and W6 scoring still need
owner decisions). Bounds below are from fetched coverage facts + population arithmetic; treat
numerical "could close X%" lines as **order-of-magnitude envelopes**, not measured deltas.

### 4.1 W2 — adding platforms

| Bundle (from W2 research) | New audiences | Likely bias effect | Ceiling / hole |
|---|---|---|---|
| **(a) keyless now:** Mastodon tags + Common Crawl News | fediverse; multilingual news crawl separate from GDELT [W2] | Small. CC-NEWS overlaps the journalist audience (medium independence). Mastodon is small vs global population (**unverified** MAU beyond mastodon.social's ~272k cited in W2) | Does **not** reach China, Korea search, or Russia search |
| **(b) B2 keys:** Naver DataLab + Yandex Wordstat (+ Google Trends alpha) | South Korea search (~0.64% of world pop in 2023) [S7]; Russia search (~1.80%) [S7]; global search intent | **High value per cost for independence:** new *kind* of signal (search) and two non-Anglo regions W2 ranked as the cheapest W8-relevant fix | Population share of KR+RU ≈ 2.4% — cannot alone rebalance Asia (59%) |
| **(b) VK / YouTube / TikTok Research / Meta Content Library** | Russia/CIS social; global video; young short-video | Potentially large for age and format skew; TikTok/Meta need research eligibility [W2] | Still weak on Mainland China if Chinese apps stay out |
| **(c) infeasible now:** Weibo (~578M MAU cited in W2), Baidu Index, Douyin, Bilibili | China (~17.6% of world pop) [S7] | **Largest single geographic hole.** Without a lawful China source, shared under-weighting of Chinese-attention names is structural | Business-licence / no-public-API / crawl bans per W2 |

**Envelope.** Building only group (a) leaves W8 "stalled" on non-Western coverage (W2's own
wording). Approving B2 is the smallest step that adds measurable non-Western *search* audiences.
Even B2+VK cannot substitute for China-scale platforms: China alone is ~18% of humanity [S7], and
Wikimedia will not publish reader aggregates for China (and Russia) at all [S13]. So W2 can
**diversify signals and shrink English-tech dominance**; it cannot, with currently feasible
sources, make top-k country shares look like R1.

### 4.2 W6 — location

Wikimedia DP per-country pageviews give reader country × QID × day for most countries, but **16
"not published" countries** include China, Russia, Iran, Saudi Arabia, Vietnam, … [S13]. Higher-risk
countries need ≥1000 views before a row appears [S22]. GDELT source-country still under-represents
small media systems [S5].

| Location use | Effect on shared bias |
|---|---|
| **Diagnostic lens (W6 rec A1):** global score unchanged; per-country ranks reported beside it | Exposes whether the Western skew is global-feed artefact or also true inside IN/NG/BR reader slices. Does **not** by itself fix the headline |
| **Headline = located World (A2)** | Would drop Wikipedia readers in the 16 not-published countries from the headline and every unlocated source — W6 research rejects this for G5 / coverage [W6] |
| **Language editions as geo proxy** | Weak: languages span many countries; Wikimedia says countries ≠ languages [S12] |

**Envelope.** W6 is necessary to *see* geographic skew at reader resolution and to answer research
queries, but with A1 it reduces headline shared bias only indirectly (by guiding which W2 sources
to add). It cannot recover China/Russia Wikipedia readers that the Foundation withholds [S13].

### 4.3 Combined expectation (qualitative)

1. **Biggest feasible cut to English-tech shared skew:** W2-B2 (+ later VK/YouTube) so the weight
   vector is no longer "Wikipedia + Western news + HN + Bluesky."
2. **Biggest remaining structural gap:** Mainland China attention (population + blocked DP +
   infeasible APIs).
3. **W6:** large diagnostic gain; small direct headline gain under A1.
4. **W1 open universe:** can worsen or improve composition gaps depending on entry rule; audit M1
   must always split universe vs top-k (W1 already notes Wikipedia under-covers Africa relative to
   North America in sitelinked humans — inherit that prior).

A measured before/after belongs in a later builder task once B2 and/or location data exist: re-run
M1–M3 on the same window with/without the new sources and commit the JSON diffs.

---

## 5. Options (method / product) with trade-offs

| Option | Idea | Pros | Cons | SPEC / arbitrage |
|---|---|---|---|---|
| **A. Report-only audit (M1–M4)** | Commit a bias report beside ranks; no score change | Matches ROADMAP build text; offline; no contract edit; tracks time | Does not *reduce* bias by itself | Safe. Recommended core |
| **B. Diversity-aware platform weights** | Up-weight platforms whose top-k demographic gaps anti-correlate with the current mix | Could shrink shared skew in the headline | Tunable; invites gaming by adding a "diverse-looking" sock farm; changes Definition | **Fails** simple + arbitrage-free without a pre-registered, non-targetable rule — and still needs owner approval |
| **C. Hard quotas / re-ranking toward R1 or R2** | Force top-k toward population or Pantheon shares | Looks fair on the dashboard | Not "attention across platforms"; human-chosen targets; inconsistent with open equal chance | **Reject.** Violates SPEC idea and ROADMAP "surveys audit never compute" |
| **D. Reduce bias only via sources + lenses (W2/W6) while A runs** | Add independent audiences; publish location/language lenses; keep global method | Aligns with scalable plugin model; no core score twist; measurable with M1–M3 | Slow; China hole remains; needs owner keys for B2 | Best fit to three criteria |
| **E. Replace headline with Pantheon-blended score** | Mix attention score with HPI | Strong long-run stability | Static Wikipedia fame dominates; English/Western editor bias [S3]; not daily attention | **Reject** for the live index (HPI stays W7 audit only) |

---

## 6. Recommendation

1. **Build A now (no method decision required for the report shape):** an offline `bias_audit`
   artefact from committed ranks + attribute snapshots, implementing M1–M4. Thresholds for "alert"
   bands are an owner choice (Q2); until then print gaps without fail/pass.
2. **Do not implement B, C or E** unless the owner explicitly changes the Definition after a human
   task.
3. **Pursue D in parallel:** treat W2-B2 (Naver + Yandex + Trends application) as the primary
   *reduction* lever for shared English/Western/tech skew; treat W6 A1 location as the primary
   *diagnostic* lever. Re-measure M1–M3 after each new source lands.
4. **Freeze references R1+R2 (+R3 when W1 lands)** as committed files under `data/reference/` with
   retrieval dates and licences (UN citation; Pantheon CC BY-SA attribution already started in
   `pantheon.meta.json`).
5. **Attribute snapshot:** one-time Wikidata pull of `P21`/`P27`/`P106` for the universe, committed
   beside `people.csv` — used only by the audit.

### In one sentence

(See heading above.)

---

## 7. Questions for the owner

Method changes and product gates that this research cannot assume:

**Q1. Reference mix.** Compare top-k to (a) UN population R1 only, (b) Pantheon R2 only, or
**(c) both R1 and R2 every time** (recommended)?

**Q2. Audit severity.** Should extreme TV gaps (a) be informational only, (b) warn in CI, or
(c) fail acceptance? Recommendation: **(a)** until two post-W2 measurements exist; then consider
(b) with pre-registered bands.

**Q3. Gender and citizenship in-repo.** OK to commit a Wikidata-derived attribute table
(`P21`/`P27`/`P106`) for audit joins? (Recommended yes; audit-only; not a score input.)

**Q4. W2-B2 keys.** Approve Naver DataLab + Yandex Wordstat (+ Trends alpha application) as the
first bias-reduction platform add, per W2? (Recommended yes for W8.)

**Q5. W6 lens vs headline.** Confirm location stays a separate lens (A1) so geo gaps diagnose but
do not rewrite the global score? (Recommended yes; matches W6 research.)

**Q6. Top-k definition under open universe.** When W1 grows past thousands of people, is top-1000
enough for M1, or also top-1% / top-5000? Recommendation: **top-100, top-1000, and top-1%** once
n > 100k.

**Q7. Shared-bias vs W7 LOPO.** Keep W8 M2 as a separate report section (composition movement), not
a second pass/fail bar on Spearman prediction? (Recommended separate.)

**Q8. China gap acceptance.** With Weibo/Baidu/Douyin infeasible, is a standing documented hole
("no Mainland China attention source") acceptable for v2, or must a paid/partner path be pursued
before calling bias work done? Recommendation: **document as known limit**; do not block v2 on an
infeasible API.

---

## 8. What later tasks must know

- Audit code is a **builder** task after Q1–Q3; it must not edit `tests/acceptance/` or
  `popindex/types.py`.
- Measured W2/W6 bias reduction needs a **follow-up research or builder note** with before/after
  M1–M3 JSON once those sources exist — this file only gives envelopes.
- Do not feed R1–R4 into `period_score` without a recorded `decisions/` answer.
- Pantheon remains CC BY-SA 4.0; derivative attribute joins must keep attribution [S17].

---

## Sources

- [S1] https://en.wikipedia.org/wiki/List_of_Wikipedias — "As of November 2026, Wikipedia articles
  have been created in 364 editions, with 348 currently active". Table (fetched): English
  `7,260,793` articles; German `3,164,307`; French `2,788,628`; Spanish `2,148,516`; Russian
  `2,127,682`; Chinese `1,564,985`.
- [S2] https://www.technologyreview.com/2013/10/22/175674/the-decline-of-wikipedia/ — "Another 2011
  study, from the University of Oxford, found that 84 percent of entries tagged with a location were
  about Europe or North America. Antarctica had more entries than any nation in Africa or South
  America."
- [S3] https://www.nature.com/articles/sdata201575 (Yu et al., Pantheon 1.0 data descriptor) —
  Abstract: dataset of "11,341 biographies present in more than 25 languages in Wikipedia" with
  "manually verified demographic information (place and date of birth, gender)" and occupation
  taxonomy; HPI combines L, time since birth, and page-views. Limitations: "Wikipedia editors have
  an English Bias, a Western Bias, a gender bias towards males, and they tend to be highly educated
  and technically inclined. They are also more prevalent among developed countries with Internet
  access." Place of birth uses "present day political boundaries."
- [S4] https://arxiv.org/html/2007.10403 (Johnson et al., Global gender differences in Wikipedia
  readership) — "global online survey of 65,031 readers"; "women are underrepresented among readers
  of Wikipedia"; "Across 16 survey populations, men represent approximately two-thirds of Wikipedia
  readers on any given day"; "women tend to read relatively more biographies of women than men do,
  whereas men tend to read relatively more biographies of men than women do."
- [S5] https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ — "search across all 65 machine
  translated languages"; `TimelineSourceCountry`: "smaller countries with less developed media
  systems will necessarily be less represented than larger countries with massive local press
  output."
- [S6] https://news.ycombinator.com/newsguidelines.html — "On-Topic: Anything that good hackers
  would find interesting"; "Off-Topic: Most stories about politics, or crime, or sports, or
  celebrities, unless they're evidence of some interesting new phenomenon."
- [S7] https://ourworldindata.org/grapher/population-unwpp?tab=table&time=latest and CSV probe
  `https://ourworldindata.org/grapher/population-unwpp.csv?v=1&csvType=full&useColumnShortNames=false`
  (2026-11-07) — Data source stated as "UN, World Population Prospects (2024)"; citation "United
  Nations, Department of Economic and Social Affairs, Population Division (2024). World Population
  Prospects 2024, Online Edition." 2023 totals from CSV: World `8,091,734,933`; Asia
  `4,776,659,631` (~59.0%); Africa `1,479,690,254` (~18.3%); Europe `746,948,109` (~9.2%); North
  America `608,770,547` (~7.5%); United States `343,477,330` (~4.2%); China `1,422,584,930`
  (~17.6%); India `1,438,069,597` (~17.8%); Russia `145,440,502` (~1.8%); South Korea `51,748,744`
  (~0.64%).
- [S8] https://www.wikidata.org/wiki/Property:P21 — "sex or gender" / "sex or gender identity of
  human or animal"; main values include male (`Q6581097`) and female (`Q6581072`).
- [S9] https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service — SPARQL endpoint
  `https://query.wikidata.org/sparql`; "extract any kind of data, with a query composed of logical
  combinations of triples." Probe 2026-11-07 with `wdt:P21` on sample QIDs returned gender labels.
- [S10] https://pantheon.world/en/data/api — Person fields include `wd_id` (Wikidata entity ID),
  `occupation`, `HPI`, `L` (language-edition count); Country fields include `region` (UN region) and
  `continent`.
- [S11] https://pantheon.world/data/datasets — "2025 Person Dataset: A bzip compressed comma
  delimited file containing a row of data per person found in the Panthon 2.0 version released in
  2025." (Local meta already records 126,582 rows at the GCS URL used by W7.)
- [S12] https://diff.wikimedia.org/2023/06/21/new-dataset-uncovers-wikipedia-browsing-habits-while-protecting-users/
  — "projects roughly map to languages in the Wikimedia ecosystem, and countries and languages are
  very different. This is especially important for languages that are spoken in many countries, such
  as English, French, Spanish, Chinese, and more." Nigeria election example: Tinubu 5th in Nigeria
  on en.wikipedia that day but 850th globally. "almost 8 years of pageview data, partitioned by
  country, project, and page."
- [S13] https://foundation.wikimedia.org/wiki/Legal:Wikimedia_Foundation_Country_and_Territory_Protection_List
  — "75 to 100 — not published: … the Wikimedia Foundation does not publish aggregated data about
  them." Not published (2026): "Afghanistan, Belarus, China, Cuba, Eritrea, Hong Kong, Iran, Macao,
  Myanmar, North Korea, Russia, Saudi Arabia, Syria, Turkmenistan, Vietnam, and Venezuela."
- [S14] https://internetlanguages.org/numbers/wikipedia-language-geography-en/ (Dittus & Graham) —
  English Wikipedia "places a strong emphasis on places in Europe and North America" while "Central
  and South America, Africa, and Asia are comparatively content-sparse"; Mandarin, Hindi, Arabic,
  Bengali, Indonesian Wikipedias are "relatively underrepresented" vs speaker populations;
  Ethnologue used for speaker estimates.
- [S15] https://population.un.org/wpp/ — "The 2024 Revision of World Population Prospects is the
  twenty-eighth edition of official United Nations population estimates and projections"; "population
  estimates from 1950 to the present for 237 countries or areas"; CSV bulk download recommended for
  advanced users.
- [S16] https://arxiv.org/abs/1502.07310 — Pantheon 1.0 abstract: "11,341 biographies present in more
  than 25 languages"; enriched with gender, birth place/date, occupation taxonomy; L and HPI as
  popularity measures.
- [S17] https://pantheon.world/en/data/permissions — "If you use the Pantheon dataset, please cite:
  Yu, A. Z., et al. (2016). Pantheon 1.0… doi: 10.1038/sdata.2015.75." Licence deed:
  https://creativecommons.org/licenses/by-sa/4.0/ — "Attribution-ShareAlike 4.0 International";
  "Share — copy and redistribute… Adapt — remix, transform…"; "Attribution — You must give
  appropriate credit… ShareAlike — If you remix, transform, or build upon the material, you must
  distribute your contributions under the same license as the original."
- [S18] https://www.wikidata.org/wiki/Property:P27 — "country of citizenship" / "the object is a
  country that recognizes the subject as its citizen."
- [S19] https://www.wikidata.org/wiki/Property:P106 — "occupation" (Wikidata property for person
  occupations; used to stratify R3). Page fetched 2026-11-07; datatype Item.
- [S20] https://pantheon.world/data/faq — HPI "attempts to correct for the internet's English bias.
  By using non-English page views, and giving a premium to biographies that have a presence in
  multiple languages… HPI tries to move away from a ranking dominated by English pageviews."
  Biographies require "presence in more than 15 language editions of Wikipedia" in current Pantheon.
- [S21] https://en.wikipedia.org/wiki/Geographical_bias_on_Wikipedia — summarises OII findings
  including the 84% Europe/North America geotag concentration and Africa under-representation
  (secondary pointer; primary quote used above is [S2]).
- [S22] https://analytics.wikimedia.org/published/datasets/country_project_page/00_README.html —
  fields include country "excluding countries with a 'not published' risk classification",
  `item_id` (Wikidata QID), `gbc` (DP pageviews); release thresholds 90 / 550 / 1000 by risk tier;
  "Noise type: Gaussian zCDP"; "Sensitivity: 10 unique pageviews."

**Also relied on (same-repo research, not re-fetched as authority for new external facts):**
`research/v2/W2-platforms.md` (platform feasibility groups a/b/c; B2 recommendation for Korea/Russia
search); `research/v2/W6-location.md` (sum-then-rank + A1; 16 not-published interaction with
headline); `research/v2/W7-checks.md` (LOPO and Pantheon HPI as validation, not fairness proofs);
`ROADMAP-v2.md` W8; `SPEC.md` three criteria and survey-as-audit rule.
