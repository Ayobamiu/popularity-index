# Survey and long-run-fame agreement (W7 M3, M4)

Checks per `research/v2/W7-preregistration.md` (thresholds fixed before measuring;
this report never moves them). Index side: `period_score` over the full window from
every registered source's committed snapshot. Correlation: `popindex.validate.spearman`.

Window: 2025-01-01..2026-10-31; sources: bluesky, gdelt, hackernews, wikipedia; observations: 558180; people scored: 210.

## M3 — YouGov UK fame %

**FAIL** — Spearman rho = 0.590 over n = 149 people (bar: rho ≥ 0.60 over ≥ 100 people).

Reference: `data/reference/yougov_uk.csv` column `fame_pct` (149 people); 0 without a period score.

## M4 — Pantheon HPI

**FAIL** — Spearman rho = 0.365 over n = 208 people (bar: rho ≥ 0.50 over ≥ 100 people).

Reference: `data/reference/pantheon.csv` column `hpi` (208 people); 0 without a period score.


## Data provenance (b-w7-surveys, 2026-11-07)

### YouGov UK (`data/reference/yougov_uk.csv`, 149 rows)

* Built by `scripts/fetch_yougov_uk.py`. For each of the 210 reference people it tried slug
  candidates (v1 US slug first, then title/name variants) at
  `https://yougov.co.uk/topics/entertainment/explore/public_figure/<Slug>`, which redirects to
  `https://yougov.com/en-gb/topics/public_figure/<Slug>`. It kept only pages whose embedded state
  says `"namespace":"uk"` and carries the `/rating_data/scores/` JSON with a `fame` value. Every
  attempt, hit or miss, with the slugs tried, is in `data/reference/yougov_uk_raw.jsonl`.
  Figures are copied as published. Nothing is estimated or imputed.
* Each row's `source_url` is the `/en-gb/` page the figure came from. `period` is the
  "Data collection period" label on the UK ratings listing
  (https://yougov.co.uk/ratings/entertainment/fame/people/all), which read "Third quarter of
  2026" on 2026-11-07, plus the page's interview count.
* Coverage: 149 of 210 people have a UK page, against 148 in the research sweep in
  `research/v2/W7-checks.md`. Bong Joon-ho is the extra one, found via the hyphen→underscore
  slug variant. All 149 pass the name audit. Three YouGov names differ from ours but were
  checked by hand as the same person: "King Charles III" for *Charles III* (Q43274) failed the
  automatic check and was added to the alias list **before** the check was first run; "Pope
  Leo XIV" for Leo XIV matches the enwiki title, and "Dalai Lama" for Tenzin Gyatso matches via
  an existing alias. The 61 people without a UK page are listed as misses in the raw file.

### Pantheon HPI (`data/reference/pantheon.csv`, 208 rows)

* Source: the Pantheon 2025 person dataset,
  https://storage.googleapis.com/pantheon-public-data/person_2025_update.csv.bz2, linked from
  https://pantheon.world/data/datasets. Downloaded 2026-11-07: 12,354,476 bytes, HTTP
  Last-Modified Fri, 25 Jul 2025, SHA-256 in `data/reference/pantheon.meta.json`, 126,582 rows.
* Licence: CC BY-SA 4.0 (https://pantheon.world/en/data/permissions). The committed file is
  only the subset for our people. Its first line is an attribution and licence header, and each
  row's `source_url` is the person's Pantheon profile page. Citation: Yu et al. (2016),
  doi:10.1038/sdata.2015.75.
* Match: an exact join of `wd_id` to `person_id` (Wikidata QID), no name matching. 208 of 210
  matched. The two without a match, Caitlin Clark (Q106298476) and Kai Cenat (Q113818347), are
  excluded from M4 and reported here. Built by `scripts/build_pantheon.py`.

## Reading the results (diagnostic, no thresholds moved)

* Each check was measured once on the inputs above, with the pre-registered bars unchanged
  (`YOUGOV_UK_THRESHOLD = 0.60`, `PANTHEON_THRESHOLD = 0.50`, `MIN_PEOPLE = 100`, pinned by
  `tests/test_check_surveys.py::test_thresholds_match_preregistration`). Under the failure rule
  in §4 of the pre-registration, both FAILs stand. A near-miss is not grounds to change a bar
  or the data.
* For context only: on the same snapshots the frozen v1 US check (`validate.run()`) gives
  rho = 0.601 over 169 people, just over its 0.60 bar. The UK panel at 0.590 falls just short of
  that same bar. Agreement with UK fame is at the same level as with US fame, but it does not
  clear the bar.
* Pantheon HPI measures long-run historical fame. Its rho of 0.365 is a moderate positive
  association, well below the large-effect bar of 0.50. Current attention over 2025–26 and
  lifetime fame across Wikipedia language editions diverge for this universe, which mixes
  long-dead figures (e.g. Mother Teresa, Steve Jobs) with recent internet figures.
