# Logbook: b-docs-v11 — document v2 tools, checks and approved method changes (2026-11-09)

## What was done
- `docs/v2-tools.md` (the user doc b-docs-interim started) now covers every finished v2 tool and check:
  daily update + W1 step (unchanged sections), queries (outputs **regenerated**: the old pasted
  numbers predated live W4 weights and no longer matched), new sections for W3 name resolution with
  measured precision/recall, the expanded event check (PASS by owner decision, E6 2026-Q4 waiver,
  recall not computed blind, "A" mapping unverified — all from `decisions/w7-events.md`), the W8
  shared-bias audit, the new sources (mastodon, ccnews, key-gated naver/yandex), and a table of
  owner-approved method changes linking every file in `decisions/`.
- LOPO numbers updated to the committed W4 re-render (mean 0.610, hackernews 0.435). Surveys,
  stability and bias-audit figures are labelled as measured 2026-11-07, before W4/W3 went live.
- `README.md`: links to `docs/daily-update.md`; sources line mentions mastodon/ccnews and W4.
- `docs/admission.md`: removed the stale "weights unchanged; a later W4 task wires…" sentence.
- `tests/test_docs_v2_commands.py`: `check_events` added to the CLI-runs set; new tests for
  `resolve-eval` (and that its numbers equal the doc table), `audit-bias --out-dir` (slow),
  key-gated `update --offline --sources naver,yandex` skip path, every pasted output block equals a
  live run (slow, ~6 s), and every `decisions/*.md` is linked and exists.
- METHOD.md not edited: its v2 sections (W4 live, W3, Sources, CLI trends option B, geo gates,
  bias audit) were already current; `docs/daily-update.md` already covered idempotency, resume,
  offline, vintages/backfill/gaps and cron/launchd scheduling.

## Assumptions / for later tasks
- No check was re-measured (pre-registration: measured once). `check_stability` has not been run
  against `events_v2.csv`; surveys/stability/audit have not been re-run under W4.
- If an approved change alters scores again, regenerate the pasted outputs (the drift test fails
  until you do).
