# Logbook: b-w4-kinds (W4 part 1 — kind registry, operators, pinned kinds, admission)

Date: 2026-11-07. Role: builder.

## What was built
- **`data/v2/sources.toml`**: committed registry for every live `popindex/sources` plugin
  (8: wikipedia, gdelt, ccnews, bluesky, hackernews, mastodon, naver, yandex). Each row
  declares `kind`, `operator`, `measure` per `decisions/w4-weights.md` taxonomy **(b)** and
  Q5 (prefer people — Mastodon is `people`; the rest are `actions`).
- **Pinned kinds (Bpin):** `consumption`, `news_mentions`, `social_post_mentions`. Empty
  kinds (`engagement`, `creation`, `following`) stay in the taxonomy but are not pinned.
- **`popindex/kinds.py`**: load/validate registry; `require_scorable` / `scorable_sources`
  refuse unregistered or unpinned-kind sources; `count_table` / `platform_counts` answer
  “how many platforms”; `follower_daily_change` helper for Q2 **(b)** (stock → daily change).
- **`docs/admission.md`**: human-only admission checklist and record format; states admission
  is never a daily step; includes the kinds × sources × operators count table (**8** platforms,
  **8** operators, **3** pinned / populated kinds).
- **`tests/test_kinds_registry.py`**: registry completeness, expected kind/operator/measure,
  refusal of unregistered and unpinned sources, count table, follower helper, admission doc
  presence, and a guard that `popindex.index` scoring was not wired to kinds yet.

## What was not changed
- **`popindex/index.py` scoring** — left as v1 agreement × GLS (next task `b-w4-weights`).
- Frozen v1 contract: `tests/acceptance/`, `popindex/types.py`.
- METHOD.md / Definition (Definition wording is for the weights/Definition task).

## Assumptions
- Kind ids use snake_case (`news_mentions`, `social_post_mentions`) matching taxonomy **(b)**.
- Operator slugs: `wikimedia`, `gdelt`, `commoncrawl`, `bluesky`, `ycombinator`, `mastodon`,
  `naver`, `yandex` (one slot per operator later under Q4 a).
- Naver/Yandex are registered under `consumption` even while `scored=False` / opt-in; they are
  scorable *under the kind gate* once weights wire in, but remain out of today’s scored set via
  the existing `scored` flag.
- Existing plugins are admitted by presence in `sources.toml` + the W4 decision; new platforms
  need `decisions/admission/<source>.md`.

## Verification
- `uv run pytest tests/test_kinds_registry.py -q` — 11 passed.
- `uv run pytest -m 'not slow' -q` — 397 passed, 45 deselected (~2.5 min).
- `uv run pytest tests -q` — 442 passed (~9.8 min).
- Frozen contract untouched: `tests/acceptance/`, `popindex/types.py`.

## Notes for later tasks (`b-w4-weights` and Method)
- Call `require_scorable` / filter through `scorable_sources` when replacing Step 3 weights;
  do not auto-pin kinds from data.
- Within-kind split: equal per `operator`, exact copies merged (Q4 a); equal weight per
  populated **pinned** kind (Q3 B + Bpin).
- Drop v1 agreement factor only in that follow-on task; keep acceptance green meanwhile.
- Wire following sources through `follower_daily_change` before they enter cells.
