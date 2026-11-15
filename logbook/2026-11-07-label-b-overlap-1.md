# Logbook: Second independent labeller — W3 overlap set (labeller B)

**Date:** 2026-11-07  
**Task:** `label-b-overlap-1`  
**Workstream:** W3  
**Decision gate:** `decisions/w3-labelling.md` — owner chose **B** (second independent AI on the 80-row overlap for κ). Proceeded.

## What was done

- Read `guideline.md`, then labelled all 80 rows of `data/v2/labels/batches/overlap.csv` from `mention_text` only.
- Wrote `data/v2/labels/batches/labels-b-overlap.csv` (`mention_id,label_qid,rationale,labeller`), same order as `overlap.csv`.
- Labeller column: `AI agent: Composer`.
- Did **not** open any `labels-a-*.csv` file or historical label dumps.
- QIDs looked up in `data/v2/aliases.csv.gz` when present; otherwise Wikidata search API after the person was identified from the text (Lisa Marie Presley, Alexander Hamilton, Mike Tyson, Debbie Harry, Linda Hamilton, Steve McManaman, Boris Brejcha, Adele Fátima).

## Label mix (overlap)

- Specific QID: 65
- `NOT_PERSON`: 13
- `OTHER_PERSON`: 2 (`m0108` Boris Cherney; `m0256` Adam Drake)
- `CANT_TELL`: 0

## Hard / borderline cases

- **m0019 / m0217 Drake @ Wiesn:** rapper/celebrity entertainment cues → `Q33240` (not explorer/software).
- **m0151 Adele Fátima:** carnival muse after knee injury → `Q16142686`, not Adele Adkins.
- **m0139 tribute a Adele:** tribute show → singer `Q23215`.
- **m0221 / m0216 Psy:** misspelled “pay” and “psy op” slang → `NOT_PERSON`.
- **m0172 KSI:** killed-or-seriously-injured road stats → `NOT_PERSON`.
- **m0290 Drake Software:** tax product → `NOT_PERSON`.
- **m0256 Adam Drake:** murder sentencing → `OTHER_PERSON`.
- **m0271 El Macca:** Steve McManaman memoir nickname → `Q294501`.
- **m0306 / m0296 short aliases:** Debbie Harry and Linda Hamilton bios → those people, not unrelated Harry/Hamilton senses.
- **m0108 Boris Cherney:** Claude Code / Threads tagging → `OTHER_PERSON` (no reliable QID used).

## Checks

- Frozen v1 contract unchanged.
- No `.py` / lockfile delta expected → fast pytest skipped.
- Label CSV asserts (order, codes, unique ≥25-char rationales, no “Text refers to…”) to be run at task end.

## For later tasks

- Compute Cohen’s κ vs labeller A on the overlap; owner settles disagreements and audits 10% under protocol B.
- Do not copy these labels into frame batches; they are agreement-only.
- Matching policy / recall floor / redirect pageviews remain undecided elsewhere.
