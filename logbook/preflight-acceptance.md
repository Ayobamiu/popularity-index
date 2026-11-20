# Preflight acceptance (2026-11-14)

**Task:** `preflight-acceptance`. **Branch tip:** `5f800c0`
(`fix-slow-redteam-regressions` merge). No scoring, weights, `popindex/index.py`,
`tests/acceptance/`, or `popindex/types.py` were changed. No mechanical fixes needed.

## Commands, outputs, exit codes

### 1. Frozen v1 contract

```
git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py
```

- **Exit code:** 0
- **Output:** (empty)

### 2. Full suite (deselected frozen YouGov clause)

```
uv run pytest tests -q --deselect tests/acceptance/test_real_world.py::test_agrees_with_surveys_and_catches_known_events
```

- **Exit code:** 0
- **Output (tail):**
  ```
  668 passed, 1 deselected in 309.01s (0:05:09)
  ```
- Deselected test is the owner-accepted G-10 YouGov shortfall
  (`decisions/w4-yougov.md`); frozen file unchanged.

### 3. Offline validate

```
uv run python -c "from popindex.validate import run; r=run(offline=True); assert r['n_people']>=100 and r['n_events']>=20 and r['event_recall']>=0.8, r; print(r['yougov_spearman'])"
```

- **Exit code:** 0
- **Printed yougov_spearman:** `0.598149302572145`
- **Full result dict:**
  ```
  {'n_people': 169, 'yougov_spearman': 0.598149302572145, 'n_events': 41, 'event_recall': 0.8780487804878049}
  ```
- Asserts: `n_people>=100`, `n_events>=20`, `event_recall>=0.8` — all held.

## Residuals refreshed in `research/v2/final-gaps.md`

Aligned with `research/v2/SUMMARY.md`:

| Gap | Plain residual |
|---|---|
| **G-3** | Policy P not applied to non-Wikipedia sources (snapshots lack mention text); plan in `research/v2/W3-context-matching.md`; disclosed, not a method change |
| **G-7** | `contract-v2` tag is an owner action (human task); surface present, tag absent (`contract-v1`, `v1` only) |
| **G-9** | Residuals disclosed in `redteam/REPORT.md` with passing tests (pool contamination, handle-ID, geo G7/G8r, R2-8 a/c, L4) |

## Assumptions

- Tip `5f800c0` is the intended preflight base (all planned v2 work merged, including the
  slow red-team regression fix that cleared the three `test_r2_split_under_floor` fails from
  `b-summary`).
- No code change was required; docs + logbook only.
