# Decision W4 + W11: Count types, weights, and Definition

**Date:** 2026-11-07  
**Task:** `h-w4-v2`  
**Workstream:** W4 + W11 (kinds of counts and their weights; Definition)  
**Research:** [research/v2/w4-weights.md](../research/v2/w4-weights.md)

## Question asked

From `research/v2/w4-weights.md` (Questions for the owner), plus the red-team Bpin view on pinning active kinds:

- **Q1. Taxonomy.** Which types? (a) five types (consumption, mentions, engagement, creation, following); (b) same, but split mentions into *news* (GDELT, CC-News) and *social posts* (Bluesky, HN, Mastodon); (c) fewer types. Recommended **(b)**.
- **Q2. Stocks.** How do following/subscriber counts enter? (a) not at all; (b) as daily change; (c) as the level. Recommended **(b)**.
- **Q3. Type weights.** (A) fixed numbers chosen now; (B) equal per populated type; (C) pre-registered data procedure frozen after fitting. Recommended **B**.
- **Q4. Within a type.** How do platforms of one type share its weight? (a) equally per declared operator, exact copies merged; (b) v1 redundancy (GLS) inside the type; (c) equally per source, no merging. Recommended **(a)**.
- **Q5. People vs actions.** When a platform offers both, which one? (a) prefer counts of people; (b) leave it to each plugin. Recommended **(a)**.
- **Q6. Agreement.** Drop v1's agreement factor and check new platforms at admission, or keep a 0/1 gate? Recommended: **drop it**, check at admission.
- **Q7. Definition.** (a) shorter 39-word draft (Definition 115 words); (b) longer draft (131 words, fails ≤120); (c) owner wording. Recommended **(a)**.
- **Bpin (your view).** Pin the list of active kinds; it changes only by owner decision (closes red-team G2c). Every new platform, its declared kind, and its operator are human-reviewed at admission (never a daily step).

## Owner answer (verbatim)

> I share your view. I agree with every recommendation. To butress, how many platforms are there; i agree, adding new platform should be human reviewed.

## Context recorded with the answer (not owner words)

- **"every recommendation"** means: Q1 taxonomy **(b)** (five kinds with mentions split into news and social posts); Q2 follower counts as daily change **(b)**; Q3 equal weight per populated kind **(B)**; Q4 within a kind, split equally per declared operator with exact copies merged **(a)**; Q5 prefer counts of people over actions **(a)**; Q6 drop v1's agreement factor, check new platforms at admission; Q7 the short 39-word Definition draft **(a)** (Definition 115 words).
- **"your view"** adds: the list of active kinds is pinned and changes only by owner decision (**Bpin**, closes red-team G2c). The owner also approves that every new platform, its declared kind and its operator are human-reviewed at admission (never a daily step). This also settles red-team items 1 (Sybil) and 2 (noisy split), which the owner deferred to W4: they are handled by per-kind fixed shares split per operator, not by a separate operator-voting fix.
- The owner's "how many platforms are there" is a clarifying question in the answer, not a new method choice.

## What this allows

- **Taxonomy (b):** five kinds, with mentions split into news (GDELT, CC-News) and social posts (Bluesky, HN, Mastodon).
- **Following as daily change (b):** follower/subscriber stocks enter as new followers per day inside the following kind.
- **Equal weight per populated kind (B):** each populated kind gets an equal share.
- **Within-kind split (a):** within a kind, weight splits equally per declared operator; exact copies merge.
- **Prefer people counts (a):** when a platform offers both people and action counts, prefer counts of people.
- **Drop v1 agreement factor:** rely on admission review for new platforms instead of the data-driven agreement weight.
- **Definition draft (a):** use the short 39-word Definition draft (Definition at 115 words).
- **Bpin:** the active-kinds list is pinned and changes only by owner decision.
- **Human review at admission:** every new platform, its declared kind, and its operator are human-reviewed at admission (not a daily step).
- **Sybil / noisy-split handling via this scheme:** per-kind fixed shares split per operator (no separate operator-voting fix).

## What this does not allow / does not decide

- **Not** taxonomy (a) or (c); **not** following as level or excluded; **not** fixed owner-chosen type numbers (A) or data-derived type weights (C); **not** within-type GLS (b) or equal-per-source-no-merge (c); **not** leaving people-vs-actions to each plugin; **not** keeping the v1 agreement factor as a scoring lever; **not** the longer Definition draft (b) or ad-hoc owner wording (c) in place of (a).
- Exact current platform count (the owner's clarifying question) is not answered in this record.
- Implementing Method/Definition/scoring changes is out of scope for this record-only task; later builders may change scoring only as this decision allows.
- No change to the frozen v1 contract (`tests/acceptance/`, `popindex/types.py`) from this decision alone.
