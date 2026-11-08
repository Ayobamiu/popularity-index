# Logbook: record owner decision geo-spoofing fixes (2026-11-08)

Task: `d-geo-fixes` (code). Record only; no method or product code changed.

## What was done

- Created `decisions/W6-geo-fixes.md` from the `h-geo-fixes` task result.
- Quoted the owner answer verbatim in a blockquote: `Q1 a, Q2 a, Q3 c`
- Restated the three questions from the `h-geo-fixes` brief (G8 reader-signal gate, thin-country uncertainty, press-geo hardening) with the lettered options that were put to the owner.
- Separated assistant context (option letter → meaning mapping; Q3 deferral even though the ask recommended (a) when Q1(a) is chosen) from owner words.
- Listed **Allows** and **Does not allow** per item: Q1, Q2, Q3.
- Left `tests/acceptance/`, `popindex/types.py`, METHOD.md, and all product code untouched.

## Assumptions

- Decision date is 2026-11-08 (task / user_info date); the verbatim string comes from the `h-geo-fixes` result supplied to this task (duplicated once in the task brief).
- Letter meanings are taken from the `h-geo-fixes` human-task brief (also mirrored in Cortex's recorded brief for that task), not invented from `redteam/REPORT.md` alone.
- Q1 (a)'s "refuse or label" wording is recorded as stated; this record does not pick refuse vs label beyond what option (a) already says.
- Q3 (c) is defer-and-document even though Q1 (a) was also chosen; builders must not treat the ask's conditional recommendation as overriding the owner's letter.

## For later tasks

- Build Q1 (a) reader-signal gate + mixed-region drop of not-published press, and Q2 (a) people-count + DP-noise rank intervals, only as this file allows.
- Do **not** build distinct-outlet counting or domain down-weighting from this file; Q3 is deferred.
- Flip R2-9 MEASURED-SUCCESS geo tests on purpose when approved fixes land; do not weaken other tests.
- Do not edit `tests/acceptance/` or `popindex/types.py`.
