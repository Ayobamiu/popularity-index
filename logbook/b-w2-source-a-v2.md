# Logbook: b-w2-source-a-v2 (build W2: first free keyless source plugin)

Date: 2026-11-07. Role: builder.

## Candidate choice
- I built the #1 "Build now (free, keyless)" candidate in research/v2/W2-platforms.md: **Mastodon hashtag history**. I did not fall back to another candidate.
- **Keyless:** I re-checked it live on 2026-11-07. `GET https://mastodon.social/api/v1/tags/taylorswift` returned HTTP 200 with no key, carrying `X-RateLimit-Limit: 300` (per 5 minutes) and 7 `history` entries.
- **Terms:** I re-read https://mastodon.social/api/v1/instance/terms_of_service (effective 2026-08-31).
  - It says content is made available "via one or more APIs for application access" and may be indexed "in search engines and databases".
  - It has no clause on bots, crawling or scraping. I searched for those words.
  - So the source is allowed. This matches the reviewer's check in research/v2/reviews/W2-review.md.
- **Unknown tags:** an unknown tag also returns HTTP 200 with all-zero history. So 0 is a real zero, not a missing value.

## What was built
- `popindex/sources/mastodon.py` is one self-contained plugin, auto-registered as `mastodon`.
  - I made no change to `index.py`, `update.py`, `types.py` or `tests/acceptance/`.
  - Its docstring covers the route, terms URL, rate limits, coverage, name rule and caching.
  - `fetch()` reads the committed snapshot only, offline, like the v1 sources.
  - `fetch_latest()` is the daily-update hook. It pulls live, at most one request per second, and honours the `X-RateLimit-Remaining`/`Reset` headers and HTTP 429.
    - It caches each raw response atomically at `.popindex-cache/mastodon-raw/<retrieved>/<pid>.json`, so a killed run resumes.
    - One pull a day serves all ~6 complete history days.
  - `lag_days=1`. The retrieval day's own entry is dropped because that day is still incomplete.
  - The User-Agent is `popindex/0.2 (Popularity Index research; daily public hashtag counts)`. It carries no email.
- **Uniform hashtag rule:** the name is NFC-normalised, case-folded and reduced to Unicode letters and digits (`Beyoncé` → `beyoncé`). Value = `accounts` (distinct users), as the research recommends.
- `scripts/refresh_mastodon.py` builds the snapshot from a pull.
- **Committed data, all real:**
  - `data/raw/mastodon/2026-11-07/*.json`: 210 raw API responses, 840 KB. They hold counts only; the API's tag object carries no post text.
  - `data/snapshots/mastodon.csv.gz`: 210 people × 6 days (2026-11-01..06) = 1,260 rows, 516 of them nonzero.
  - `data/snapshots/mastodon.meta.json`: provenance, with `first_day=2026-11-01`.
- `tests/test_sources_mastodon.py` (9 tests) runs offline under a socket guard. It checks:
  - registration and the name rule;
  - that the snapshot covers all 210 people over complete days only;
  - that every snapshot value equals the committed raw response;
  - that raw files hold counts only;
  - that the live path resumes from cache using the committed raw responses served through an injected `get`;
  - that old days never trigger a request.
- METHOD.md has a new "## Sources" table listing all five sources: route, terms and coverage.

## Changed an existing test (why)
- `tests/test_update.py::test_cli_update_end_to_end_with_no_human_input` hard-coded the offline update's latest score date as `2026-10-31`. Its comment says that date is the "latest committed day across snapshots".
- Mastodon cannot be backfilled (about 7 days of history), so its committed days are after the v1 window. The latest committed day is now 2026-11-06.
- The test now works out the expected date from the registry's committed rows. Every other assertion is unchanged.

## Changed the LOPO check's source list (why)
- `popindex/check_lopo.py::run_on_committed_data` used to hold out every registered source. A source with no data in the window, like Mastodon, scored rho 0 in all 22 months. That dragged the committed LOPO mean from 0.611 down to 0.489.
- It now holds out only the sources that have observations in the window.
- The committed `research/v2/results/lopo.*` files are unchanged. This is not a scoring change: `index.py` is untouched.

## For later tasks / owner
- **Mastodon-only days (needs a decision):** in `--offline` mode, or whenever other sources lag, the latest scored days (2026-11-01..06 in the committed state) contain only Mastodon. The published "latest" ranking is then fediverse-only.
  - The core scores each day over whichever sources report. Online daily runs fetch the other sources too, so this mainly hits offline or snapshot runs.
  - A minimum number of sources (or minimum combined weight) per published day would be a method change. That needs an owner decision (W4/W5). I did not change the core.
  - I did not regenerate `data/scores/latest.json`.
- **Must run daily:** Mastodon only accumulates history if the daily update runs every day. Days missed for more than about 6 days are lost for good, and the updater records them as `missing`.
- **Coverage is one instance's view:** the counts are what mastodon.social sees (local posts plus federated ones). Other instances would add coverage, and adding them would be a new plugin per instance. Watch for redundancy with Bluesky.
- **Next candidate:** Common Crawl News is #2. It is bandwidth-heavy (about 430 GB a month), and the plugin must keep counts only.
