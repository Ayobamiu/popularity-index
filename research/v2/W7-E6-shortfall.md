# W7 E6 shortfall — owner decision needed

Status: **decided** — see [`decisions/w7-events.md`](../../decisions/w7-events.md) (owner answer
"A", read as option 1 below). E6 is **waived for 2026-Q4 only** (9 < 10; the window truncates the
quarter to October). The frozen file (SHA-256 `d13c32ca…495b`) is unchanged, and the single
attempt-3 measurement (recall 0.92, 184/200) is the measurement of record; it was not re-run.
The W7 event check is reported as **PASS** with this waiver in `research/v2/results/events.md`.
**Blindness:** recall was not computed blind: it was first seen on 2026-11-07 18:10:55 -08:00
in commit `8277829`, the same commit as the first freeze.

The original analysis, as put to the owner, follows unchanged.

## Fact

- Rule E6 (`research/v2/W7-preregistration.md` §1): every calendar quarter
  2025-Q1 … 2026-Q4 must hold ≥10 events by event date.
- Window (`data/reference/WINDOW`): 2025-01-01..2026-10-31 — so **2026-Q4 is only
  October 2026**.
- Unique dated events in October 2026 across frozen inputs:
  - `data/reference/events.csv`: **0**
  - `data/reference/events_v2/part1.csv`: **2** (Cotillard 2026-10-21; Messi 2026-10-23)
  - `data/reference/events_v2/part2.csv`: **7** (Sheinbaum, KSI, Trump, Wozniak, Allende,
    Zelenskyy, Lula)
  - Total unique `(person_id, date)`: **9**
- All 9 are present in the merged file. None were dropped by E11. Cap-at-200 kept every
  Q4 row.

Sources for the count: the three CSVs above (committed in this repo); window file
`data/reference/WINDOW`; rule text in `research/v2/W7-preregistration.md` lines 46–47.

## Options for the owner

1. **Waive E6 for 2026-Q4 only** (accept 9/10 because the window truncates the quarter).
   Trade-off: breaks the a-priori quota symmetry; needs a recorded decision.
2. **Extend discovery** beyond part1/part2 to find ≥1 more October-2026 event under E8–E12.
   Trade-off: new research task; must still obey no-looking and E9 documentation.
3. **Shorten the window** so 2026-Q4 is not required (e.g. end at 2026-09-30).
   Trade-off: method change affecting other checks; needs a recorded decision.
4. **Lower E6 to ≥9** for every quarter. Trade-off: changes a pre-registered threshold;
   only allowed via `decisions/`.

## Recommendation

Option **2** if a documented October-2026 event exists in the universe; else option **1**
with an explicit one-quarter waiver, because inventing a row is forbidden and the shortfall
is an artifact of a one-month “Q4” under the frozen window.

## Idea in one plain sentence

We are one verified October-2026 event short of the pre-registered quarterly floor, and only
the owner can waive that floor or authorize more discovery.
