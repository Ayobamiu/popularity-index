# Logbook: r-w1-universe-v2, Research W1: open-universe entry rules and score comparability (2026-11-07)

Output: `research/v2/w1-universe.md`. Scripts used for measurements: `research/scripts/w1_measure_top.py` and `research/scripts/w1_iia_toy.py`. No code, METHOD.md or Definition changes.

## What was tried
- Read SPEC.md, ROADMAP-v2.md (W1), METHOD.md (Step 2 within-cell percentile), and research/v2/W9-W10-redteam.md (threat A4, defence D3).
- **Wikidata sizes**, via QLever SPARQL (https://qlever.dev/api/wikidata):
  - 13,775,873 humans in total;
  - 4,848,524 with ≥1 Wikipedia article;
  - 2,155,357 with an English article, so 55% have no English article;
  - the sitelink distribution and per-continent English shares.
  - v1's 210 people all have ≥19 sitelinks.
- **Wikipedia top-1000 lists** for 24 language editions on 2026-11-04 (21 answered; ar, sw and vi returned 404): titles were mapped to QIDs and filtered to P31=Q5. Result: 7,733 distinct humans in one day, 1,501 (19%) of them without an English article. The last listed article had 10,002 views on en but only 3–4 views on yo and ha.
- **GDELT GKG:** 12 English 15-minute files (1/8 of 2026-11-06) and 1 translingual file. Counted distinct `V1PERSONS` names.
- **Dump sizes** with `curl -sI`:
  - Wikidata JSON dump: 156.9 GB;
  - daily pageview-complete user dump: 494 MB;
  - hourly pageview file: 48 MB.
- **Universe-dependence toy**, using the real `popindex.index.period_score`: adding entries that exist on only one platform reorders existing people.

## What was learned
- Under v1's within-live-universe percentile, admitting junk entries splits a tie between two people (0.608/0.608 → 0.687/0.512 with 10 entries). So an open universe plus v1 Step 2 breaks SPEC criterion 3 (universe composition is a "route"). The fix that keeps saturation is a percentile against a fixed reference pool. Absolute counts lose saturation.
- The Wikipedia part of the "surfaced" rule (a) is a subset of rule (b): anyone on a top list has an article.
- Raw GDELT names are noisy ("los angeles" was the #2 "person"). They need W3 resolution before they can enter.
- Wikimedia top lists lag per wiki: ru had no 2026-11-05 list on 2026-11-07 (404). ar, sw and vi still had no 2026-11-04 list on 2026-11-07.
- Recommendation to the owner: universe = (b), run as two tiers (bulk sources for everyone, a mechanical shortlist for per-person APIs); comparability = fixed reference pool. The questions for the owner are in the research file.

## Dead ends
- QLever's old host (qlever.cs.uni-freiburg.de) now 308-redirects to qlever.dev.
- `?a wikibase:wikiGroup "wikipedia"` returns 0. The group is a property of the site (`?a schema:isPartOf ?w . ?w wikibase:wikiGroup "wikipedia"`).
- GET `pageprops` with 50 Thai titles failed (the URL is too long), so the script now uses POST. The first two runs died mid-way; the script now caches per wiki.
- GDELT `http://` file URLs return a 301 redirect, so use `https://`.
- No git remote exists, so repo files are cited by path, not URL.
