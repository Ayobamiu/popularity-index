# W3. Names: who a count actually belongs to

Research for `ROADMAP-v2.md` W3. **No code or scores were changed.** Items marked **[measured
2026-11-07]** were measured live against public Wikimedia APIs from this worktree; the exact request is
given so anyone can re-run it. Anything not checked is marked **[unverified]**. Numbers in brackets
`[n]` point to the Sources list; every listed source was opened while writing this file.
Retry note (2026-11-07): a second pass re-opened the load-bearing sources ([1] rate limits, [3] CC0
licensing, [5] wbgetentities 50-ID cap, P12361 Bluesky handle, [24] Disambiguator, [25] spaCy-entity-linker
README, [26] OpenTapioca, [28] ReFinED, [22] AT Protocol handle spec) and re-ran the Q26876 claims and
KSI-redirect API calls live with a contact-bearing User-Agent; all confirmed. No code or scores changed.

## Idea in one plain sentence

Each person has one fixed ID (their Wikidata number), and a name, nickname or handle counts for them only
when it can mean nobody else, or when the text around it shows it is them.

## How v1 matches names today (baseline, from the repo)

* **People are already keyed by Wikidata QID.** `data/reference/people.csv` has `person_id` = QID, e.g.
  `Q26876,Taylor Swift`, plus a `wikidata_url` column. The canonical ID W3 asks for already exists.
* **Wikipedia** resolves the QID to article titles through Wikidata sitelinks
  (`scripts/refresh_wikipedia.py`, `WIKIDATA_URL`), then fetches daily pageviews per title. Views that
  arrive through a *redirect* (e.g. "Taylor swift") are recorded under the redirect's own title, not the
  target's [8]; v1 therefore misses them. This is a recall gap only (no wrong-person risk).
* **GDELT (bulk route)** counts GKG rows whose folded `PERSONS` field contains the folded full name as a
  **substring** (`scripts/refresh_gdelt.py` docstring lines 7-14 and line 317, `if name in pl`). With no
  word boundaries, "lisa" also matches "elisa"/"annalisa" and "drake" matches "francis drake". This
  follows from the code; the size of the effect is **not measured** (GKG text is not committed).
* **Hacker News, Bluesky, Common Crawl News** use the quoted full name (`scripts/refresh_hackernews.py`
  `"query": f'"{name}"'`; `scripts/refresh_bluesky.py` docstring; `popindex/sources/ccnews.py` "Uniform
  name rule", whole-phrase match). **Mastodon** uses the name squashed into one hashtag
  (`popindex/sources/mastodon.py::hashtag`, e.g. "Lisa" → `#lisa`).
* **24 of the 210 reference people have a one-word name** (`awk -F, 'NR>1 && split($2,a," ")==1'
  data/reference/people.csv`): Beyoncé, Drake, Adele, Shakira, Rihanna, Björk, Bono, Enya, Wizkid, Lorde,
  Rosalía, Psy, Stromae, Avicii, Lisa, Zendaya, Neymar, Pelé, MrBeast, Ninja, Markiplier, IShowSpeed,
  PewDiePie, KSI. These collect other people's mentions on every text source, and every person's
  nicknames are missed.
* **No mention text is committed**, only counts and query URLs (e.g. HN fetcher: "Only counts are stored,
  never item text"). An evaluation set must re-fetch mentions from the committed query URLs.
* **User-Agent finding (affects builders):** a request with a generic User-Agent got HTTP 429 from
  `www.wikidata.org` today, while the same request with a User-Agent that includes a contact URL got
  200 **[measured 2026-11-07]**. Wikimedia allows 10 req/min for unidentified clients and 200 req/min for
  bots with a compliant User-Agent, asks for at most 3 concurrent requests, and requires contact
  information (URL or e-mail) in the User-Agent [1][2]. `scripts/refresh_gdelt.py` uses
  `USER_AGENT = "popindex/0.1"` (no contact); any new Wikimedia fetcher must include a project URL.

## Options

### A. Canonical ID

| Option | Notes |
|---|---|
| **Wikidata QID** (already used) | Language-independent; links every Wikipedia edition (sitelinks) and platform IDs (external-id properties). All Wikidata structured data is CC0 [3], so the alias table can be committed. When two items about the same subject are merged, the old QID becomes a redirect to the kept one [4]; `wbgetentities` follows such redirects by default (`redirects=yes`) [5], so the resolver must store the *resolved* QID. |
| Wikipedia title | Differs per language and changes when pages are moved; not stable. |

### B. Alias sources (endpoint, licence, rate limit, noise)

All Wikimedia endpoints below share the API rate limits in [1] (200 req/min with a compliant
User-Agent, ≤3 concurrent) and the User-Agent policy [2].

**Coverage on the 210 reference people [measured 2026-11-07]**, request
`https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&props=labels|aliases|claims&ids=<≤50 QIDs>`
(50 IDs per call [5], so 5 calls). Property labels and datatypes checked with
`wbgetentities&ids=P2002|P2003|...&props=labels|datatypes`.

| Property | Label (datatype) | People with it | With >1 value |
|---|---|---|---|
| P2002 [10] | X (Twitter) username (external-id) | 173 | 29 |
| P6552 | X (Twitter) numeric user ID (external-id) | 0 as a main statement; it is stored as a **qualifier** on P2002 (Q26876: `taylorswift13` with qualifier P6552 = `17919972`) | – |
| P2003 [11] | Instagram username | 167 | 8 |
| P2397 [12] | YouTube channel ID | 110 | 34 |
| P11245 | YouTube handle | 49 | 12 |
| P7085 [13] | TikTok username | 68 | 1 |
| P12361 [14] | Bluesky handle ("account handle on Bluesky") | 13 | 2 |
| P1449 | nickname (monolingualtext) | 47 | 18 |
| P742 | pseudonym (string) | 57 | 21 |

Across all languages the median person has 44.5 aliases (max 370) and labels in ~104 languages
[measured, same request].

| Source | Endpoint | Licence | Cost | Noise and risk (observed) |
|---|---|---|---|---|
| **Multilingual labels + aliases** | `wbgetentities&props=labels\|aliases` [5]. Open universe: JSON dump at `https://dumps.wikimedia.org/wikidatawiki/entities/` [6][7]. | CC0 [3] | 210 people = 5 calls. **The full dump `latest-all.json.bz2` is 103.7 GB (dated 2026-11-06) [7]**, over the ROADMAP's ~30 GB laptop budget, so it must be stream-processed, never stored. | Free text anyone can edit; "multiple items can have the same alias, so long as they have different descriptions" [9]. For Q26876: ru aliases include "Свифт, Тейлор" (inverted order); fa aliases include "نیلز شوبرگ" (Nils Sjöberg, a pseudonym) [measured, `ids=Q26876&props=aliases`]. |
| **Wikidata Query Service** (alternative to dump for "who else has alias X") | `https://query.wikidata.org/sparql` | CC0 [3] | Hard 60 s query deadline; 60 s of processing per 60 s per client; 30 error queries/min; HTTP 429 when exceeded [15]. | Same data as above. |
| **Wikipedia redirects** | `https://en.wikipedia.org/w/api.php?action=query&prop=redirects&rdlimit=max&rdprop=title\|fragment&titles=…` (`rdprop=fragment` exposes redirects that point to a section) [16]. Bulk: `redirect.sql.gz` in the dumps [17]. Views: `https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{project}/all-access/user/{title}/daily/{start}/{end}`; redirect views are logged under the redirect title, and the pageviews tool's "include redirects" adds them back [8][18]. | Titles are Wikipedia text, CC BY-SA 4.0 + GFDL [19] (attribution needed if republished). | 1 call per title per language. | Redirects exist to "aid navigation and searching" [20], not to assert identity. **Measured:** enwiki "Taylor Swift" has 39 redirects; good ones (T-Swift, Taylor Alison Swift, "Tylor Swift", "@taylorswift13", "Taylor Kelce") but also *other people/things*: "Andrea Swift" (mother), "Scott Kingsley Swift" (father), "Taylor (fragrance)", "Track 5 (Taylor Swift)", "Draft:Taylor Swift". "KSI" has 41 incl. "Deji Olatunji" (his brother), "Knowledge Strength Integrity", two `User:` pages [measured, `prop=redirects&titles=Taylor_Swift\|KSI`]. **Size of the gap, Oct 2026, enwiki, user agent:** Taylor Swift main 396,449 views vs 3,823 via its 38 main-namespace redirects (1.0%); KSI 54,789 vs 4,320 (7.3%), of which "Deji Olatunji" (154) and "Andrea Swift" (179) are wrong-person views [measured with the per-article monthly endpoint]. |
| **Platform handles** (P2002, P2003, P2397/P11245, P7085, P12361) | Same `wbgetentities` call (claims). | CC0 [3] | 0 extra calls. | A handle is unique on its platform, so precise *if correct*. Risks: (1) anyone can edit Wikidata, and vandalism is a known problem needing automated detection [21]; (2) handles are less stable than IDs — a Bluesky handle is a re-pointable domain over a permanent DID [22], and Wikidata keeps separate stable IDs (X numeric ID as a P6552 qualifier, YouTube channel ID P2397) alongside the editable handles [measured] — so key by the stable ID: X numeric ID, YouTube channel ID (P2397, not handle P11245), Bluesky DID. A Bluesky handle is a domain that maps to a permanent DID via a DNS `_atproto` TXT record or `https://<handle>/.well-known/atproto-did`, and the link must be confirmed both ways [22]; (3) many values: 34 people have >1 YouTube channel (Q26876 has two, one with 0 references) [measured]. Coverage is thin on Bluesky (13/210). Claims carry references (Q26876's P2002 has 1, P2003 has 2) [measured], usable as a filter. |
| **Nickname / pseudonym** (P1449, P742) | Same call. | CC0 [3] | Free. | Often short single words (stage names); must pass the ambiguity rule. |
| **Transliterations** | (a) *Existing* Wikidata labels in other scripts: Q26876 ja "テイラー・スウィフト", ko "테일러 스위프트", ru "Тейлор Свифт" [measured]. (b) *Generated* with ICU transforms [23]. | (a) CC0 [3]; (b) ICU is open source [41]. | (a) free; (b) local CPU. | (a) curated, same noise as aliases; Wikidata explicitly allows aliases for alternative transliteration systems (e.g. Pinyin and Wade-Giles) [9]. (b) ICU notes that standard transliteration "often do[es] not follow the pronunciation rules of any particular language" and that mappings can be ambiguous [23]; generated strings are not names people actually use and collide easily. |

### C. Ambiguity handling

| Option | How it works | Cost |
|---|---|---|
| **C1. Exact full name (v1)** | Quoted canonical label (fixed today in every text source). | None. |
| **C2. Per-alias ambiguity score + uniqueness rule** | For each alias string, count the Wikidata items carrying it as a label or alias, and check whether enwiki's page for that string is a disambiguation page (the Disambiguator extension marks such pages so software can detect them, via `prop=pageprops`, key `disambiguation`) [24]. An alias counts only if it names exactly one entity (e.g. one item with a Wikipedia sitelink). This is the "max-prior"/commonness idea used by alias-lookup linkers [25]. **Measured ambiguity** (CirrusSearch `inlabel:"X"@en` hit count, an upper bound because `inlabel` matches whole words in labels and aliases [40]) [measured 2026-11-07]: Lisa 1,565; Ninja 822; Drake 772; Adele 373; Bono 365; Psy 231; Taylor Swift 125; KSI 71; Neymar 16; Keir Starmer 4. enwiki "Lisa" and "Drake" are disambiguation pages; "Adele", "Psy", "Bono", "Ninja", "KSI" are not [measured, `prop=pageprops`]. Adding `haswbstatement:P31=Q5` (humans only) gave inconsistent results (Lisa 122, Drake 31, but Taylor Swift 0), so it is **not reliable** for this. | One label index: API lookups for the reference set; for the open universe a stream over the 103.7 GB dump [7] or the prebuilt ~1.3 GB Wikidata alias KB that spaCy-entity-linker downloads [25]. |
| **C3. Required context terms** | An ambiguous alias counts only when the same document also contains a context term chosen **by rule** from the person's item: occupation (P106), band/team/party, country (P27), or the full name. In GDELT GKG, each row compiles lists of person, organization and location names [42] (v1's bulk route reads the PERSONS list), so context is free there. For Bluesky/HN/CC-News it means a combined query per (alias AND term) or reading the text. Whether HN Algolia supports OR-queries is **[unverified]**. | Low on GDELT, medium elsewhere. |
| **C4. Entity-linking model** | A linker reads each mention and outputs a QID. **OpenTapioca**: Wikidata-only, "simple and fast", kept in sync with Wikidata in real time, Apache-2.0, public instance at opentapioca.org [26][27]. **ReFinED**: links to Wikipedia or Wikidata (>30M entities), Apache-2.0, GPU optional (231 AIDA news articles in 29.7 s on CPU, 6.5 s on V100) [28]. **REL**: English Wikipedia 2019 KB, MIT; mention detection 2.41 s/doc without GPU, 0.44 s with GPU on its benchmark [29][30][31]. **BLINK**: BERT bi-encoder + cross-encoder [32], English-Wikipedia entity library based on the 2019/08/01 Wikipedia dump [33] (the paper trains on the May 2019 English Wikipedia dump, 5.9M entities [32]), MIT [33]. **spaCy-entity-linker**: matches candidate phrases to Wikidata aliases and picks by "max-prior", ~1.3 GB KB, MIT [25][34]. | High: needs per-mention **text**, while v1 uses count endpoints (Bluesky `hitsTotal`, HN `nbHits`); Bluesky totals cap at 10,000 per query (`scripts/refresh_bluesky.py`). Quality on short social posts is **[unverified]**; the 2019 KBs (REL, BLINK) do not know people who became famous later. |
| **C5. Fractional attribution** | Split each ambiguous mention among candidates by a fixed prior (e.g. pageview share among items sharing the alias). | Needs C2 index + a prior. |

### D. Name-specific gaming risks (input to W10 red team)

1. **Alias hijacking:** add a popular string (e.g. "Swift") as an alias of your own item to collect its
   counts. Under C2, a new collision makes the alias ambiguous for *everyone*, so it is dropped: denial,
   not theft.
2. **Fake handle:** put a bot-pumped account on someone's item. Defence: key by stable ID, require a
   Wikidata reference or (Bluesky) the two-way DID check [22]; treat multiple handles as sub-sources whose
   union is counted once.
3. **Alias splitting / double counting:** querying aliases separately and summing counts a post with two
   aliases twice, and adding aliases inflates counts (an "inconsistent route", SPEC criterion 3).
   Defence: count unique documents across all aliases (or one OR-query).
4. **Retroactive edits:** freeze the alias table as a dated snapshot that records each item's Wikidata
   revision (`lastrevid` in `wbgetentities` output [5]), so history only changes visibly.

## Trade-offs

Scored against SPEC.md's three criteria.

| Option | Simple (one-paragraph idea) | Scalable (open universe, new platforms) | Arbitrage-free | Precision / recall |
|---|---|---|---|---|
| QID as canonical ID (§A) | Simple ("one fixed number per person") | Language-independent; merges resolve through redirects [4][5] | Merge/redirect history is public and versioned; no per-person tuning | Identifiers, not mentions: no precision/recall effect alone |
| Wikipedia title as canonical ID (§A, rejected) | Simple ("one page name per person") but ambiguous across languages | Not scalable: differs per language and breaks on page moves, so one ID per person fails in the open universe | Page moves/renames by any editor would silently re-key a person (no stable identity), an inconsistent route | Same as QID (identifiers, not mentions) when it resolves; loses people with no article |
| Wikidata alias/handle sources (§B) | One table, fixed properties | Same properties for any person; dump [7] or API [1] scales to the open universe | Anyone can edit Wikidata [21]: mitigate with stable IDs, references, dated snapshots | Precision high under C2; recall varies by coverage (e.g. Bluesky 13/210) |
| C1 exact name (v1) | Very simple | Gets *worse* as the universe grows: every new "Lisa" adds collisions | Nobody can edit the rule, but collisions are accidental gifts (mononyms get others' counts) | Low recall (no nicknames, no redirects); poor precision on 24 mononyms |
| C2 uniqueness rule | Simple ("a name counts only if it means one person") | Must be computed against **all of Wikidata, not just the index universe**; otherwise adding a person (W1) changes others' counts retroactively, an inconsistent route. Needs a stream over a 103.7 GB dump [7] or per-alias API lookups at 200 req/min [1]. | Collisions drop an alias instead of moving counts; an attacker can only *deny* a rival's ambiguous alias, and only aliases (the canonical name with context stays, via C3) | High precision; recall loses ambiguous mononyms unless C3 is added |
| C3 context terms | Moderately simple ("…or the text also mentions their band/team/job") | Terms come from fixed Wikidata properties, so works for any person; cost per platform varies (free on GDELT, extra queries elsewhere) | Rule-chosen terms, no per-person tuning; a spammer adding context words only confirms a mention of the real person, which W8/W10 bot defences already bound | Precision medium-high; recall medium (short posts lack context) |
| C4 model | Hard to explain; a pinned model is a hidden, tunable component | Needs mention text from every platform (much more fetching; Bluesky counts can't be paged reliably, per `scripts/refresh_bluesky.py`); old KBs miss new people | Adversarial context can fool models **[unverified]**; model/KB version changes would rewrite history unless pinned | Best on paper; unmeasured on our sources |
| C5 fractional | Harder to explain | Fine | The prior (pageviews, link counts) is itself gameable | Full recall, fuzzy per-mention precision |
| Redirect pageviews (Wikipedia) | Simple | Same rule for every language edition | Redirects to other people (mother, brother) must pass C2 or be excluded; anyone can create a redirect | +1% to +7% recall measured; tiny wrong-person share |
| Generated transliterations | Simple to run, hard to justify | Language-dependent | Collisions | Adds strings nobody uses; **not recommended** |

## Recommendation

1. **Canonical ID = Wikidata QID** (already the case). Store the merge-resolved QID [4][5].
2. **Build now (allowed without a decision, ROADMAP W3):** an alias table, one row per
   `(qid, alias, kind, lang, source, revision/date, ambiguity_count)`, kinds = label, alias, redirect,
   nickname, pseudonym, handle (handles keyed by stable ID: X numeric ID qualifier, YouTube channel ID,
   Bluesky DID). Sources: Wikidata labels/aliases in all languages, P1449, P742, main-namespace redirects
   without a fragment, and the handle properties above. **Do not generate transliterations**; use only
   existing Wikidata labels plus v1's diacritic fold. Every Wikimedia fetcher sends a User-Agent with a
   contact URL [1][2].
3. **Policy to propose: precision-first (C2 + C3).** An alias counts directly only if it is unique across
   all of Wikidata; ambiguous names, *including ambiguous canonical names* like "Lisa" and "Drake", count
   only with a rule-chosen context term. Count unique documents across aliases. Start with GDELT (context
   is free) and Wikipedia redirect pageviews (redirects passing C2).
4. **Fix the GDELT substring match** to whole names within the PERSONS list regardless of policy, but
   only after owner approval because it changes scores.
5. **Defer entity-linking models (C4)** until the evaluation shows C2+C3 recall is too low; if needed,
   OpenTapioca fits best (Wikidata-native, live-synced, light, Apache-2.0) [26][27].

Why precision-first: wrong matches can be gamed (hijacking, fake handles) and grow with an open universe;
missed matches cannot be gamed and are measurable.

### Evaluation plan (precision/recall on a hand-labelled sample)

* **Mentions:** re-fetch from committed query URLs (Bluesky day URLs with a larger `limit`, HN month URLs
  with `hitsPerPage=50`, GDELT bulk days checked against the committed `sha256`), plus queries for each
  *candidate* alias. Commit only IDs (Bluesky `at://` URI, HN `objectID`, GKG date + URL) and a SHA-256 of
  the text shown to the labeller, never the text.
* **Recall pool:** for each person, the union of all candidate aliases (labels, aliases, redirects,
  nicknames, handles, surname alone for multi-word names); every pooled item is labelled, and recall is
  *relative to the pool* (mentions no candidate string reaches, e.g. "the singer", are out of scope).
* **Sample:** 40 of 210 people, 20 ambiguous / 20 unambiguous by C2 score (all 24 mononyms eligible in
  the ambiguous stratum), balanced on `field` and `country`; 10 items per person × source (Bluesky, HN,
  GDELT), stratified by alias kind ⇒ 1,200 items, plus ≤300 handle-mention items. Size rationale: a 95%
  Wilson interval [35] at p = 0.8 and n ≈ 250 is about ±5 points, so each reported cell (per source:
  400; per ambiguity half: 600) is ≥250. Per-person estimates (30 items) are indicative only. Seeded,
  committed sampling frame; 50% dev / 50% sealed test, test opened once per policy.
* **Labelling protocol:** labels `target`, `other_person`, `not_person`, `cant_tell`, `unavailable`; a
  written guideline with examples ("Drake" rapper vs Francis Drake; "Lisa" Blackpink vs Mona Lisa) frozen
  before labelling; two independent labellers blind to which policy matched; agreement as Cohen's κ, with
  κ ≥ 0.8 ("almost perfect" on the Landis–Koch scale, which is a convention, not evidence-based [36])
  required before use; third-person adjudication of disagreements; `cant_tell` counts as not-target for
  precision and is reported separately.
* **Metrics:** precision and relative recall per source and per alias kind (micro) and per person
  (macro), Wilson CIs; plus *score impact*: Spearman ρ of period scores vs v1 and number of top-50 rank
  changes per policy, and a simulated hijack (add "Swift" to an unrelated item in a local copy of the
  label index) to confirm the alias is dropped rather than moved.
* **Files:** `data/reference/names_eval/{guideline.md, frame.csv, sample.csv, labels.csv, results.json}`.

## Questions for the owner

**Q1. Matching policy (the precision vs recall trade-off).**
*Idea in one plain sentence:* should a name count for a person only when it can mean nobody else (or the
text proves it is them), even if that misses some real mentions?

| Option | What it does | Gains | Costs |
|---|---|---|---|
| **P. Precision-first** (recommended) | Unique aliases + verified handles count; ambiguous names (incl. "Lisa", "Drake") count only with a rule-chosen context term. | Hard to game (a collision drops an alias, never steals counts); mononyms stop collecting others' mentions; stays right as the universe grows. | Misses some real mentions of ambiguous people, who may score lower than they should; extra context queries on Bluesky/HN. |
| **B. Balanced** | P plus ambiguous names at a fractional weight from a fixed prior (C5). | Higher recall; each mention counts at most once in total. | Prior is gameable; harder to explain. |
| **R. Recall-first** | Count every alias, nickname and redirect. | Catches nicknames and spellings; simplest code. | Collisions add other people's counts; alias hijacking pays; noise grows with the universe. Weakest on criterion 3. |
| **L. Model-based** (later) | An entity linker (e.g. OpenTapioca) decides each mention. | Possibly best of both. | Needs every mention's text, a pinned opaque model, harder to explain. |

Recommendation: **P**, evaluated on the plan above before any score change; consider L only if P's
measured recall on ambiguous people falls below a threshold the owner sets *before* the test split is
opened.

**Q2. Minimum acceptable recall for ambiguous people** (sets when to escalate to L). Options: 0.5 / 0.7 /
"no floor, precision only". Recommendation: 0.7, fixed before the test split.

**Q3. Wikipedia redirect pageviews:** add views of redirects that pass the uniqueness rule (+1% to +7%
measured)? Recommendation: yes; it is cheap and the wrong-person redirects (mother, brother) are excluded
by the rule.

**Q4. Who labels the evaluation set:** owner/helpers only, or LLM labellers with a 10% human-adjudicated
audit? Recommendation: two LLM labellers + human adjudication of disagreements and a 10% audit, with κ
reported for both.

## Sources

1. Wikimedia APIs/Rate limits (limits per group; ≤3 concurrent; User-Agent with contact): https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits
2. Wikimedia Foundation User-Agent Policy: https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
3. Wikidata:Licensing (CC0 for structured data): https://www.wikidata.org/wiki/Wikidata:Licensing
4. Help:Merge (obsolete item becomes a redirect): https://www.wikidata.org/wiki/Help:Merge
5. wbgetentities API help (max 50 IDs, `redirects` parameter): https://www.wikidata.org/w/api.php?action=help&modules=wbgetentities
6. Wikidata:Database download (JSON dumps recommended): https://www.wikidata.org/wiki/Wikidata:Database_download
7. Wikidata entity dump listing (`latest-all.json.bz2` 103,681,903,084 bytes, 2026-11-06): https://dumps.wikimedia.org/wikidatawiki/entities/
8. Wikitech, Pageviews/Redirects (redirect views logged under redirect title; tool's "include redirects"): https://wikitech.wikimedia.org/wiki/Data_Platform/Data_Lake/Traffic/Pageviews/Redirects
9. Help:Aliases (items may share aliases; transliteration variants as aliases): https://www.wikidata.org/wiki/Help:Aliases
10. Property P2002 (X username): https://www.wikidata.org/wiki/Property:P2002 (label/datatype verified via API, see Options B)
11. Property P2003 (Instagram username): https://www.wikidata.org/wiki/Property:P2003 (verified via API)
12. Property P2397 (YouTube channel ID): https://www.wikidata.org/wiki/Property:P2397 (verified via API)
13. Property P7085 (TikTok username): https://www.wikidata.org/wiki/Property:P7085 (verified via API)
14. Property P12361 (Bluesky handle): https://www.wikidata.org/wiki/Property:P12361
15. Wikidata Query Service user manual (60 s deadline, per-client limits, 429): https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual
16. MediaWiki API:Redirects (`rdprop=fragment`): https://www.mediawiki.org/wiki/API:Redirects
17. enwiki dump directory (redirect tables): https://dumps.wikimedia.org/enwiki/latest/
18. Redirect Views tool: https://pageviews.wmcloud.org/redirectviews/ ; Pageviews API reference: https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html
19. Wikipedia:Copyrights (CC BY-SA 4.0 and GFDL): https://en.wikipedia.org/wiki/Wikipedia:Copyrights
20. Wikipedia:Redirect ("Redirects aid navigation and searching"): https://en.wikipedia.org/wiki/Wikipedia:Redirect
21. Sarabadani, Halfaker, Taraborelli, "Building automated vandalism detection tools for Wikidata" (2017): https://arxiv.org/abs/1703.03861
22. AT Protocol Handle spec (DNS `_atproto` TXT / HTTPS well-known; bidirectional check): https://atproto.com/specs/handle
23. ICU User Guide, General Transforms (transliteration ambiguity, not language-specific pronunciation): https://unicode-org.github.io/icu/userguide/transforms/general/
24. Extension:Disambiguator: https://www.mediawiki.org/wiki/Extension:Disambiguator
25. spaCy-entity-linker README (Wikidata alias matching, max-prior, ~1.3 GB KB): https://github.com/egerber/spaCy-entity-linker (read via https://raw.githubusercontent.com/egerber/spaCy-entity-linker/master/README.md)
26. OpenTapioca README (Apache-2.0, real-time sync, public instance): https://github.com/opentapioca/opentapioca
27. Delpeuch, "OpenTapioca: Lightweight Entity Linking for Wikidata": https://arxiv.org/abs/1904.09131
28. ReFinED README (Wikipedia/Wikidata >30M entities, Apache-2.0, CPU/GPU timings): https://github.com/amazon-science/ReFinED
29. REL README (GPU/CPU timings, Wikipedia 2019): https://github.com/informagi/REL
30. REL licence (MIT): https://raw.githubusercontent.com/informagi/REL/main/LICENSE
31. van Hulst et al., "REL: An Entity Linker Standing on the Shoulders of Giants": https://arxiv.org/abs/2006.01969
32. Wu et al., "Scalable Zero-shot Entity Linking with Dense Entity Retrieval" (BLINK): https://arxiv.org/abs/1911.03814
33. BLINK README ("The BLINK knowledge base (entity library) is based on the 2019/08/01 Wikipedia dump", MIT): https://github.com/facebookresearch/BLINK (verified in the raw README 2026-11-07)
34. spaCy-entity-linker licence (MIT): https://raw.githubusercontent.com/egerber/spaCy-entity-linker/master/LICENSE
35. Binomial proportion confidence interval (Wilson score interval): https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval
36. Cohen's kappa (Landis–Koch bands and their criticism): https://en.wikipedia.org/wiki/Cohen%27s_kappa
37. Bluesky `app.bsky.feed.searchPosts` endpoint (used by v1), documented in the Bluesky App OpenAPI spec at path `/xrpc/app.bsky.feed.searchPosts` (the old docs.bsky.app URL now redirects to a JS shell; verified 2026-11-07 in the spec JSON): https://endpoints.bsky.app/openapi.bluesky-app.json
38. Live measurements (re-runnable): `https://www.wikidata.org/w/api.php?action=wbgetentities&props=labels|aliases|claims&ids=…`, `https://www.wikidata.org/w/api.php?action=query&list=search&srsearch=inlabel:"Lisa"@en`, `https://en.wikipedia.org/w/api.php?action=query&prop=redirects|pageprops&titles=Taylor_Swift|KSI|Lisa|Drake`, `https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Taylor_swift/monthly/2026100100/2026103100`
39. Repo files: `ROADMAP-v2.md` (W3), `SPEC.md`, `METHOD.md`, `data/reference/people.csv`, `scripts/refresh_{wikipedia,gdelt,bluesky,hackernews}.py`, `popindex/sources/{ccnews,mastodon}.py`.
40. Help:Extension:WikibaseCirrusSearch (`inlabel` looks for items having the word in their labels; aliases are treated as labels): https://www.mediawiki.org/wiki/Help:Extension:WikibaseCirrusSearch
41. ICU home ("released under a nonrestrictive open source license"): https://icu.unicode.org/
42. GDELT GKG 1.0 codebook, PDF (each row compiles lists of person, organization and location names): http://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook.pdf

## Review notes

Citation audit, 2026-11-07. Every cited source [1]–[39] was opened and every live
measurement was re-run; all numbers reproduced exactly (coverage table, 44.5 median
aliases, redirect counts 39/41, redirect-view sums 3,823/4,320, pageview totals,
all ten `inlabel` counts, disambiguation flags). The 1.0%/7.3% figures are shares of
(main + redirect) views. Changes made in this review:

* **BLINK KB date (corrected in review round 2):** the README [33] explicitly states
  "The BLINK knowledge base (entity library) is based on the 2019/08/01 Wikipedia
  dump" (verified in the raw README 2026-11-07); the paper [32] trains on the May
  2019 English Wikipedia dump (5.9M entities, verified via ar5iv 2026-11-07). The C4
  cell and source [33] now cite both dates with their respective sources. An earlier
  review note wrongly claimed neither source states the date; that claim is withdrawn.
* **Wikipedia-title trade-offs (added in review round 2):** the Trade-offs table now
  scores the §A "Wikipedia title" option on all three SPEC.md criteria (row marked
  "rejected"); previously only the QID row covered §A.
* **[37] stale URL:** the old docs.bsky.app page now 308-redirects to a JS shell;
  re-pointed to the Bluesky OpenAPI spec JSON, where `/xrpc/app.bsky.feed.searchPosts`
  was verified present.
* **Added missing citations:** [40] for "`inlabel` matches words" (it matches whole
  words in labels/aliases), [41] for "ICU is open source", [42] for GKG rows
  carrying person/organization/location lists.
* **Reworded two loose claims:** GKG parenthetical now says v1 reads PERSONS (not all
  three lists); "handles are renamed and reused" now rests on the sourced Bluesky
  handle/DID split [22] plus the measured stable-ID properties, since X/YouTube
  handle-reuse policies could not be opened (JS-walled pages).
* **Trade-offs table:** added §A (canonical ID) and §B (alias sources) rows so every
  option is scored against SPEC.md's three criteria; previously only §C–§D were.

Structure check: one-plain-sentence idea present; recommendation (precision-first
C2+C3, OpenTapioca fallback, no generated transliterations) explicit; Q1–Q4 are
concrete with options and recommendations. Not independently reproduced: the
generic-User-Agent HTTP 429 anecdote (environment-dependent; consistent with [1]).
