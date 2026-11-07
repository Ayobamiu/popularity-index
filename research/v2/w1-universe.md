# W1 research: open-universe entry rules and score comparability

Task: ROADMAP-v2.md W1 [3]. The owner's aim: "everyone has equal chance to be #1 on the list if the world agrees that they are famous" [3]. This must hold under SPEC.md's three criteria: simple, scalable, arbitrage-free [1]. Status: **research only**. Nothing here changes code, METHOD.md or the Definition. Every method change below needs the owner's decision.

Measurements were taken on 2026-11-07. Each one states the exact command or query. Scripts: `research/scripts/w1_measure_top.py` (top lists) and `research/scripts/w1_iia_toy.py` (universe-dependence check).

## One-sentence idea

Anyone with a Wikipedia article in any language is on the list from day one, and each person's score compares their attention with a fixed, published panel of people, so newcomers (real or spam) can never move anyone else's score.

## Entry rules

All three rules are mechanical: the same test applies to everyone and no editor picks names.

### (a) People a platform surfaces itself

**What it is.** Each day, admit every human that a platform puts on its own "most attention" list:
- the Wikimedia Pageviews `top` endpoint, which returns the 1,000 most-viewed articles of one project for one day [4][5];
- person names that GDELT's Global Knowledge Graph (GKG) extracts from news. The `V1PERSONS` field lists every person name found in each article [9], and the GKG updates every 15 minutes [11][12].

**Size (measured).**
- *Wikipedia top lists.* Command: `python3 -I research/scripts/w1_measure_top.py 2026-11-04 OUT.json en de fr es ja ru zh pt it ar fa hi id tr ko sw ha yo bn vi pl uk he th`. The script fetches each wiki's top-1000 list for 2026-11-04, maps titles to Wikidata QIDs with `action=query&prop=pageprops&ppprop=wikibase_item`, and keeps QIDs with `wdt:P31 wd:Q5` (instance of human [14]) through the QLever Wikidata SPARQL endpoint [15]. Results: 21 Wikipedias returned a list. `ar`, `sw` and `vi` returned HTTP 404 for 2026-11-04 ("not loaded yet", checked again with curl on 2026-11-07) and were skipped. Small wikis can return fewer than 1,000 articles (Hausa 650, Yoruba 320). Why was not checked [UNVERIFIED]. The last column shows the views of the last listed article:

  | wiki | articles listed | humans | humans without English article | views of last listed article |
  |---|---|---|---|---|
  | en | 1000 | 493 | 0 | 10,002 |
  | de | 995 | 528 | 74 | 1,022 |
  | fr | 1000 | 608 | 56 | 956 |
  | es | 999 | 579 | 34 | 870 |
  | ja | 997 | 678 | 207 | 1,389 |
  | ru | 1000 | 524 | 50 | 993 |
  | zh | 999 | 531 | 116 | 518 |
  | pt | 998 | 544 | 47 | 365 |
  | it | 998 | 568 | 42 | 657 |
  | fa | 996 | 350 | 16 | 440 |
  | hi | 998 | 347 | 9 | 51 |
  | id | 999 | 505 | 194 | 153 |
  | tr | 996 | 537 | 46 | 221 |
  | ko | 994 | 516 | 129 | 101 |
  | ha | 650 | 214 | 35 | 4 |
  | yo | 320 | 39 | 1 | 3 |
  | bn | 955 | 371 | 15 | 29 |
  | pl | 996 | 533 | 96 | 305 |
  | uk | 997 | 423 | 71 | 89 |
  | he | 986 | 580 | 150 | 95 |
  | th | 1000 | 496 | 122 | 73 |

  Across these 21 lists, **7,733 distinct humans** were surfaced on one day. 1,501 of them (19%) have no English Wikipedia article. A list ends at 10,002 daily views on English, about 1,000 on German, French and Russian, and only 3–4 views on Yoruba and Hausa (last column of the table). Every open Wikipedia publishes such a list: 348 editions are open, counted from `curl 'https://meta.wikimedia.org/w/api.php?action=sitematrix&format=json'` (sites with code `wiki` and no `closed` flag). The daily union over all 348 will be larger than the 21-wiki figure, but it was not measured. Of the 19 lists with ≥950 articles, 35% (Hindi, Persian) to 68% (Japanese) of entries are humans (table).
  - Review re-run (later on 2026-11-07, same command): the 21 rows above reproduced exactly, and `ar`, `sw` and `vi` had loaded by then. Arabic: 995 articles, 586 humans, 60 without an English article, last entry 237 views. Swahili: 970, 200, 37, 5 views. Vietnamese: 996, 424, 80, 110 views. The union over all 24 wikis is **8,593 distinct humans**, 1,674 (19%) of them without an English article.
  - Note: Wikimedia's data lags by wiki. On 2026-11-07, `ru.wikipedia` had no list for 2026-11-05 yet (HTTP 404, "the project you asked for is not loaded yet"), but did have one for 2026-11-04. So the measurement uses 2026-11-04.
- *GDELT person names.* Twelve English GKG files for 2026-11-06 (one 15-minute file every two hours, i.e. 1/8 of the day) were fetched with `curl -s -A popindex-research/0.2 -o e_$h.zip https://data.gdeltproject.org/gdeltv2/20261106${h}0000.gkg.csv.zip` for `h` in 00, 02, …, 22 (file naming as in GDELT's update index [24]), then unzipped. Counting the distinct lower-cased names in column 12 (`V1PERSONS`, split on `;`) gives:
  - 14,208 articles and **24,375 distinct names**;
  - 5,704 names in ≥2 articles, 1,645 in ≥5 and 226 in ≥20.
  - One translingual (non-English) file (`20261106120000.translation.gkg.csv.zip`) held 3,027 articles and 1,444 distinct names.

  A full day would hold more distinct names than this 1/8 sample (not measured). Since 2015 the GKG has recorded 77.6 million distinct person names, unnormalised, "typographical errors, transliteration and spelling variants and all" [10]. In the sample, the second most frequent "person" was "los angeles" (301 articles). So raw GDELT names are a noisy string list, not a list of people. They need W3 name resolution to a QID before they can be scored on other platforms.

**Cost on a laptop.**
- Wikipedia: one HTTP request per wiki per day for the list, plus about 20 `pageprops` requests (50 titles each) to map titles to QIDs, plus one SPARQL query. The 21-wiki run took about 5 minutes of sequential API calls (wall clock, after switching `pageprops` to POST). Wikimedia asks for a descriptive User-Agent [23].
- GDELT: the 12 sampled English zip files were 60.9 MB (`ls -l e_*.zip | awk '{s+=$5} END {print s}'` → 60937282). A full English day (96 files) is therefore about 8 × 60.9 MB ≈ 0.49 GB of download (an extrapolation, not measured), parsed by streaming.

**People outside the West / without English pages.** Each language edition publishes its own top list [4], so a person famous only on Hausa, Bengali or Persian Wikipedia can get in through that edition's list. That edition's bar is much lower in absolute views (see the table). GDELT monitors news in over 100 languages [12] and translates news from 65 of them in real time [11], and its name extractor was "specially designed to recognize the African, Asian, and Middle Eastern names" [9]. In the sample, the one translingual file held more articles than an average English file (3,027 vs. 14,208 / 12 ≈ 1,184), but it yielded fewer distinct names per article (1,444 names from 3,027 articles, vs. 24,375 from 14,208 English articles). Whether that comes from translation or from extraction was not checked [UNVERIFIED].

**How it can be gamed.**
- *Wikipedia top list:* buy views to an article to push it onto a small wiki's list, where the bar is very low: on 2026-11-04 the last entries on Yoruba and Hausa had 3 and 4 views (table above). Wikimedia's automated-traffic detection already removes traffic it flags as "automated" from the `top` lists [6]. When the filter was introduced (May 2020) it cut pageviews labelled "user" by about 5.6% over a month, and the share varied by site: 8–10% on English Wikipedia, under 1% on Japanese [6]. (The detection system is documented on Wikitech [7]; that page now describes its successor, KAPOW, and gives no percentage.) Human editors of the English "Top 25 Report" still judge views as non-human when an article's mobile share is near 0% or 100% [8]. That they still need to do this suggests some bot traffic gets through the automatic filter (an inference, not measured).
- *GDELT:* publish press releases or low-quality sites that mention a name. Any name string in any monitored article gets in, so entry is nearly free.
- Rule (a) needs a *persistence* rule (e.g. "stays in once surfaced") or the universe changes daily. A daily-changing universe makes v1's within-universe percentile move for everyone (see the next section).

### (b) Every human in Wikidata with at least one Wikipedia article

**What it is.** Admit every Wikidata item with `P31 = Q5` (human) [14] that has a sitelink to any Wikipedia language edition.

**Size (measured).** All counts come from QLever's Wikidata endpoint [15] on 2026-11-07. Prefixes `wd:`, `wdt:`, `schema:`, `wikibase:` are the standard Wikidata ones [21].

| Query | Count |
|---|---|
| `SELECT (COUNT(?p) AS ?n) WHERE { ?p wdt:P31 wd:Q5 }` | 13,775,873 humans in Wikidata |
| `SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE { ?p wdt:P31 wd:Q5 . ?a schema:about ?p ; schema:isPartOf ?w . ?w wikibase:wikiGroup "wikipedia" }` | **4,848,524** humans with ≥1 Wikipedia article |
| `… ?a schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> }` | 2,155,357 with an English article |
| `SELECT ?b (COUNT(?p) AS ?n) WHERE { ?p wdt:P31 wd:Q5 ; wikibase:sitelinks ?s . BIND(IF(?s=0,"0",IF(?s<5,"1-4",IF(?s<15,"5-14",IF(?s<25,"15-24","25+")))) AS ?b) } GROUP BY ?b` | sitelinks (all Wikimedia projects): 0 → 8,695,826; 1–4 → 4,247,860; 5–14 → 673,123; 15–24 → 103,298; 25+ → 55,791 |

So **2.69 million of the 4.85 million (55%) have no English article**. Rule (b) does not depend on English.

By citizenship continent (`?p wdt:P31 wd:Q5 ; wdt:P27/wdt:P30 wd:<continent>`, then once with any Wikipedia sitelink and once with an enwiki sitelink):

| Continent (QID) | ≥1 Wikipedia article | with English article | share with English |
|---|---|---|---|
| Africa (Q15) | 130,032 | 82,345 | 63% |
| Europe (Q46) | 2,097,203 | 754,890 | 36% |
| Asia (Q48) | 952,279 | 282,436 | 30% |
| North America (Q49) | 693,769 | 567,413 | 82% |
| South America (Q18) | 157,295 | 68,272 | 43% |

(Some people hold several citizenships and appear in more than one row. People with no `P27` are not counted.)

The table shows that requiring an English article would drop most Europeans and Asians. It also shows that Wikipedia itself under-covers Africa: 130k Africans against 694k North Americans. Rule (b) inherits that coverage gap. That is W8's shared-bias problem, and no entry rule built on Wikipedia removes it.

For comparison, v1's 210 hand-picked people all have ≥19 sitelinks (median 105). Query: `SELECT ?p ?s WHERE { VALUES ?p { <the 210 QIDs in data/reference/people.csv> } ?p wikibase:sitelinks ?s }`.

**Cost on a laptop.**
- *Building the list:* one SPARQL query on QLever runs in seconds [15]. The alternative, the full Wikidata JSON dump, is 156.9 GB (`curl -sI https://dumps.wikimedia.org/wikidatawiki/entities/latest-all.json.gz` → `Content-Length: 156864194974`) [16]. Using the dump is offline-reproducible but heavy, so the list should be a committed, dated snapshot of QIDs and titles (about 4.85M rows).
- *Scoring everyone daily on Wikipedia:* per-article API calls for 4.85M people are not feasible. Instead, the daily "pageview complete" dump covers all wikis and articles in one file: 494 MB for 2026-11-05 user traffic (`curl -sI https://dumps.wikimedia.org/other/pageview_complete/2026/2026-11/pageviews-20261105-user.bz2` → `Content-Length: 494456366`) [17]. Hourly files are about 48 MB each [18]. A laptop can stream one daily file and keep the rows whose (wiki, title) is in the universe. Raw files stay out of git (ROADMAP W5 [3]).
- *Other platforms:* per-person APIs (YouTube, Reddit, Bluesky…) cannot be queried for 4.85M people a day. Either they work in bulk (dumps, firehoses) or they are queried only for a shortlist. A shortlist must itself be chosen by a mechanical rule. Section (c) covers this.

**People outside the West / without English pages.** Any language edition counts, so the 55% without an English article are in. The limit is Wikipedia coverage itself (see the continent table): a person famous only on TikTok or Douyin with no article in any language cannot enter.

**How it can be gamed.**
- An attacker has to get an article about the person accepted on some Wikipedia. A Wikidata item alone does not qualify, because Wikidata accepts any item with "at least one valid sitelink" or with "serious and publicly available references" [13]. So the rule requires a Wikipedia sitelink, not just a Wikidata item. Wikipedias apply notability policies (for English, e.g. [25]). Whether small editions enforce them less strictly than large ones was not measured [UNVERIFIED: no source or measurement of patrolling or deletion rates on small wikis]; if they do, one article on a small wiki would be the cheapest route in.
- Getting in only matters if the score of a fake entrant, or of the people around it, can be moved. With fixed-pool scoring (next section), a spam entrant with no real attention scores near 0 and changes nobody else's score. So entry spam becomes harmless rather than something to filter.

### (c) Union or hybrid

**Options.**
- **(c1) Union (a) ∪ (b), keyed by QID.** A human on a Wikipedia top list already has a Wikipedia article, so the Wikipedia part of (a) is a subset of (b) and adds nobody. Only GDELT names that resolve (W3) to a Wikidata human add anyone, and a resolved name has a QID by definition. So the people (c1) adds beyond (b) are only those with a Wikidata item but no Wikipedia article. They come in through news mentions, which is the cheapest route to game (see (a)).
- **(c2) Two tiers.** The universe is (b), and everyone in it is scored daily from bulk sources (Wikipedia dumps, GDELT GKG files). A mechanical *shortlist* is fetched every day from the per-person API platforms: everyone surfaced by (a) in the last N days, plus the top K of yesterday's bulk score. People outside the shortlist score 0 on API platforms, exactly as v1 treats "not shown" [2]. Under v1's rules an absent person is never helped by being absent [2]. But a person who is famous only on an API platform must first show up in some bulk or surfaced source. This is a measurable gap, open for W2/W8.
- **(c3) (b) with a minimum-sitelinks bar** (e.g. ≥5 sitelinks: 832,212 people from the distribution above). This is close to Pantheon's approach. Pantheon 1.0 kept biographies in more than 25 language editions (11,341 people) [19], and the current Pantheon uses more than 15 [20]. A bar shrinks the universe, but it is a fixed threshold an attacker can aim at by adding small-wiki articles. It also contradicts "everyone has equal chance": a person new to fame starts with one article.

**Size / cost / non-Western / gaming** for (c1)–(c3) follow from (a) and (b) above and are compared in the Trade-offs table.

## Score comparability as the universe grows

The question is: if the universe changes from one day to the next, are scores still comparable, and does it break SPEC's arbitrage-free criterion [1]? v1 scores each platform-day by within-universe percentile, `q = r/(n+1)` among the `n` people present in that cell [2]. That is option 2 below.

**Measured: under v1's method, adding people to the universe can reorder existing people.** `PYTHONPATH=. uv run python research/scripts/w1_iia_toy.py` builds 42 people on three platforms. A is strong on `alpha` and weak on `beta`, B is the reverse, and they are tied overall. It then adds k entries that exist only on `alpha`, with a value between B's and A's, and calls the real `popindex.index.period_score`:

| added entries | score A | score B | rank A | rank B |
|---|---|---|---|---|
| 0 | 0.6081 | 0.6081 | 17 | 18 |
| 10 | 0.6873 | 0.5117 | 15 | 22 |
| 50 | 0.6942 | 0.4667 | 17 | 22 |
| 200 | 0.6998 | 0.4293 | 20 | 22 |

Ten junk entries, which no real reader looked at, separate two equally popular people by 0.18. That is a violation of independence of irrelevant alternatives [26]. It is also a SPEC criterion-3 break: "the same reality via different routes" gives different rankings depending on who else was admitted [1]. Red-team threat A4 ("flood the universe so percentiles/weights shift") [22] is therefore real under the current Step 2, and the choice of entry rule decides how cheap it is.

The four options:

1. **Rank in the live universe** (1st, 2nd, …).
   - *When people are added:* everyone below a newcomer drops one place, so rank 500 means different things in a 10k and a 4.85M universe. Day-to-day and month-to-month changes then mix real movement with universe churn.
   - *Arbitrage-free?* Unit-free and saturating, but it has the same IIA break as option 2 whenever ranks are combined across platforms.
2. **Percentile within the live universe** (v1, `r/(n+1)` [2]).
   - *When people are added:* every existing person's percentile shifts, and as measured above their *order* can flip. Growing the universe from 210 to millions also squeezes everyone outside the top into ≈0, so a platform's vote is decided only among the top few thousand.
   - *Arbitrage-free?* No cheap inflation: yes, it saturates at `n/(n+1)` [2]. No inconsistent routes: **fails** once the universe is open, because universe composition is a route (table above).
3. **Percentile against a fixed reference pool.** Score p on (platform, day) as the share of a frozen, published pool of people whose attention *on that same day* is below p's. The pool is a fixed list. Its members' counts are live, so the bar moves with the world. Everyone outside the pool is scored against it, never against each other.
   - *When people are added:* nobody else's score changes. A newcomer's score depends only on their own counts and the pool's, so the IIA break disappears by construction. Scores for a person on a date never change when later entrants arrive, which suits W5's immutable daily snapshots [3].
   - *Arbitrage-free?* It is still rank-based, so a unit change leaves it untouched, and it still saturates: past the pool's top member, more fake views buy nothing. Splitting a platform's sources is unaffected, because the pool is a set of people, not of sources.
   - *Costs:*
     - **Top resolution.** Everyone above the pool's best member on a platform ties at 1.0 there. To keep "#1" decidable, the pool must contain the heaviest-attention people (e.g. the top few hundred on each source in a base period) plus a spread-out sample. Ties are then broken by the other platforms, as in v1, where each platform also has a single #1 [2].
     - **Pool staleness.** If the pool is never refreshed it slowly stops representing the world. Refreshing it is a versioned, scheduled change, like a statistical index's base-year update [UNVERIFIED analogy; no source checked].
     - **API platforms** must fetch the pool every day, so the pool size is bounded by the API budget (a few thousand people).
4. **Absolute (normalised) counts** (e.g. a person's views as a share of all views on that platform that day).
   - *When people are added:* nobody else changes, so IIA holds.
   - *Arbitrage-free?* A share is unit-free, but it **does not saturate**: a 1e6× bot pump gives a 1e6× share. That breaks "no cheap inflation" [1]. v1 chose ranks precisely so that "a 1e3x and a 1e6x pump give the same score" [2]. Making counts saturate (log, cap) needs a scale, and picking that scale amounts to choosing a reference pool, i.e. option 3. Platform totals are also not published for every source.

## Trade-offs

| Option | Size | Laptop cost per day | Non-Western / non-English | Entry gaming | Universe-growth effect | SPEC criteria |
|---|---|---|---|---|---|---|
| (a) Surfaced lists (Wikipedia top + GDELT names) | 7,733 humans/day on 21 wikis; ~24k raw GDELT names per 1/8 day | 348 list calls + ~20 QID calls/wiki; ~0.5 GB GDELT | Per-language lists reach small wikis; GDELT translates 65 languages but finds fewer names per translated article | Cheap: bought views on small wikis, press-release name drops | Universe churns daily | Simple; scalable (each platform's own list); entry is cheap to game |
| (b) Wikidata humans with ≥1 Wikipedia article | 4,848,524 | 1 SPARQL query (or a 157 GB dump) + 494 MB pageview dump | 55% have no English article; Wikipedia's own regional gaps remain | Needs an accepted article on some Wikipedia | Slow growth (new articles) | Simple ("anyone with a Wikipedia article"); needs bulk sources to scale |
| (c1) Union (a) ∪ (b) | ≈ (b) + resolved GDELT-only names | (a) + (b) | Adds people with no article (via news) | Weakest link: GDELT name drops | Churn from (a) | Less simple; adds a cheap entry route |
| (c2) (b) + daily shortlist for API platforms | (b); shortlist of a few thousand | (b) + per-person APIs for shortlist only | As (b) | As (b); shortlist chosen mechanically | As (b) | Simple to state; scalable |
| (c3) (b) with sitelink bar | e.g. ≥5 sitelinks: 832,212 | Lower | Penalises people known in one language | Aimable threshold (add small-wiki articles) | Slow | Breaks "equal chance" for the newly famous |
| Rank in live universe | — | — | — | Spam shifts ranks | Ranks shift for everyone | IIA break; fails criterion 3 |
| Percentile in live universe (v1) | — | — | — | Spam reorders people (measured) | Scores shift for everyone | Fails criterion 3 once open |
| Percentile vs fixed pool | pool of a few thousand | pool fetched daily | Pool must be spread across regions/languages | Spam can't move others | None for others | Passes 1 and 3; needs pool rule and refresh |
| Absolute normalised counts | — | — | — | Spam can't move others | None | Fails "no cheap inflation" |

## Recommendation

1. **Entry rule: (b), operated as (c2).**
   - The universe is every Wikidata human with at least one Wikipedia article in any language (4.85M on 2026-11-07), taken from a dated snapshot that is refreshed mechanically (e.g. daily or weekly). Everyone is scored from bulk feeds (the Wikipedia pageview dump; GDELT once W3 resolves names).
   - Per-person API platforms are fetched for a mechanical shortlist: the fixed pool, plus anyone surfaced by (a) in the last 30 days, plus yesterday's bulk top K.
   - Do **not** admit unresolved GDELT names (noise like "los angeles") or Wikidata-only items. Both are the cheapest entry routes.
2. **Comparability: percentile against a fixed reference pool.** It is the only option measured or argued here that keeps both no-cheap-inflation (saturation) and no-inconsistent-routes when the universe is open. With it, entry spam stops mattering: a fake entrant cannot move anyone else. Pool membership should be chosen by a pre-registered rule (in the spirit of W9's D3 [22]), e.g. "the top 500 per source over a base quarter plus a sample stratified by region and field from (b)". The pool is versioned and refreshed on a fixed schedule.
3. Before building, prototype both on committed data: replay `w1_iia_toy.py`'s attack against the pool version, measure ties at the top, and check that the v1 acceptance tests still pass (Step 2 is inside `period_score`, which the frozen tests exercise [1]).

## Questions for the owner

**Q1. Entry rule. Who is on the list?** (Idea in one sentence: "anyone the world has written a Wikipedia article about, in any language, can be ranked.")
- **A.** (a) Only people a platform surfaces itself (top-viewed lists, news extracts). Cheap and fast, but the list changes daily and entry is cheap to game.
- **B.** (b) Every Wikidata human with ≥1 Wikipedia article in any language (4.85M). Equal entry for everyone with an article; inherits Wikipedia's coverage gaps.
- **C.** Union of A and B. Also admits people with no article through news, but news-name entry is the cheapest to game.
- **D. (Recommended)** B as the universe, plus a mechanical daily shortlist (fixed pool + recently surfaced + yesterday's top K) for platforms that can only be queried per person.
- **E.** B with a minimum-languages bar (e.g. ≥5 sitelinks, 832k people). Smaller, but the bar can be aimed at and it slows the newly famous.

**Q2. Comparability. What does a score compare you against?** (Idea in one sentence: "your score says how many people on a fixed, published panel got less attention than you that day, so newcomers can never move your score.")
- **A.** Rank in the live universe. Simple, but everyone's rank moves when people join.
- **B.** Percentile in the live universe (v1 today). Saturates, but joiners shift everyone and can reorder people (measured: 10 junk entries split a tie by 0.18).
- **C. (Recommended)** Percentile against a fixed, versioned reference pool. Joiners move nobody and saturation is kept. Costs: a pool rule, a refresh schedule, and possible ties at the very top of one platform.
- **D.** Absolute normalised counts (share of a platform's total). Joiners move nobody, but bot pumps are no longer capped.

**Q3. If Q2 = C: how is the pool chosen and refreshed?**
- **A.** Top N per source over a base period, plus a stratified sample (region × field) from the universe, refreshed yearly (recommended starting point).
- **B.** A pure random sample of the universe. Simplest, but it weakly resolves the top.
- **C.** Owner proposes a rule.

## Sources

1. SPEC.md, this repository (three criteria; frozen contract). Repository file `SPEC.md` (no public URL; the repo has no remote).
2. METHOD.md, this repository (Step 2 `q = r/(n+1)`, saturation, "missing counts as 0"). Repository file `METHOD.md` (no public URL; the repo has no remote).
3. ROADMAP-v2.md, this repository (W1, W5, owner quote). Repository file `ROADMAP-v2.md` (no public URL; the repo has no remote).
4. Wikimedia Analytics API, "Project metrics: most-viewed pages (top 1000)". https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/examples/project-metrics.html
5. Wikimedia analytics mailing list, Pageview API announcement ("the 1000 most viewed articles on any project, on any given day"). https://lists.wikimedia.org/hyperkitty/list/analytics@lists.wikimedia.org/message/33WHH4HI2BFC3A2OG3X7Q4ETYVMCWHOA
6. Wikimedia analytics mailing list, "automated" marker: automated traffic excluded from "top" lists; ~5.6% reduction of "user" pageviews, 8–10% on English, <1% on Japanese. https://lists.wikimedia.org/hyperkitty/list/analytics@lists.wikimedia.org/message/ZOWY55HROZOA52MC3LCZH433TQ5VDSCY
7. Wikitech, Data Lake Traffic BotDetection (now redirects to the KAPOW bot-detection page; no percentage given there). https://wikitech.wikimedia.org/wiki/Data_Platform/Data_Lake/Traffic/BotDetection
8. English Wikipedia, Top 25 Report/About (manual exclusion of non-human views by mobile share). https://en.wikipedia.org/wiki/Wikipedia:Top_25_Report/About
9. GDELT GKG 2.1 Codebook (`V1PERSONS`; name recogniser designed for African, Asian and Middle Eastern names). https://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf
10. GDELT blog, "GKG Person Name Histogram 2015-2019" (77,641,688 distinct unnormalised names). https://blog.gdeltproject.org/gkg-person-name-histogram-2015-2019
11. GDELT blog, "GDELT 2.0: Our Global World in Realtime" (translation of 65 languages). https://blog.gdeltproject.org/gdelt-2-0-our-global-world-in-realtime
12. The GDELT Project home page (monitors news in over 100 languages; archives "update every 15 minutes"). https://gdeltproject.org
13. Wikidata:Notability. https://www.wikidata.org/wiki/Wikidata:Notability
14. Wikidata item Q5 "human". https://www.wikidata.org/wiki/Q5
15. QLever Wikidata SPARQL endpoint (used for all counts; API at https://qlever.dev/api/wikidata). https://qlever.dev/wikidata
16. Wikidata entity dumps. https://dumps.wikimedia.org/wikidatawiki/entities/
17. Wikimedia "pageview complete" daily dumps. https://dumps.wikimedia.org/other/pageview_complete/
18. Wikimedia hourly pageview dumps. https://dumps.wikimedia.org/other/pageviews/
19. Yu et al., "Pantheon 1.0, a manually verified dataset of globally famous biographies", Scientific Data (2016). https://doi.org/10.1038/sdata.2015.75
20. Pantheon FAQ (biographies with presence in more than 15 language editions). https://pantheon.world/data/faq
21. Wikibase RDF dump format (prefixes, `wikibase:sitelinks`, `schema:about`, `wikibase:wikiGroup`). https://www.mediawiki.org/wiki/Wikibase/Indexing/RDF_Dump_Format
22. research/v2/W9-W10-redteam.md, this repository (threat A4 discovery spam; defence D3). Repository file `research/v2/W9-W10-redteam.md` (no public URL; the repo has no remote).
23. Wikimedia Foundation User-Agent Policy. https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
24. GDELT 2.0 file index (latest update list; files used above live under the same path). http://data.gdeltproject.org/gdeltv2/lastupdate.txt
25. English Wikipedia, Notability (people). https://en.wikipedia.org/wiki/Wikipedia:Notability_(people)
26. Wikipedia, "Independence of irrelevant alternatives". https://en.wikipedia.org/wiki/Independence_of_irrelevant_alternatives

## Review notes

Review task rv-w1-universe, 2026-11-07.

**What I checked**
- **URLs:** I fetched all 23 external sources ([4]–[21], [23]–[26]) live, and every one returned HTTP 200. I searched each page's text for the claim it is cited for. Confirmed:
  - [4] lists the top-1000 most-viewed endpoint, and [5] says "the 1000 most viewed articles … on any given day".
  - [6] says automated traffic is "automatically excluded from being counted towards 'top' lists".
  - [8] covers the mobile share "very close to 0% or 100%".
  - The GKG codebook PDF [9] covers V1PERSONS and "specially designed to recognize the African, Asian, and Middle Eastern names".
  - [10] gives 77,641,688 distinct names, unnormalised, "typographical errors, transliteration and spelling variants and all".
  - [11] gives 65 languages and 15-minute updates. [12] gives over 100 languages and also says the archives "update every 15 minutes".
  - [13] contains "at least one valid sitelink" and "serious and publicly available references".
  - [19] gives 11,341 biographies in more than 25 languages, and [20] gives more than 15 language editions.
  - [21] defines `wikibase:sitelinks` and `wikiGroup "wikipedia"`.
  - [23] asks for a descriptive User-Agent, and [25] and [26] contain the cited topics.
- **Repository sources:** I checked [1]–[3] and [22]:
  - SPEC criterion 3 and the frozen contract.
  - METHOD.md: `n/(n+1)` saturation, "a 1e3x and a 1e6x pump give the same score", and missing counts as 0.
  - The ROADMAP owner quote and W5.
  - W9-W10 threat A4 and defence D3.
  - `tests/acceptance/test_arbitrage_free.py` and `test_scalable.py` call `period_score`.
- **Measurements re-run:**
  - **QLever counts:** all of them match to within 0.001%. Humans 13,775,904 (file: 13,775,873). With ≥1 Wikipedia article 4,848,541 (4,848,524). With an English article 2,155,370 (2,155,357). The sitelink buckets match, as do Africa with any article (130,033) and North America with an English article (567,420). The small drift comes from index updates.
  - **v1's 210 people:** minimum 19 sitelinks, median 105. Matches.
  - **Dump sizes:** the Wikidata dump's Content-Length is 156,864,194,974, and the pageview-complete file for 2026-11-05 is 494,456,366. Both match. Hourly pageview files are 45–48 MB, consistent with "about 48 MB".
  - **Sitematrix:** 348 open Wikipedias. Matches.
  - **`w1_iia_toy.py`:** identical output (0.6081/0.6081 → 0.6873/0.5117 at +10).
  - **GDELT sample:** I re-downloaded the 12 English GKG files, 60,937,282 bytes in total. They hold 14,208 articles and 24,375 distinct names, with 5,704 names in ≥2 articles, 1,645 in ≥5 and 226 in ≥20. "los angeles" is #2 with 301 articles. The translingual file has 3,027 articles and 1,444 names. All exact.
  - **`w1_measure_top.py`:** the full 24-wiki run reproduced all 21 table rows exactly. `ar`, `sw` and `vi` had loaded by the time of the re-run, so I added their figures and the 24-wiki union (8,593) as a note. The original 21-wiki figures stay, because they were correct when measured.
- **Structure:** the file compares entry rules (a), (b) and (c1)–(c3), and four comparability options, in a trade-offs table. It makes a recommendation and gives the idea in one plain sentence (section "One-sentence idea", plus one sentence for each owner question).

**What I changed**
1. "About 5% of user pageviews reclassified as automated, share varies by site [7]": source [7] now redirects to a KAPOW page that gives no percentage. I replaced the claim with what [6] actually says: about a 5.6% reduction of "user" pageviews over a month when the filter launched in May 2020, 8–10% on English and under 1% on Japanese. I also corrected the description of [7] in the source list.
2. "GDELT updates every 15 minutes": cited to [11], which states it. (Attempt 1 of this review wrongly said the home page [12] does not state it; attempt 2 re-fetched [12] and found "Its historical archives ... update every 15 minutes", so the claim now cites [11][12] and the source-list description of [12] was corrected.) [12] is also cited for "over 100 languages", which it supports.
3. The sentence saying Top 25 editors' manual exclusions mean bot traffic "gets through" is now labelled as an inference.
4. Source [24] was listed but never cited in the text. It is now cited where the GDELT file names are used.
5. I added the 24-wiki re-run note (see above).

**Not changed:** the recommendation (entry rule (b) operated as (c2), plus a fixed reference pool), because every piece of evidence behind it reproduced. Two items stay marked [UNVERIFIED], as before: the base-year analogy and the small-wiki deletion rates.

**Review attempt 2 (2026-11-07), changes after the judge's feedback**
6. Corrected the false review note about [12]: re-fetching https://www.gdeltproject.org/ shows "Its historical archives stretch back to January 1, 1979 and update every 15 minutes." The 15-minute claim now cites [11][12], and the description of [12] in the source list no longer says the interval is "not here".
7. Gaming paragraph, rule (b): "small editions patrol less" had no source. It is now stated as an untested hypothesis and marked [UNVERIFIED]; the conclusion ("cheapest route in") is conditional on it. Only the notability-policy fact keeps its citation [25].
8. Rule (c2): removed [22] from "an absent person is never helped by being absent". W9-W10 does not say this; METHOD.md's "missing counts as 0" rule [2] does, so [2] alone is cited.
The recommendation is still unchanged: none of these three fixes touches the evidence behind it.
