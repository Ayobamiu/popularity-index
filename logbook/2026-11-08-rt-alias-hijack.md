# Logbook: red team R2-8 alias hijacking and fake handles (rt-alias-hijack-v3)

Date: 2026-11-08. Task: attack A5 / R2-8 (research/v2/W9-W10-redteam.md) against v1's GDELT
matching and the W3 resolver (`popindex/resolve.py`, `data/v2/aliases.csv.gz`). Committed data
and fixtures only. Write-up in redteam/REPORT.md (Round 2, R2-8), tests in tests/redteam/.

## What I did

1. Read the A5 spec, attack 7 (`tests/redteam/test_real_platform_pump.py`, the existing
   namesake simulation), `scripts/refresh_gdelt.py` (the bulk matcher that built the GDELT
   snapshot: `if folded_name in folded_PERSONS`), and `popindex/resolve.py` (R/P/B logic, the
   lexicographic prior tie-break).
2. Searched people.csv for within-universe substring collisions and found none. I then compared
   each mononym's GDELT rank with its other platforms: Lisa, Drake, KSI, Adele and Enya are
   GDELT outliers. The real matcher on a fixture GKG zip confirmed the substring cause
   (Murkowski → Lisa, Kenyatta → Enya, Aleksiev → KSI, Adeleke → Adele).
3. Built `tests/redteam/_alias.py`. It imports the real matcher by path, writes a fixture GKG
   zip, a fixture copy of the alias table with appended attacker rows, and a fixture copy of
   people.csv (for an "admitted nobody"). It measures resolver credit moved/kept per policy on
   the labelled sample and applies that outcome to committed GDELT to get ranks.
4. Wrote `tests/redteam/test_r2_alias_hijack.py` (39 cases, < 2 s each, 30 s total; none
   need SLOW). Added the R2-8 rows and section to redteam/REPORT.md.

## Mistakes and fixes

* My first share metric divided by the post-attack total, which made B's 1/772 prior weights
  read as "100% moved". I switched to normalising by the victim's honest credit.
* My first victim bound was "own GDELT at zero", but a client that gains GDELT pushes the
  victim down a further 1–2 places (everyone's GDELT percentile moves). The bound is now
  "victim zeroed AND client pumped 1e6×", which holds in every case.

## What I found

* (a) **Works today.** v1's substring rule leaks namesake and substring coverage. GDELT is
  worth ≥ 50 places to each leaking mononym (Lisa #71 → #8). A simulated 1% of the top
  figure's coverage takes The Weeknd #106 → #51. 100% equals the 1e6× pump (#36): bounded,
  never top 20.
* (b) **Prospective** (the resolver is not in scoring). R hands a shared alias to the
  string-smallest QID, so a client with a "smaller" QID takes 100% (The Weeknd #106 → #42,
  Swift #5 → #44). P never transfers. B transfers ≤ 29%. Diacritic and full-width lookalikes
  fold to the real name. Cyrillic and new handles do nothing. The labelled sample has no
  handle mentions, so it cannot see handle theft.
* (c) Bury: with a new "Q13…" item, R wipes the victim (Swift #5 → #43, Drake #14 → #73). P
  and B are immune unless the nobody is admitted to the universe with the victim's field. Then
  P drops all of Drake's credit.
* F1 (R .735, P .806, B .735, B weighted .788) moves ≤ 0.05 under the worst hijack, so it is not
  a detector.

## Decisions needed (proposals only; nothing in popindex/ changed)

GDELT whole-entry matching; no lexicographic tie-break in R/B; an alias-table admission diff
for folds that change owner; an incumbent-keeps-credit rule (interacts with W1's open
universe); handle mentions in the labelled sample.

## Attempt 2 (2026-11-08): verification only
Re-ran on the committed attempt-1 work, with no code changes: `tests/redteam/test_r2_alias_hijack.py` 39 passed (each case under 1.3 s, so none go into SLOW), `tests/redteam` 180 passed, fast suite 480 passed with 69 deselected, and the frozen contract-v1 diff is clean. The only line removed from REPORT.md is the "Alias hijacking" item under "Not yet attacked"; it now points to R2-8.
