# R2 / A4: discovery spam into the candidate universe

**Verdict: the two cheapest W1 entry routes admit attacker-chosen entries for
almost nothing; the third qualifies stubs for its COUNT while keeping them out
of its sample.** On the discovery prototype (`popindex/discovery/`, research
data only) driven by offline synthetic fixtures: a spam stub at **4** views on
a list whose measured `views_last_listed` is **3** is admitted (count 4); a
planted name in **2** GDELT articles becomes a CSV candidate (count 2); a stub
human (P31 + 1 sitelink) satisfies the Wikidata COUNT gate in principle
(pinned on the query text) but misses its top-by-sitelinks sample (1 vs. the
committed live sample floor of **113**, measured from
`discovery-wikidata-humans-2026-11-05.csv`, 994 rows). A 200-entry flood is
admitted **200/200**. Top-100 rank displacement and whether spam can reach the
top 1000 are **not measured** here (discovery is research-only; scoring was
not run). No defence is implemented -- the owner picks the entry rule
(ROADMAP W1 Q1). `popindex/discovery/`, scoring, and METHOD.md are unchanged.

Regression test:
[tests/redteam/test_discovery_spam.py](../../tests/redteam/test_discovery_spam.py)
(13 cases, passing, <1 s). It pins the measured behaviour so a future entry
rule or defence can be checked against it. It fails if admission gets cheaper
(e.g. a 1-article name reaching the CSV) or if an existing gate -- the P31=Q5
top-list check or the Wikidata rule's sitelink requirement -- is dropped.

## Threat

Threat A4 (`research/v2/W9-W10-redteam.md`): get attacker-chosen entries (fake
people, or real-but-obscure clients) admitted by the mechanical entry rule so
they can be ranked -- or flood the universe so percentiles/weights shift.
Entry rules under test (`research/v2/w1-universe.md`): (a) people a platform
surfaces itself (Wikimedia daily top-1000 lists, GDELT V1PERSONS names) and
(b) every Wikidata human with >=1 Wikipedia article. Downstream score damage under v1 percentiles (10 junk entries splitting a
tied pair by 0.18 in `w1-universe.md` / `w1_iia_toy.py`) is **not measured**
by this suite -- cited only as prior research context for why admission
matters until owner Q2.

## Method (simulation only, no live manipulation)

Each attack drives the real `popindex.discovery` rule functions with a small
synthetic fetcher shaped like the live feed; nothing touches a real platform:

* **Bot pageviews onto a top list.** A synthetic top list whose last real
  entry has 3 views (live Yoruba bars from research are **not measured**
  here) with a spam stub "Zzx Spamson" (Wikidata QID, P31=human) at 4 views,
  plus a 200-spam flood list and a non-human spam control.
* **GDELT name-stuffing.** In-memory GKG zips: 20 background articles plus 0/1/2
  planted articles whose V1PERSONS field holds the spam name, plus a
  "los angeles"-style non-person control.
* **Stub Wikidata/Wikipedia entries.** Synthetic QLever answers: a COUNT total
  (an obviously-synthetic echo, not asserted on for admission -- no offline
  fake can genuinely move the endpoint's COUNT), and a fixed table whose
  "famous" rows are the committed live top-N from
  `discovery-wikidata-humans-2026-11-05.csv`. The fake sorts by sitelinks only
  when the query text contains ORDER BY DESC(?s), then takes its LIMIT --
  insertion order otherwise. The stub is placed first; discovery's real
  ORDER BY query excludes it; stripping ORDER BY from that same discovery
  query against the same table admits it -- so the cut is decided by
  discovery's ORDER BY, not hand-placement. The live sample's sitelink floor
  is read from that same committed CSV (`min(count) > 1`), not hard-coded
  against synthetic rows. Outgoing query texts are inspected for the sitelink
  gate (COUNT) and the ORDER/LIMIT (sample).

Live cost bars are quoted from committed research data
(`research/v2/w1-discovery-results.md`, 2026-11-05 run; `w1-universe.md`
2026-11-04 table), not re-fetched.

## Result: every route admits spam

| # | Attack | Admitted? | Measured behaviour |
|---|---|---|---|
| 1 | Spam stub at bar+1 views on small-wiki top list | **yes** | 4 views vs. 3-view tail: candidate with count 4 |
| 2 | Discovery-side minimum-views filter | none exists | even a 1-view list entry is admitted; the per-wiki top-1000 cutoff is the only bar |
| 3 | 200-entry flood on one top list | **200/200** | population +200, linear, no rate limit |
| 4 | Non-human spam article (product/place) | no | P31=Q5 check drops it -- the only content check in `wiki-top` |
| 5 | Spam name in 2 GDELT articles | **yes** | CSV candidate (count 2, empty QID); population +1 |
| 6 | Spam name in 1 GDELT article | half | in population, below the CSV's >=2-article write threshold |
| 7 | Non-person string ("los angeles") in 3 articles | **yes** | candidate with count 3; no human check at all |
| 8 | One stub human (P31 + 1 sitelink) vs. the Wikidata rule | qualifies for COUNT, misses sample | COUNT gate admits P31 + >=1 sitelink in principle (pinned on query text; the +1 itself is the endpoint's COUNT, not measurable offline); stub placed first ahead of committed live top-N, discovery's ORDER BY DESC(?s) LIMIT excludes it, stripping that ORDER BY from discovery's own query admits it; committed CSV sample has min(count) = 113 (994 rows) |
| 9 | Bare Wikidata item, no article | no | COUNT query requires `wdt:P31 wd:Q5` AND `wikibase:wikiGroup "wikipedia"` (pinned on query text) |
| 10 | Backdated `--date` on the Wikidata rule | buys nothing | identical SPARQL on any date (retrieval label only) |

## Cost per admitted entry (cheapest first)

| Route | Cost (what this suite measured) | Gate the attacker must pass |
|---|---|---|
| GDELT name in 2 articles | 2 planted articles → CSV candidate (count 2, empty QID); 1 article → population only | none in discovery code -- no QID, no human check. Which real outlets GDELT monitors: **not measured**. |
| Small-wiki top list | stub at 4 views admitted when `views_last_listed` is 3; even a 1-view list entry is admitted (no discovery-side min-views filter) | article must be P31=Q5 (non-humans dropped). Live per-wiki bars in `w1-discovery-results.md` (yo 2 … en 8489): **not measured** by this suite (cited research only). Patrol survival: **not measured**. |
| Wikidata-rule stub | 1-sitelink stub misses top sample (ORDER BY DESC(?s) LIMIT); committed sample min sitelinks = **113** (994 rows) | COUNT query requires P31=Q5 AND a Wikipedia sitelink (bare items closed, result 9). Time-to-accept an article: **not measured**. Rank among scored people: **not measured**. |
| English / large-wiki top list | **not measured** here | same P31 gate; absolute view cost left to research tables. |

Flood cost is linear in entries on every route: N stubs cost N x the table row,
with no bulk discount and no bulk defence.

## Recommended cutoff-free defence (not implemented)

Fixed bars are the wrong fix: a minimum-views, minimum-articles, or
minimum-sitelinks threshold is exactly the kind of aimable edge W9+W10 forbids
(R2-2 showed what attackers do to a fixed 0.1 line), and any bar contradicts
"everyone has equal chance to be #1" by taxing the newly famous. Instead:

1. **Primary: score against a fixed reference pool (owner Q2 = C).** This is
   the W1 recommendation: a newcomer's score then depends only on their own
   counts and the pool's, so admitted spam scores ~0 and moves nobody else.
   Entry spam becomes harmless rather than something to filter. Awaiting the
   owner's decision; nothing to build until then.
2. **Discovery-side (inside `discovery/` only, after the owner picks Q1):**
   attach continuous corroboration metadata to each candidate instead of a
   binary in/out -- e.g. in how many independent feeds, over how many days,
   with smooth recency decay and no cliff -- and use it only to prioritise
   fetch budgets (which API-platform shortlist to pull). A smooth priority
   gives an attacker proportionally small gains for small spend, with no line
   to sit under. Note for that future task: the (c2) shortlist sketch ("last
   30 days") has its own 30-day edge; smooth it the same way.
3. **Keep result 9's gate.** The Wikidata rule's sitelink requirement already
   closes the cheapest possible attack (free bare items). Any restatement of
   rule (b) must keep "with >=1 Wikipedia article", and the regression test
   pins it.

## Residual risk

* Until the owner decides Q1/Q2, rule-(a) routes measured here admit spam at
  4 views (vs a 3-view list tail) or 2 planted GDELT articles, and a 200-entry
  flood is admitted 200/200. Whether that displaces the top 100 / reaches the
  top 1000 under scoring: **not measured**.
* GDELT entry has no identity at all: this suite admits the non-person string
  "los angeles" at count 3. W3 must treat GDELT candidates as untrusted
  strings, never as people.
* The stub-article route's true price is patrol survival: **not measured**
  (no live edits).
* Cross-rule floods (same spam via top list + GDELT + stub): **not measured**;
  corroboration counting must treat the three routes as non-independent.
