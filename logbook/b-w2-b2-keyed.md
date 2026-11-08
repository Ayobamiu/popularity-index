# Logbook: b-w2-b2-keyed (W2 B2 key-gated search-intent plugins)

Date: 2026-11-07. Role: builder. Branch worktree `b-w2-b2-keyed-1`.

## Decision and scope
- Owner approved B2 in `decisions/W2-platforms.md` (verbatim): free search-intent
  keys for Naver DataLab, Yandex Wordstat, and Google Trends alpha; keys
  "soon", not yet provided.
- Built plugins that stay **inactive** without keys and stay out of the
  default scored set. Did **not** change `popindex/index.py` or any weighting.
- Relative-index anchoring for Naver (and Trends) remains a W4 question; both
  B2 plugins set `scored=False` so even an explicit `--sources` pull that
  writes vintages does not enter period/daily scores yet.

## What was built
- `popindex/sources/_keyed.py` — shared env-credential helper plus
  `opt_in` / `scored` / `credentials_ready` predicates used by the updater.
- `popindex/sources/naver.py` — Naver DataLab.
  - Official docs cited in the module docstring:
    https://developers.naver.com/docs/serviceapi/datalab/search/search.md
  - Env: `POPINDEX_NAVER_CLIENT_ID`, `POPINDEX_NAVER_CLIENT_SECRET`
  - Stores relative `ratio` values; batches of ≤5 keyword groups; raw cache
    under `.popindex-cache/naver-raw/`.
- `popindex/sources/yandex.py` — Yandex Wordstat `/v1/dynamics`.
  - Official docs:
    https://yandex.com/support2/wordstat/en/content/api-structure and
    https://yandex.ru/support2/wordstat/en/content/api-wordstat
  - Env: `POPINDEX_YANDEX_OAUTH_TOKEN` (optional `POPINDEX_YANDEX_CLIENT_ID`
    for access registration only; not sent on requests)
  - Stores absolute daily `count`.
- `popindex/update.py` (and `__main__` help text):
  - Default source set = registered sources with `opt_in=False`.
  - Missing credentials → status `skipped-no-key`, clear log line, exit 0.
  - `_scored_names` drops `scored=False` sources from `latest.json` /
    history even if vintages exist.
- Docs: `docs/daily-update.md`, `docs/v2-tools.md`, `METHOD.md` Sources table.
- Offline tests: `tests/test_sources_naver.py`, `tests/test_sources_yandex.py`
  plus synthetic fixtures under `tests/fixtures/sources/{naver,yandex}/`
  (README marks them synthetic; schemas match the official docs). No keys and
  no invented numbers under `data/`.

## Skipped: Google Trends alpha
- Research named Google Trends alpha as B2
  (https://developers.google.com/search/apis/trends).
- The public page is an **application form** only. It describes capabilities
  (5-year window, daily aggregation, consistently scaled data) but does **not**
  document a public base URL, auth scheme, request body, or response schema.
- Without that, a plugin cannot be implemented against a cited contract, and
  inventing an endpoint would violate the task rule ("if a platform's API
  cannot be reached or documented, skip it").
- **Later task:** once the owner has alpha access and can share the private
  API reference (or Google publishes it), add `popindex/sources/google_trends.py`
  with the same `opt_in` / `scored=False` / env-key pattern.

## Assumptions
- Wiring plugins **before** keys arrive is allowed: the decision says keys
  come "soon" and the task explicitly asks for clean skip-when-absent
  behaviour so the daily update needs no human input.
- `scored=False` is the correct interim for Wordstat absolute counts too,
  until W4 type weights say search-intent may enter the scored set.
- Default `python -m popindex update` never selects `naver`/`yandex`; the
  owner enables them with `--sources naver,yandex` after exporting keys.

## For later tasks
- Owner still needs to supply Naver Client ID/Secret and Yandex OAuth token
  (and apply for Trends alpha if desired).
- W4 must decide how to anchor Naver (and Trends) relative ratios before
  flipping `scored=True`.
- Do not commit real API responses that embed credentials; keep raw pulls
  under gitignored cache paths.
