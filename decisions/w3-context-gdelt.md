# Decision W3: how policy P reads a GDELT GKG row

**Delegated decision (owner standing rule 2026-11-09)**

**Date:** 2026-11-14
**Task:** `b-g3-gdelt` (G-3 part 1). Logbook: [logbook/b-g3-gdelt.md](../logbook/b-g3-gdelt.md)
**Workstream:** W3 (names)
**Builds on:** [w3-names.md](w3-names.md) (owner: "Q1 P (precision-first) …"; item 7: whole-name
PERSONS matching "is allowed only as part of how P matches GDELT names"),
[w3-escalation.md](w3-escalation.md) (keep P, no model matcher),
[research/v2/W3-context-matching.md](../research/v2/W3-context-matching.md) §GDELT (the plan).
**Code:** `popindex/names/policy.py::attribute_document`, `popindex/sources/gdelt_gkg.py`,
`scripts/refresh_gdelt.py`.

## Idea in one plain sentence

A GDELT article counts for someone only when one of their names is a whole entry in the article's list
of people, and a shared name like "Lisa" counts only when the same article's lists of people and
organisations also contain one of that person's fixed context words.

## What the plan already fixed (not re-decided here)

* Names match only as whole entries of the PERSONS list, never as a substring of the folded field.
* Unique aliases count directly; ambiguous aliases count only when exactly one candidate's P context term
  is present; each document counts once per person. P's parameters stay pinned (`parameters_sha256`
  unchanged; checked by `tests/test_gdelt_policy_p.py::test_p_parameters_unchanged`).
* The context document is the row.

## Choices the plan left open

### 1. Which row fields form the context document

The committed route reads GDELT **1.0** daily GKG files, whose columns are `DATE NUMARTS COUNTS THEMES
LOCATIONS PERSONS ORGANIZATIONS TONE CAMEOEVENTIDS SOURCES SOURCEURLS` (header of
https://data.gdeltproject.org/gkg/20260915.gkg.csv.zip, read 2026-11-14). There is no ALLNAMES column
(that is GKG 2.1, `V2.1ALLNAMES`, per the GKG 2.1 codebook
http://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf).

| Option | Trade-off |
|---|---|
| A. PERSONS + ORGANIZATIONS **(chosen)** | Exactly the fields the plan names that exist in GKG 1.0. Low recall for ambiguous mononyms, by design of P. |
| B. A + THEMES | Theme codes (e.g. `TAX_FNCACT_SINGER`) would match P's field words by substring, which is a new, unevaluated term mapping; the plan marks the mapping **[unverified]**. Would effectively widen P's terms without a sealed evaluation (w3-names.md item 4). |
| C. A + SOURCEURLS | URL slugs often contain the headline, so recall rises, but it is text the plan did not name, and a publisher controls the slug (a cheap place to plant a context word). |
| D. Switch to GKG 2.1 for ALLNAMES | Different files (15-minute batches), new download volume and a new snapshot route; out of scope for this fix. |

**Choice: A.** It is the plan's context document restricted to columns that exist, and adds no new term
mapping, so P stays exactly as evaluated.

### 2. Which aliases are looked up

| Option | Trade-off |
|---|---|
| a. Only the `people.csv` name (v1's name list) | Simplest; misses unique full names such as "Lalisa Manobal" or "Aubrey Graham" that the plan says should count directly. |
| b. Every alias in the committed W3 alias table `data/v2/aliases.csv.gz` **(chosen)** | Same table and uniqueness rule (C2) already approved for Wikipedia redirects; unique full names count directly as the plan says. A whole-entry match keeps redirect-style aliases from matching inside longer names. |

**Choice: b.** It is the table P is defined on; nothing GDELT-specific is added.

### 3. Folding and splitting entries

PERSONS entries are split on `;`, folded with `fold_alias` (lowercase, diacritics stripped, the same fold
v1 used), inner whitespace collapsed, duplicates within a row dropped. A row's NUMARTS is added once for
each person the row counts for. No per-person tuning.

### 4. Caches

Day caches now live in `data/raw/gdelt/bulk-p/` and are stamped with the matcher id, P's
`parameters_sha256`, the alias table's sha256 and the context fields; a cache made under another matcher
or another alias table is never reused, so a stale count cannot leak into the snapshot.

## What this does not change

The Definition, P's parameters, the W4 weights, the v1 contract (`tests/acceptance/`,
`popindex/types.py`), and other sources. `scripts/refresh_gdelt_geo.py` (W6 geo snapshot) still uses the v1
substring rule; moving it to this matcher is a follow-up (noted in the logbook).
