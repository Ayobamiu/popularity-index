# W1 discovery prototype — live results

Research data only. These runs list who *would* enter under each entry rule in
`research/v2/w1-universe.md`. They do **not** change scoring, `METHOD.md`,
`popindex/types.py`, or the scored universe (`data/reference/people.csv`).

**Run date label:** 2026-11-05 (UTC day used for Wikimedia top lists and GDELT GKG).
**Ran:** 2026-11-07, via `python -m popindex discover` / `popindex.discovery` with a
resumable HTTP cache under `.popindex-cache/discovery-live/` (gitignored).

**`count` is not comparable across rules.** For `wiki-top` it is pageviews summed
across editions; for `gdelt-persons` it is articles naming the string; for
`wikidata-humans` it is Wikimedia sitelinks on the sampled rows (population is a
SPARQL COUNT).

## Summary

| Rule | Research rule | Candidates written (CSV rows) | Population (rule admits) | Output |
|---|---|---:|---:|---|
| `wiki-top` | (a) humans among Wikimedia daily top-viewed articles | 8,431 | 8,431 | `research/v2/data/discovery-wiki-top-2026-11-05.csv` |
| `gdelt-persons` | (a) news / GDELT V1PERSONS names | 5,580 (≥2 articles) | 25,346 distinct names | `research/v2/data/discovery-gdelt-persons-2026-11-05.csv` |
| `wikidata-humans` | (b) Wikidata humans with ≥1 Wikipedia sitelink | 994 (top-by-sitelinks sample; LIMIT 1000 with QID de-dup) | **4,848,635** | `research/v2/data/discovery-wikidata-humans-2026-11-05.csv` |

Printed CLI-style lines from the live run:

```
wiki-top	2026-11-05	candidates_written=8431	population=8431
gdelt-persons	2026-11-05	candidates_written=5580	population=25346
wikidata-humans	2026-11-05	candidates_written=994	population=4848635
```

## `wiki-top` (rule a, Wikipedia)

- Editions attempted: the 24 from `research/v2/w1-universe.md`
  (`en de fr es ja ru zh pt it ar fa hi id tr ko sw ha yo bn vi pl uk he th`).
- **Skipped (HTTP 404, list not loaded yet):** `ko`.
- Union of humans (P31=Q5) across editions with lists: **8,431** distinct QIDs.
- `count` = views of that person's article summed across every edition where they
  appeared in that day's top list.
- Top 5 by summed views: Abdul El-Sayed (959,285), Russell Brand (627,379),
  Hubert Aiwanger (549,901), James Talarico (418,854), Jon Ossoff (371,547).

Per-wiki article / human / last-listed-views (from run notes):

| wiki | articles | humans | views_last_listed |
|---|---:|---:|---:|
| en | 1000 | 536 | 8489 |
| de | 1000 | 536 | 952 |
| fr | 999 | 629 | 926 |
| es | 999 | 595 | 829 |
| ja | 999 | 670 | 1422 |
| ru | 997 | 499 | 865 |
| zh | 997 | 520 | 526 |
| pt | 999 | 543 | 336 |
| it | 997 | 578 | 605 |
| ar | 993 | 595 | 237 |
| fa | 1000 | 380 | 471 |
| hi | 990 | 320 | 49 |
| id | 998 | 516 | 148 |
| tr | 996 | 533 | 221 |
| sw | 968 | 218 | 5 |
| ha | 746 | 211 | 4 |
| yo | 235 | 38 | 2 |
| bn | 985 | 383 | 29 |
| vi | 998 | 431 | 107 |
| pl | 993 | 553 | 298 |
| uk | 991 | 460 | 90 |
| he | 984 | 585 | 95 |
| th | 982 | 494 | 75 |
| ko | — | — | skipped (404) |

Small editions again show a very low entry bar (Yoruba last listed at 2 views,
Hausa at 4), matching the W1 research threat note.

## `gdelt-persons` (rule a, news)

- Sample: 12 of 96 fifteen-minute GKG files for 2026-11-05 (hours 0,2,…,22).
- Files found: 12; missing: none. Articles scanned: 14,235.
- Distinct lower-cased V1PERSONS strings: **25,346** (population).
- CSV keeps names in ≥2 articles: **5,580** rows (`qid` empty — W3 resolves names).
- Top names include noise that is not a person (`los angeles`), as the W1 research warned.

## `wikidata-humans` (rule b)

- SPARQL COUNT of humans (`P31=Q5`) with ≥1 Wikipedia sitelink on QLever:
  **4,848,635** at run time (research file measured 4,848,524 earlier; review
  re-measure was 4,848,541 — small index drift).
- Wikidata SPARQL has no per-day history; the `--date` is a retrieval label only.
- CSV is a **sample**: top-N by `wikibase:sitelinks` (requested 1000; **994** unique
  QIDs after de-dup of SPARQL rows). `count` = sitelink total (all Wikimedia
  projects), not Wikipedia-only.
- Top of sample: Jesus Christ (347), Barack Obama (341), Donald J. Trump (336),
  William Shakespeare (336), Adolf Hitler (329).

## Offline tests

Recorded fixtures under `tests/fixtures/discovery/` (Yoruba + Hausa tops for
2026-11-04, truncated GKG for 2026-11-06, Wikidata count + top-5) drive
`tests/test_discovery.py`. No network in those tests.

## Scope guard

`popindex/discovery/` is imported only from the `discover` CLI branch in
`popindex/__main__.py` (lazy). Scoring, sources, update, and validate do not
import it.
