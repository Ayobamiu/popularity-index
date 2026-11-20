# Logbook: rt-report-r2-part1 (2026-11-07)

## What was tried
- Read SPEC.md, ROADMAP-v2.md, and the existing `redteam/REPORT.md` (v1 attacks 1–10 only in
  the Summary; "Not yet attacked" already had short round-2 pointers).
- Pulled facts only from `logbook/2026-11-07-rt-{sybil,split-floor,month-end,late-data}.md`,
  `redteam/round2/rt-*.md`, `research/v2/redteam-fixes/*.md`, `research/v2/W9-W10-redteam.md`,
  and the four `tests/redteam/test_r2_*.py` files. Checked `decisions/` for any owner answer on
  these fixes (only `W6-location.md` exists; none of sybil / split-floor / month-change /
  late-data).
- Appended `## Round 2 (v2)` to `redteam/REPORT.md` with four subsections (R2-1…R2-4), updated
  the Summary table, and rewrote `## Not yet attacked` to mark the finished attacks covered and
  list the four still pending. No code or tests changed.

## What was learned
- All four finished attacks already had detailed write-ups under `redteam/round2/` and fix memos
  under `research/v2/redteam-fixes/`; the gap was only the main REPORT.
- Fix status for all scoring-side proposals is still **awaiting owner decision (h-rt-fixes)**.
  Late-data alone already landed three storage fixes (E1, E2, F2); C2/D remain open.
- Numbers copied carefully from the sources (e.g. Wikipedia share 0.722 / 0.917, #151 → #82 /
  #55; Sybil #105 → #0 at k=20; month_change +0.297 / +0.221; late-data 0.143 → 0.5 / 0.321).

## Dead ends
- None. No decisions files override the default h-rt-fixes status.

## Later tasks must know
- Owner tasks still needed: `decisions/sybil.md`, `decisions/split-floor.md`,
  `decisions/month-change.md`, and the late-data Q-LD1/Q-LD2 (plus related policy Q1).
- Pending round-2 attacks to write up when done: discovery spam, alias hijacking, weight gaming,
  geo spoofing.
- Do not loosen the measured bounds in the four `test_r2_*.py` files after a fix; tighten them.
