# Logbook: b-w6-location (2026-11-07, attempt 2)

## Task

Fix reviewer failures on the W6 location build (attempt 2 of 3): real recorded
fixtures, real-data acceptance invariants, and a clean FIPS/name crosswalk.
Continue from attempt 1; do not restart the §3 contract surface.

## What failed attempt 1 (judge)

1. `timelinesourcecountry_sample.json` was a hand-assembled gist snippet presented
   as a recorded fixture.
2. `tests/acceptance_v2/` invariants ran only on synthetic people/sources.
3. `fips_to_iso3166.csv` stuffed name aliases into fake `N166`–`N197` FIPS keys.

## What changed (attempt 2)

### Real GDELT geo data (GKG-derived; DOC still throttled)

- DOC `timelinesourcecountry` still returns HTTP 429 from this network (retried
  2026-11-08; same throttle as v1 gdelt DOC). **Not** presented as a recorded
  DOC fixture.
- Filled `data/snapshots/gdelt_geo.csv.gz` (~3059 rows, 2026-09-15..17) via GKG
  1.0 daily zips + GDELT geographic domain→FIPS lookup + FIPS→ISO. Same PERSONS
  fold rule as `scripts/refresh_gdelt.py`.
- Recorded sample: `tests/fixtures/geo/gkg_sourcecountry_2026-09-15_sample.csv`
  (+ `.meta.json` with URL + retrieval date).
- `timelinesourcecountry_sample.json` relabeled `_provenance.kind =
  synthetic_parser_shape` (shape-only; values not claimed live).
- `scripts/refresh_gdelt_geo.py` default `--route bulk`; `--route doc` kept.

### Real-data acceptance + red-team

- `tests/acceptance_v2/conftest.py`: `located_real` loads committed
  `wikipedia_geo` snapshot.
- Key §3 invariants also run on that snapshot (split, relabel, aggregate,
  pump, unit-free, period-from-daily, no-imputation with planted GDELT+wiki).
- `tests/redteam/test_geo_pump.py`: real-wikipedia variants of VPN / pump / DP
  spurious attacks.

### Crosswalk split

- `data/reference/fips_to_iso3166.csv` — real FIPS only (no `N###`).
- `data/reference/country_name_to_iso3166.csv` — English name → ISO aliases.
- `popindex.geo` loads both files.

## Assumptions (unchanged)

§3 contract approval embeds sum-then-rank + A1 + separate `LocatedObservation` /
`geo_registry` / CLI / no imputation. Q1–Q4 / Q6–Q8 not separately recorded;
launch sources follow #6 (wiki DP + GDELT source country). GKG bulk is the
reachable route for GDELT source country while DOC is 429'd.

## Verification

- Frozen v1 paths unchanged vs `contract-v1`
- Fast + full pytest

## For later tasks

- When DOC accepts traffic, `--route doc` can replace/supplement the GKG-derived
  `gdelt_geo` snapshot and a true TimelineSourceCountry JSON can replace the
  synthetic parser-shape fixture.
- Tag `contract-v2` when the owner freezes `acceptance_v2`.
- Owner still has open Q1–Q4 / Q6–Q8 if they want scoring decisions recorded
  separately from the §3 contract approval.
