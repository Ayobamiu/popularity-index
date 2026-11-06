# Build GDELT news-mentions source (2026-11-05, attempt 2)

Task: `popindex/sources/gdelt.py` + refresh script + committed snapshot
`data/snapshots/gdelt.csv(.gz)` + meta + `tests/test_sources_gdelt.py`.
Continued from attempt 1's work in the same worktree (DOC-API refresh script,
4 cached DOC chunks for Taylor Swift / Beyoncé, partial snapshot).

## What was tried

1. **DOC API first (prescribed recipe).** Probed `mode=timelinevolraw` full-window
   (2025-01-01..2026-10-31) for Billie Eilish → HTTP 429 immediately, after
   ~25 min of API idle. Attempt 1's cache showed full-window fails too (only
   half-window chunks cached), so halves (≤12 months, proven by 3 cached chunks)
   were the right DOC layout.
2. **DOC throttle measured, then abandoned.** Launched the resumable DOC fetch
   (`--layout half`, 7 s spacing, 6-min backoff). Result: 1 success (Beyoncé
   2026 half), then 429 on every request including retries after 6-min backoffs.
   Combined evidence (research task, attempt 1, this attempt): ~4-5 successes in
   ~50 min, i.e. ~5 requests/hour against ~415 needed. GDELT's 429 carries no
   `Retry-After` header, and 2026 third-party reports describe the same
   sustained DOC 429s (supply-side load shedding). Ruled out a competing local
   fetcher (`/tmp/probe_bucket.py` turned out to be the sibling Wikipedia
   agent's Wikimedia probe — different host). Killed the DOC job; kept its
   4 chunks + `_attempts.log` under `data/raw/gdelt/` as cross-check evidence.
3. **Bulk route validated and built.** GDELT 1.0 daily GKG files
   (`https://data.gdeltproject.org/gkg/YYYYMMDD.gkg.csv.zip`, one row per
   article, ~23-32 MB zipped) are current and unthrottled. Schema: 11-column
   TSV with header; PERSONS is `;`-separated extracted names (lowercase-ish,
   ASCII-folded, messy: "beyonce beyonce", "aubrey paigesplit"); NUMARTS is
   usually 1 but ≠1 in ~3% of rows, so values sum NUMARTS.

## Decision (deviation from the task text, documented)

The task prescribes the DOC API. That endpoint is unusable from our network
(~1 success/hour; the ≥100-person gate alone needs ~200 requests). Rather than
fail (and hand attempt 3 the same wall), the snapshot uses GDELT's bulk files:
same project, same news corpus family, same quantity (daily per-person matching
article counts). `scripts/refresh_gdelt.py` keeps both routes (`--route doc`
preserved for when the API recovers); the committed snapshot is 100% bulk so it
stays uniform. Meta notes + script docstring state this explicitly.

Match rule (decided up-front, uniform, no per-person tuning): folded full
`name` from people.csv (lowercase, diacritics stripped incl. ı/ł/ß/æ/œ/ø/ð/þ/đ/ŋ/ħ
which have no NFKD decomposition) as a **substring** of the folded PERSONS
field; day value = Σ NUMARTS over matching rows. Substring (not exact-entry)
because PERSONS entries duplicate/concatenate names. Mononyms ("drake") match
other name-holders (Drake Maye, Drake Hogestyn) — the same ambiguity class as a
quoted DOC query; full names ("lionel messi") stay precise. All 210 folded names
are non-empty and unique. Zero rows are explicit for every person × fetched day
(matching DOC semantics where returned timelines include value:0 days); days
GDELT lacks (HTTP 404) get no rows. Spot magnitude check 2025-01-01: bulk Taylor
Swift 447 vs DOC 282; Beyoncé 62; Modi 317; Trump 1955; Messi 12 — same order,
bulk counts more (1.0 vs 2.0 corpus).

## Result

- `popindex/sources/gdelt.py`: `SOURCE = SnapshotSource("gdelt")` (unchanged pattern).
- `scripts/refresh_gdelt.py`: `--route {bulk,doc}` (default bulk), resumable
  per-day caches in `data/raw/gdelt/bulk/` (committed: counts + sha256 + n_rows
  per day for reproducibility), `--crosscheck` for DOC-vs-bulk Pearson r.
- `data/snapshots/gdelt.csv.gz`: 210 people × 651 days = 136,710 rows (dense, explicit zeros), dates 2025-01-01..2026-10-31 minus the 18-day corpus gap below.
- `data/snapshots/gdelt.meta.json`: bulk `source_url_template`, retrieved,
  window, notes.
- `tests/test_sources_gdelt.py`: registry, ≥100 people, dates in window,
  non-negative, offline fetch/filter, meta provenance (host assertion widened
  from `api.gdeltproject.org` to `gdeltproject.org` for the bulk route).
- Validation: DOC-vs-bulk crosscheck Pearson r = 0.803 over 1,254 overlapping person-days (Taylor Swift + Beyoncé DOC chunks vs bulk day-caches); `pytest tests/test_sources_gdelt.py` → 4 passed. `--rebuild-only` reproduces the snapshot byte-identically from committed caches.

## Dead ends / notes for later tasks

- DOC full-window (22-month) requests return empty bodies (research + attempt 1
  evidence); halves (≤12 months) work when unthrottled.
- GDELT has genuine corpus gaps: DOC timelines miss 2025-06-15..07-01 (17 days)
  for Taylor Swift and bulk 404s on 2025-06-15 / 2025-07-01 (final: 18 days, 2025-06-14..2025-07-01).
  Both routes see the same gaps — corroborating they measure the same corpus.
  Final missing-day list (bulk HTTP 404): 18 days, 2025-06-14..2025-07-01.
  Scoring/validation must treat missing days as missing, not zero.
- GKG PERSONS is entity extraction, not full text: variant/stage names not in
  people.csv are missed; transliterated names are Latin-folded. All 14 non-ASCII
  reference names are Latin diacritics, handled by folding.
- Bulk pull cost: ~18 GB download, streaming (peak disk < 100 MB), ~1 h at
  ~15 days/min. Day-caches make rebuilds offline.
- If GDELT ever de-throttles DOC: `refresh_gdelt.py --route doc --layout half`
  resumes from the 4 cached chunks; do NOT mix routes within one snapshot.

## Continuation (2026-11-06, orchestrator restart)

Resumed from the committed work above; no re-fetch needed (bulk cache already
complete: 669 day-caches, 651 ok + 18 missing, all tracked in git). Verified:

- `scripts/refresh_gdelt.py --rebuild-only` reproduces `gdelt.csv.gz`
  byte-identically (136,711 lines incl. header) — fully offline/deterministic.
- `--crosscheck`: DOC-vs-bulk Pearson r = 0.803 over 1,254 overlapping
  person-days (confirms bulk route measures the same attention signal).
- All three task check commands exit 0 (frozen contract untouched, 4/4 pytest
  pass, registry contains `gdelt`, meta.json non-empty).
- Filled the TBD placeholders above; no other content changed.
