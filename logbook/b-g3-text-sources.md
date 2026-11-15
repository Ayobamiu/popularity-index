# b-g3-text-sources: policy P on CC-News, Mastodon, Hacker News, Bluesky

Date: 2026-11-15. Decision record: `decisions/w3-context-sources.md` (delegated under owner
standing rule 2026-11-09). Builds on G-3 part 1 (`b-g3-gdelt`, shared
`popindex/names/policy.py::attribute_document`) and `research/v2/W3-context-matching.md`.

## Delegated choices (not reopening P)

| Choice | Value |
|---|---|
| Sample size N | 100 (Bluesky one request; large HN days) |
| Bluesky sort | `latest` |
| CC-News window | match+context inside `<article>`/`<main>` if present, else ±500 chars per span |
| Mastodon | route (a): one-word ambiguous → 0; else C2 on folded name or hashtag |
| Scaling | `round(hitsTotal * passing / sampled)`, mark `estimate` |

P's `parameters_sha256` is unchanged (`tests/test_text_sources_policy_p.py::test_p_parameters_unchanged`).

## What was built

- `popindex/sources/ccnews.py`: live `scan` attributes pages through `policy.attribute`. When
  `<article>`/`<main>` exists, match and context both use only that block (alias outside cannot
  borrow inner context); otherwise each span gets its own ±500 window. Committed 2026-11-05
  snapshot left on v1 (no page text in summaries; ~13 GB/day to re-fetch). Attempt 2 fixed the
  two reviewer false-positive / false-negative bugs; offline tests cover both.
- `popindex/sources/mastodon.py`: `hashtag_counts_under_p` + `counts()` apply route (a). Snapshot
  re-derived from the same raw tag payloads: 21 person-days zeroed (Drake×6, Leo XIV×6, Lisa×5,
  Avicii×3, IShowSpeed×1). Outside the v1 window, so v1 scores unchanged.
- `popindex/sources/hackernews.py` + `scripts/refresh_hackernews.py`: unique names keep nbHits;
  ambiguous page + attribute on title/story_text/comment_text; large days first-N scale.
- `popindex/sources/bluesky.py` + `scripts/refresh_bluesky.py`: unique keep hitsTotal; ambiguous
  one `sort=latest` sample of N posts, scale, mark estimate.
- Tests: `tests/test_text_sources_policy_p.py` (per-source offline fixtures);
  `tests/redteam/test_r2_text_sources_namesake.py` (namesake cannot steal).
- Docs: METHOD.md (which days are P vs v1), `redteam/REPORT.md` note, this logbook.

## Historical honesty (never fabricated)

| Source | Under P now | Still v1 |
|---|---|---|
| Mastodon | all committed days | — |
| Hacker News | live/refresh path; unique-name committed days (P-agree) | ambiguous-name committed person-days until re-fetched with hit text |
| Bluesky | live/refresh path; unique-name committed days | ambiguous-name committed person-days (no post text in cache) |
| CC-News | live `fetch_latest` after snapshot | committed 2026-11-05 |

Ambiguous people.csv names (C2 fail): Snoop Dogg, Drake, Ed Sheeran, Burna Boy, Jung Kook, Avicii,
Lisa, Emma Watson, Prince Harry, Steve Jobs, Leo XIV, J. K. Rowling, IShowSpeed.

## Assumptions

- Mastodon "folded string" C2 check = `is_unique(name) or is_unique(hashtag(name))`.
- HN/Bluesky committed ambiguous rows are left as v1 rather than zeroed or invented; a later
  refresh with network can re-derive them under P (raw dirs were empty in this worktree).
- CC-News continues to search people.csv `name` phrases (then P-attribute), not the full 18k-fold
  alias table, matching the plan's "ambiguous alias as a whole phrase" on the same query unit as v1.

## Validation

- Attempt 2: `uv run pytest -m 'not slow' -q` → 623 passed, 71 deselected (~2 min).
- New offline cases in `tests/test_text_sources_policy_p.py`: alias outside `<article>`
  cannot borrow inner context; later span ±500 window attributes when the first does not.
- Frozen v1 contract (`tests/acceptance/`, `popindex/types.py`) not touched.
- Month-end pump slow floors from G-3 part 1 remain disclosed failures (not this task).
