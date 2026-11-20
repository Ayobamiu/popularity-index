# Logbook: b-docs-interim — document finished v2 tools (2026-11-07)

## What was done

- Wrote `docs/v2-tools.md` covering only what exists on this branch:
  - **W5 update**: flags, idempotency, resume, `--offline` / `--as-of` /
    `--gaps`, vintage/revision/gap summary, with a pointer to
    `docs/daily-update.md` (not duplicated).
  - **W6 queries**: `--date`, `--from/--to`, `--month`, `--person`, `history`,
    CSV/JSON — each with a real command run on committed data and pasted
    stdout.
  - **W7 checks**: how to run LOPO / YouGov UK+Pantheon / stability; bars from
    `research/v2/W7-preregistration.md`; current verdicts from
    `research/v2/results/*.md` stated honestly (all **FAIL**).
- Linked `docs/v2-tools.md` from `README.md`.
- Added `tests/test_docs_v2_commands.py`: every documented CLI example exits 0
  offline (update `--offline` and W7 checks redirect writes to tmp dirs so
  the repo stays clean).
- Did not touch `popindex/index.py`, `METHOD.md`, `tests/acceptance/`, or
  `popindex/types.py`.

## Assumptions

- Rank/history examples use September 2026 (inside the committed window);
  outputs are from a live run on this worktree, not invented.
- `update --as-of` / `--gaps` on an empty `data/v2/` tree exit 0 (empty index /
  "no gaps"); that is intentional and documented.
- W7 results files already on the branch are the source of truth for pass/fail;
  this task does not re-measure or change thresholds.

## For later tasks

- The fuller "final docs" task still waits on owner method decisions; this is
  the interim tools reference only.
- Re-running `check_surveys` / `check_stability` against the committed
  `RESULTS_DIR` can rewrite those markdown/json files (notes append / float
  formatting); the docs test therefore redirects output.
- Expanded ≥150-row events file (W7 M2/S2) is still not built; stability S2
  notes already explain why that would not flip the FAIL.
