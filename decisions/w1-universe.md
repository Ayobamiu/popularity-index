# Decision W1: Entry rule and score comparability

**Date:** 2026-11-07  
**Task:** `h-w1-v2`  
**Workstream:** W1 (open universe: everyone has an equal chance to be #1)  
**Research:** [research/v2/w1-universe.md](../research/v2/w1-universe.md)

## Question asked

From `research/v2/w1-universe.md` (and the follow-up on the miss audit):

- **Q1. Entry rule.** Who is on the list? Options A–E; recommended **D**: Wikidata humans with ≥1 Wikipedia article in any language as the universe, plus a mechanical daily shortlist (fixed pool + recently surfaced + yesterday's top K) for per-person API platforms. Idea in one sentence: "anyone the world has written a Wikipedia article about, in any language, can be ranked."
- **Q2. Comparability.** What does a score compare you against? Options A–D; recommended **C**: percentile against a fixed, versioned reference pool.
- **Q3.** If Q2 = C: how is the pool chosen and refreshed? Options A–C; **A** is top N per source over a base period plus a stratified sample (region × field), refreshed yearly as the recommended starting point.
- Follow-up: whether to require a Wikipedia article and publish a check on who that rule misses, and how often to refresh the Q3 reference pool (owner wanted more frequent than yearly).

## Owner answer (verbatim)

First message:

> q1: with my prior suggestions, i go with D (which you also recommended) q2: C (rec) q3: A, but it needs to be refreshed more frequently

Second message:

> on w1, i agree with your suggestion: yes, plus a published check on who it misses. quarterly check seems right

## Context recorded with the answer (not owner words)

- "your suggestion" was: the entry rule is "anyone with a Wikipedia article in any language can be ranked" (Q1 = D), plus a published audit of people the platforms show getting high attention who have no Wikipedia article, and how long until they get one.
- "quarterly" answers how often the Q3 reference pool is refreshed (more often than the yearly default in option A).
- The owner had questioned whether a Wikipedia article should be required, because Wikipedia notability is not popularity, and accepted it as the first requirement because it resists gaming and is credible, on condition that the miss audit is published.

## What this allows

- **Entry rule D:** universe = every Wikidata human with ≥1 Wikipedia article in any language; mechanical daily shortlist (fixed pool + recently surfaced + yesterday's top K) for platforms that can only be queried per person.
- **Comparability C:** scores as percentile against a fixed, versioned reference pool (joiners do not move others' scores).
- **Pool rule A, refresh quarterly:** top N per source over a base period, plus a stratified sample (region × field) from the universe, refreshed **quarterly** (not yearly).
- A **published miss audit**: people platforms show getting high attention who have no Wikipedia article, and how long until they get one.

## What this does not allow / does not decide

- **Not** entry rules A, B-alone, C, or E as the chosen universe design (Q1 = D only).
- **Not** live-universe rank (Q2 A), live-universe percentile / v1 Step 2 for the open universe (Q2 B), or absolute normalised counts (Q2 D).
- **Not** a pure random sample pool (Q3 B) or an owner-invented alternate pool rule (Q3 C).
- No change to the frozen v1 contract (`tests/acceptance/`, `popindex/types.py`) from this decision alone.
- Exact **N**, stratification recipe, shortlist window (e.g. "last 30 days"), and yesterday's top **K** are not fixed in the owner's words; they still need a pre-registered rule consistent with A/D/C before scoring changes.
- Implementing Method/Definition changes is out of scope for the record-only task that writes this file; later builders may change scoring only as this decision allows.
