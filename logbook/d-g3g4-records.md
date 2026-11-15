# Logbook: d-g3g4-records

**Date:** 2026-11-14  
**Task:** G-3/G-4 admission records (mastodon, ccnews) and W6 Q1–Q8 record  
**Scope:** records only; no scoring-code change.

## What was tried

1. Read SPEC.md, ROADMAP-v2.md, METHOD.md; gap text in
   `research/v2/final-gaps.md` (admission-records note + G-4 W6 Q1–Q8);
   admission format in `docs/admission.md` / `popindex/kinds.py` /
   `data/v2/sources.toml`; owner decisions `w4-weights.md`, `W2-platforms.md`,
   `W6-location.md`, `W6-geo-fixes.md`; research `W6-location.md` §3 and Q1–Q8.
2. Created `decisions/admission/mastodon.md` and
   `decisions/admission/ccnews.md` in the documented admission format.
3. Extended `decisions/W6-location.md` with a Q1–Q8 vs §3 table; delegated
   decisions only for Q4 and Q8 (not covered by §3).
4. Pointed `docs/admission.md` at the two new admission files.

## What was learned / decided

- **Admission (mastodon, ccnews):** both already have registry rows and plugins.
  Records stated the facts: built under W2 "get the free ones first"; kind and
  operator as in `sources.toml`. At this task, kind/operator owner sign-off was
  not invented here. **Superseded 2026-11-14** by task `h-v2-signoff` /
  `d-admission-signoff`: owner `"1a, 2a"` recorded in
  `decisions/admission/{mastodon,ccnews}.md`.
- **W6 Q1–Q8:** §3 approval ("W6: a.") covers Q1 (a), Q2 (a), Q3 (b), Q5 (a),
  Q6 (a), Q7 (a). Not covered: Q4 and Q8.
  - **Q4 delegated (standing rule 2026-11-09):** (a) GDELT press participates in
    the same country score (confined to §3 `gdelt_geo` → `region_scores`).
  - **Q8 delegated (standing rule 2026-11-09):** (b) no language lens for now
    (confined to §3 CLI surface).

## Dead ends

- None. No code path needed changing; no human task (no option would change the
  goal, frozen v1 contract, or a W1–W11 workstream).

## Later tasks must know

- Mastodon/ccnews kind/operator sign-off is recorded (task `h-v2-signoff`,
  2026-11-14). Any other pre-W4 plugins without per-platform admission files
  still need their own records when admitted.
- W6 Q1–Q8 are now on record in `decisions/W6-location.md`; do not re-ask unless
  changing beyond §3.
- Google Trends regions (Q3 option c) remain an owner+alpha item, not opened here.
