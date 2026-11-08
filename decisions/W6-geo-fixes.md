# Decision: Geo-spoofing fixes for per-country rankings

**Date:** 2026-11-08  
**Task:** `h-geo-fixes`  
**Workstream:** W6 / W9–W10 (location lens; red-team R2-9 / A8)  
**Research:** [redteam/REPORT.md](../redteam/REPORT.md) (section "Round 2: geo spoofing against the built per-country lens", attacks G4–G9; "Fixes needed")

## Question asked

Three measured per-country spoofing holes from R2-9, put to the owner together. Idea in one sentence from the ask: don't publish a country ranking as more certain than its data allows.

1. **Q1 — G8 reader-signal gate.** (a) Recommended: refuse or label "press only" any country with no Wikimedia reader rows, and drop not-published countries' GDELT rows from mixed regions (so `RU,FR` scores like `FR`); this rule depends on whether a source is present, not on a tuned threshold. (b) Leave as is and document the hole.
2. **Q2 — thin-country uncertainty (G5/G6).** (a) Recommended: publish the number of people ranked and a DP-noise rank interval next to each country rank. (b) Require at least k people or at least 2 sources before ranking a country (a cutoff; W9 asks us to avoid). (c) Do nothing.
3. **Q3 — press-geo hardening (G7).** (a) Count distinct outlets instead of articles in `gdelt_geo` (needs per-domain data from the GKG route). (b) Down-weight new or low-history domains (adds a tuned parameter). (c) Defer and document. The ask's recommendation was (a) if Q1(a) is approved, otherwise (c).

## Owner answer (verbatim)

> Q1 a, Q2 a, Q3 c

## Context recorded with the answer (not owner words)

- The letter choices map to the options in the `h-geo-fixes` brief above (and in Cortex's human-task text), not to a re-derivation from research alone.
- **Q1 (a)** approved: refuse or label "press only" countries with no Wikimedia reader rows, and drop not-published countries' GDELT rows from mixed regions.
- **Q2 (a)** approved: publish people-ranked count and a DP-noise rank interval beside each country rank.
- **Q3 (c)** approved: defer press-geo hardening and document it. The ask recommended (a) when Q1(a) is chosen; the owner still chose (c). That is the decision; do not build outlet-count or domain-weighting from this answer.
- Global index and World-region behaviour were not put as choices here; R2-9 reported those held.

## Q1 — G8 reader-signal gate

### Allows

- Refuse, or label "press only", any country query whose Wikimedia reader rows are absent.
- Drop not-published countries' GDELT rows from mixed regions so e.g. `RU,FR` scores like `FR`.
- Treat the gate as presence-based (source present or not), not a tuned count threshold.
- Update METHOD / geo query / `region_query_allowed` (or equivalent) behaviour to match, and flip R2-9 G8 MEASURED-SUCCESS tests on purpose when the fix lands.

### Does not allow

- Leaving GDELT-only / press-only country rankings and not-published press leaking into mixed regions as the approved end state (option b).
- Inventing a tuned numeric cutoff in place of the presence-based gate.
- Changing the frozen v1 contract (`tests/acceptance/`, `popindex/types.py`).

## Q2 — thin-country uncertainty

### Allows

- Publish the number of people ranked next to each country rank.
- Publish a DP-noise rank interval next to each country rank.
- Keep ranking cutoff-free for this item (no minimum-people / minimum-sources bar from this decision).

### Does not allow

- Requiring ≥ k people or ≥ 2 sources before ranking a country as the approved fix (option b).
- Doing nothing about thin-country uncertainty (option c).
- Treating bare country ranks with no people-count / DP interval as the approved end state.

## Q3 — press-geo hardening

### Allows

- Defer changing how `gdelt_geo` counts press (keep documenting the G7 hole until a later owner decision).
- Leave article-based `gdelt_geo` counting in place for now.

### Does not allow

- Building distinct-outlet counting in `gdelt_geo` from this answer (option a).
- Building down-weighting of new or low-history domains from this answer (option b).
- Treating Q3 as closed by Q1(a) alone; press-geo hardening still needs its own later approval if builders want (a) or (b).
