# Recorded raw-response fixtures (G-5)

`data/raw/` is a local, gitignored re-downloadable cache (`decisions/w5-update.md` Q2).
Offline tests that previously read committed files from `data/raw/` use this directory
instead. Contents are copies of the real pulls that produced the committed snapshots:

| Path | Used by |
|---|---|
| `mastodon/2026-11-07/*.json` | `tests/test_sources_mastodon.py` |
| `ccnews/2026/11/*.json` | `tests/test_sources_ccnews.py` |
| `wikipedia/redirects/*.json.gz` | `tests/v2/test_w3_policy.py` (C2 redirect equality) |
| `wikipedia/sitelinks/` + `pageviews/` (3 QIDs) | `tests/v2/test_w3_policy.py` (main+redirects) |

Full-tree sha256 / URL index for the historical cache (every former `data/raw/` file):
`data/v2/raw-cache-manifest.jsonl.gz`.
