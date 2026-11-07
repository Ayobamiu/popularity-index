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
