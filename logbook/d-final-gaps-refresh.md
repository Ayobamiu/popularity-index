# Logbook: d-final-gaps-refresh

Date: 2026-11-14. Role: docs (audit refresh). Docs-only — no code, tests, scores, or decisions changed.

## What I did

1. Re-checked every G-1…G-10 item against merged G-fixes on tip `2af7874`
   (`cortex/popularity-index-v2/main` merge-base = HEAD at start of this task).
2. Evidence sources: `decisions/`, `git log` merges, `git tag`, `git ls-files data/raw`,
   `popindex/update.py`, `redteam/REPORT.md`, `research/v2/SUMMARY.md`,
   `research/v2/results/`, `research/v2/W3-context-matching.md`, task logbooks.
3. Updated `research/v2/final-gaps.md`: status table, criterion summary row 3, §3 gap bullets,
   §5 G-9 note, follow-up list, test-run note. Status vocabulary: FIXED / SETTLED /
   STILL OPEN / PARTIAL.
4. Attempted to create annotated `contract-v2` (acceptance expects the tag; task brief claimed
   `b-g7-tag` merged) — **failed**: shared `.git/refs/tags` and object DB return
   Operation not permitted from this sandbox. Left G-7 open.

## What I found

| Gap | Status | Evidence pointer |
|---|---|---|
| G-1 | **FIXED** | merge `f06dbf9`; `decisions/w1-pool.md`; `logbook/b-g1-pool.md` |
| G-2 | **SETTLED** | merge `222e874`; owner A in `decisions/w7-events.md` |
| G-3 | **STILL OPEN** (escalation **SETTLED**) | keep P: `0ceb3b8` + `decisions/w3-escalation.md`; context plan only `research/v2/W3-context-matching.md` |
| G-4 | **FIXED** (sign-off later recorded) | merge `db33cb3`; `decisions/W6-location.md` Q1–Q8; `decisions/admission/{mastodon,ccnews}.md` — owner `"1a, 2a"` via `h-v2-signoff` / `d-admission-signoff` |
| G-5 | **FIXED** | merge `91b3005`; `git ls-files data/raw` = 0 |
| G-6 | **FIXED** | merge `ba236db`; `popindex/update.py::_publishable_headline_day` |
| G-7 | **FIXED** (later) | annotated tag `contract-v2` on commit `2811798` (owner 1a, task `h-v2-signoff`); was open at this refresh |
| G-8 | **FIXED** | merge `8adc51b`; FAILs disclosed in `METHOD.md` (findings per `decisions/v2-done.md`) |
| G-9 | **PARTIAL** | R2-10 FIXED `1d84343`; measured `62724b6`; residuals: pool contamination / handle-ID / geo G7·G8r (`redteam/REPORT.md`) |
| G-10 | **SETTLED** | merge `222e874`; owner 1a confirmed in `decisions/w4-yougov.md` |

Consistent with `decisions/v2-done.md`: a failing check is a finding, not a blocker — disclosed
opens stay open.

## Assumption

Task brief listed `b-g7-tag` among merged G-fixes. On this branch that merge never landed
(empty task branches). Without shared-ref write access, this refresh cannot close G-7.

## Later tasks must know

1. **G-7** closed later: annotated `contract-v2` on `2811798` (owner 1a, `h-v2-signoff`).
2. **G-3** context matching and **G-9** pool/handle/geo residuals remain the open builder/red-team
   follow-ups; owner-pending now B2/B4/B5, scheduler, merge (mastodon/ccnews sign-off recorded
   in `d-admission-signoff`).
3. Acceptance grep `git tag | grep -q contract-v2` should pass after G-7 closed; docs otherwise
   match the merged evidence.

## Test run

```
uv run pytest -m 'not slow' -q
592 passed, 71 deselected in 100.85s (0:01:40)
```

Exit 0. Frozen v1 contract unchanged
(`git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py`).
No `*.py` / `pyproject.toml` / `uv.lock` diff vs `cortex/popularity-index-v2/main`.
