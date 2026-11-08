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
- Scoring / source method questions in `research/v2/W6-location.md` Q1–Q4 and Q6–Q8 (sum-then-rank vs alternatives, global vs World-from-countries, launch sources, GDELT press treatment, per-region weights, not-published countries, language lens) are **not** settled by this contract-text approval alone unless a separate owner decision records them.
- Q5 (separate `LocatedObservation` + `geo_registry()`) is settled only insofar as it is already part of the approved §3 contract text.
