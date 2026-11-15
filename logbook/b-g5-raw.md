# b-g5-raw: stop tracking data/raw in git (W5 Q2)

## What was done

Built `decisions/w5-update.md` Q2 / gap G-5: untrack `data/raw/` going forward without
rewriting history, keep sha256 hashes for re-download verification, and keep every
offline test that previously read those files.

## Code / data

- `git rm -r --cached data/raw` (12,842 paths); working tree left in place for local rebuilds.
- `.gitignore`: `data/raw/`.
- Committed `data/v2/raw-cache-manifest.jsonl.gz` — one JSONL row per former raw file with
  `path`, `sha256`, `bytes`, and `url` / `retrieved` / `upstream_sha256` when present
  (GDELT bulk already stored upstream zip hashes).
- Offline tests that opened `data/raw/` now use `tests/fixtures/raw/`:
  - `tests/test_sources_mastodon.py` → `mastodon/2026-11-07/`
  - `tests/test_sources_ccnews.py` → `ccnews/2026/11/`
  - `tests/v2/test_w3_policy.py` → `wikipedia/redirects/` plus a 3-QID sitelinks/pageviews
    subset; `refresh_wikipedia` dirs monkeypatched in the scored-snapshot test.
- Docs: `docs/daily-update.md`, `docs/v2-tools.md`, `METHOD.md`; decision Q2 marked built.

## Offline validate

`from popindex.validate import run; run(offline=True)` reads committed snapshots and
reference tables only — it never opened `data/raw/`. No validate subset kept under
`data/raw/`; fixtures cover the tests that did.

## Assumptions

- Scoring truth stays in `data/snapshots/` and (when present) `data/v2/vintages/` +
  `data/v2/manifest/`; untracking raw does not change scores.
- A one-shot hash index of the historical tree is enough for "verify a re-download";
  daily-update vintages continue to record per-response sha256 in their own manifests.
- Full Wikipedia pageview cache (~243 MB) is not fixture-copied; only the three QIDs
  the W3 equality test parametrizes.

## Checks

- Frozen v1 contract paths untouched.
- Fast suite + offline validate assertions in the task acceptance command.
