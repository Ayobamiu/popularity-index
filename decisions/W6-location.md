# Decision W6: Location and v2 contract

**Date:** 2026-11-06  
**Task:** `h-w6-v2`  
**Workstream:** W6 (research queries: by date, period and location)

## Question asked

Whether to attribute attention to countries (so the index can be scored by date and location) and, because the frozen v1 `Observation` has no location field, whether to add a v2 contract alongside v1 (never editing v1). The item put to the owner as **PIndex #6** proposed: attributing attention as "N people paid attention to person A in country B on day D" using Wikimedia per-country pageviews (published with differential privacy) and GDELT source countries, plus adding that v2 contract beside the frozen v1 contract.

## Owner answer (verbatim)

> i approve of PIndex #6.

## Context recorded with the answer (not owner words)

Claude recorded that "#6" is the location item from the list the owner approved. The owner gave this approval before `research/v2/W6-location.md` existed, so the approval is of that direction; the exact v2 contract text has not been reviewed by the owner.

## What this allows

- Proceed in the **direction** of country-level attention attribution: "N people paid attention to person A in country B on day D".
- Treat **Wikimedia per-country pageviews** (differential privacy) and **GDELT source countries** as the approved source direction for that attribution.
- Add a **v2 contract alongside the frozen v1 contract**, and **never edit** `tests/acceptance/`, `popindex/types.py`, or other v1 contract surfaces.

## Ambiguous — do not build from this answer alone

- Exact **v2 contract text** (types, fields, tests, APIs): not reviewed by the owner; needs a later owner review of the proposed text before freezing or implementing against it.
- **Scoring / ranking rules** for per-country or location-filtered indexes (how location interacts with arbitrage-freeness, weights, and the Definition): not stated in the verbatim answer.
- Other location signals mentioned in the roadmap research list but not in the #6 proposal (e.g. Wikipedia language editions, Google Trends regions): not explicitly covered by "#6".
- Any concrete implementation of location on observations, queries, or sources: blocked until the v2 contract text is written and approved.

## v2 contract text

**Date:** 2026-11-07  
**Task:** `h-w6-contract`  
**Workstream:** W6 (research queries: by date, period and location)  
**Research:** [research/v2/W6-location.md](../research/v2/W6-location.md) (§3, "What a v2 contract needs")

### Question asked

Whether to approve the proposed v2 contract text written in `research/v2/W6-location.md` (alongside the frozen v1 contract, never editing v1). Option **(a)** was to approve that v2 contract exactly as written there.

### Owner answer (verbatim)

> W6: a.

### Context recorded with the answer (not owner words)

Option (a): approve the v2 contract exactly as written in `research/v2/W6-location.md`.

### What this allows

- Treat the v2 contract proposal in `research/v2/W6-location.md` §3 as **owner-approved exactly as written**.
- Add a **new** contract surface alongside frozen v1: `popindex/types_v2.py` (`LocatedObservation`, `LocatedSource`), `popindex/geo.py` (`region_scores` / `region_daily_scores`), `tests/acceptance_v2/`, tag `contract-v2`, separate `geo_registry()`, and the CLI / METHOD / red-team hooks spelled out in that §3 text.
- Keep v1 bit-identical: never edit `tests/acceptance/`, `popindex/types.py`, or otherwise change the frozen v1 contract.

### What this does not allow / does not decide

- **Not** editing or relaxing the frozen v1 contract.
- **Not** changing the approved §3 contract text without a new owner decision.
- **Not** a blank cheque to invent a different type shape (e.g. subclassing v1 `Observation` with optional `location`) or a different acceptance layout than the approved text.

### Q1–Q8 vs the approved §3 contract (task `d-g3g4-records`, 2026-11-14)

Owner answer **"W6: a."** approved `research/v2/W6-location.md` §3 exactly as written.
Each research question below is recorded as: covered by that §3 text, or not.
Where §3 does not cover the question, a **Delegated decision (owner standing rule
2026-11-09)** follows, confined to the approved §3 contract (no change to what the
index measures, no break of SPEC's three criteria, no edit of frozen v1).

| Q | Topic | §3 covers it? | Settled as |
|---|---|---|---|
| Q1 | Country/region score rule | **Yes** — §3 `region_scores` = v1 `period_score` on region-summed counts; split/relabel/aggregate/pump acceptance tests | **(a)** sum-then-rank |
| Q2 | Headline global = Σ countries? | **Yes** — §3 separate `geo_registry()`, v1-untouched acceptance test | **(a)** global stays v1; location is a separate lens |
| Q3 | Launch location sources | **Yes** — §3 names located-only sources `wikipedia_geo` and `gdelt_geo` (same pair as owner #6 direction); Trends not in §3 | **(b)** Wikimedia DP + GDELT source country |
| Q4 | GDELT press as attention in B? | **No** — §3 admits `gdelt_geo` as a located source but does not say whether it shares the country score or a separate press view | see delegated decision below → **(a)** |
| Q5 | v2 type shape | **Yes** — §3 separate `LocatedObservation` + `geo_registry()` | **(a)** |
| Q6 | Weights per region | **Yes** — §3 uses unchanged v1 pipeline on region counts; `index.py` untouched (recompute, no reuse hook) | **(a)** recompute |
| Q7 | Not-published countries | **Yes** — §3 acceptance *no imputation* (empty, not GDELT-only); further gate detail in [W6-geo-fixes.md](W6-geo-fixes.md) | **(a)** no located reader data / no impute |
| Q8 | Language lens (`--language`) | **No** — §3 CLI is `--country` / `--region` only | see delegated decision below → **(b)** |

#### Q1 (covered)

§3 item 2 defines `region_scores(observations, region, start, end) =
v1 period_score on region-summed counts`, which is research option **(a)**
sum-then-rank. Options (b) average-of-country-scores and (c) country-as-platform
are incompatible with the §3 acceptance tests (split/relabel/consistent
aggregate) and are not available under this approval.

#### Q2 (covered)

§3 keeps located sources out of v1 `registry()` and requires the *v1 untouched*
acceptance test. That is research option **(a)** (A1: global stays v1; location
is a separate lens). Option (b) rebuilding the headline from located data would
edit the v1 method and is not allowed by this approval.

#### Q3 (covered)

§3's type/discovery text names `wikipedia_geo` and `gdelt_geo` as the
located-only sources kept out of v1. That matches research option **(b)** and
the earlier #6 direction (Wikimedia DP + GDELT source country). Option (c)
Google Trends regions is not in §3 and still needs a separate owner decision
plus an approved alpha application ([W2-platforms.md](W2-platforms.md)).

#### Q4 — Delegated decision (owner standing rule 2026-11-09)

**Not covered by §3 alone.** Research options: (a) count GDELT press-in-B as one
platform inside the country score; (b) separate "press" view only; (c) exclude.

- **Options / trade-offs:** (a) uses both §3 sources in one `region_scores` call
  (m = 2, clearer pump bound) but mixes reader location with outlet location;
  (b) is purer but each view then has m = 1 and needs a second query surface §3
  does not define; (c) would leave `gdelt_geo` unused contrary to §3 naming it.
- **Choice: (a)** — `gdelt_geo` rows participate in the same country/region score
  as `wikipedia_geo`, labelled press-in-B; press-only countries are still refused
  under [W6-geo-fixes.md](W6-geo-fixes.md) Q1 a. Confined to §3: both sources
  already feed `geo_registry()` → `region_scores`.
- **Idea in one sentence:** press written in a country counts in that country's
  ranking alongside readers there, so two platforms check each other, while a
  country with only press and no readers is not ranked as if readers were seen.

#### Q5 (covered)

§3 item 1 is research option **(a)** (separate `LocatedObservation` with
`.to_v1()` and separate `geo_registry()`). Option (b) subclassing v1
`Observation` is explicitly the shape §3 rejects.

#### Q6 (covered)

§3 requires zero changes to `popindex/index.py` and runs the ordinary v1
pipeline on region-summed counts, which recomputes weights inside the region.
That is research option **(a)**. Option (b) reusing global weights needs a core
hook §3 forbids.

#### Q7 (covered)

§3 acceptance *no imputation* is research option **(a)**. Option (b)
GDELT-only fallback for the 16 not-published countries is forbidden by that
test. [W6-geo-fixes.md](W6-geo-fixes.md) (owner "Q1 a, Q2 a, Q3 c") adds the
reader-signal gate and DP interval without changing this (a).

#### Q8 — Delegated decision (owner standing rule 2026-11-09)

**Not covered by §3 alone.** Research options: (a) add a language lens
(`--language`); (b) no language lens for now.

- **Options / trade-offs:** (a) is free on existing edition data but language is
  not place, and §3's CLI/contract surface has only `--country` / `--region`;
  (b) keeps the product inside the approved contract and can be revisited later.
- **Choice: (b)** — no `--language` / language lens under this approval.
  Confined to §3: do not extend the contract surface beyond what §3 lists.
- **Idea in one sentence:** we score places by country codes first, and do not
  pretend a Wikipedia language edition is a country.
