# Source admission (W4 + W11)

Human review of every new **platform**, its declared **kind**, and its
**operator** happens **once at admission**, never inside a daily update.
The daily index (`python -m popindex update`) uses only already-admitted
sources and needs no human input (`decisions/w4-weights.md`, Bpin).

Committed truth for admitted sources: [`data/v2/sources.toml`](../data/v2/sources.toml).
Code: [`popindex/kinds.py`](../popindex/kinds.py). These declarations now drive the
live W4 weights (equal share per kind, split per operator; `popindex/w4weights.py`,
`METHOD.md` "Step 3 under W4").

## Taxonomy (owner choice Q1 b)

| Kind id | Plain meaning | Examples |
|---|---|---|
| `consumption` | Looked at / searched for | Wikipedia pageviews; search panels |
| `news_mentions` | Written about in news | GDELT, CC-News |
| `social_post_mentions` | Written about in public posts | Bluesky, Hacker News, Mastodon |
| `engagement` | Reacted (likes, comments, shares) | *(none admitted yet)* |
| `creation` | Made something about the person | *(none admitted yet)* |
| `following` | New followers per day (stock → daily change) | *(none admitted yet)* |

Pinned-active kinds (owner list; change only by decision): **consumption**,
**news_mentions**, **social_post_mentions**. Unpinned kinds may appear in the
registry file only after review; code still **refuses to score** them until
pinned.

## Measure (Q5 a)

Prefer **people** counts when a platform offers both people and actions.
Record `measure = "people"` or `"actions"` on the registry row.

## Following stocks (Q2 b)

Follower/subscriber **levels** do not enter scores. Convert with
`popindex.kinds.follower_daily_change` (helper only) and declare
`kind = "following"`. Activate that kind only by pinning it.

## Admission checklist (human, not daily)

Before adding or editing a `[sources.<name>]` row in `data/v2/sources.toml`:

1. **Platform identity** — public, verifiable feed; plugin module under
   `popindex/sources/` with a uniform name rule and offline `fetch()`.
2. **Kind** — one of the six taxonomy ids above; matches what the count
   actually measures (not what would raise a benchmark score).
3. **Operator** — stable slug for the organisation that runs the feed;
   exact copies / mirrors / language splits of the same operator share one
   within-kind slot later (Q4 a). Do not invent a new operator for a mirror.
4. **Measure** — `people` or `actions`; prefer people when both exist.
5. **Terms / access** — keyless or owner-approved keys; credentials only in
   env vars; no personal contact data in User-Agent.
6. **Daily automation** — after admission, `update` must run without prompts;
   missing keys on opt-in sources skip cleanly (exit 0).
7. **Kind pin** — if the kind is not in `pinned_kinds`, either leave the
   source unscored until an owner decision pins the kind, or obtain that
   decision first. Never auto-pin from data.
8. **Record** — fill an admission record (format below) under
   `decisions/admission/` and point at the registry diff.

Reject the admission if the operator is unverifiable, the kind is a relabel
to game a thin type, or the feed is not attention the world already records.

## Admission record format

Create `decisions/admission/<source>.md` (one file per platform):

```markdown
# Admission: <source>

- **Date:** YYYY-MM-DD
- **Reviewer:** (owner or delegated)
- **Plugin:** `popindex/sources/<module>.py`
- **Registry row:** `[sources.<source>]` in `data/v2/sources.toml`
- **Kind:** <taxonomy id>
- **Operator:** <slug>
- **Measure:** people | actions
- **Pinned kind already active?** yes | no (if no: unscored until pin decision)
- **Checklist:** platform / kind / operator / measure / terms / daily / pin
- **Decision:** admitted | rejected
- **Notes:** …
```

Existing v1/v2 plugins listed in `sources.toml` are treated as admitted by
the W4 decision record; new platforms need a new file in this format.
Per-platform files for the two free W2 sources already built:
[`decisions/admission/mastodon.md`](../decisions/admission/mastodon.md),
[`decisions/admission/ccnews.md`](../decisions/admission/ccnews.md)
(registry live; owner kind+operator sign-off recorded 2026-11-14, task
`h-v2-signoff`: `"1a, 2a"` — see those files).

## How many platforms are there?

Generated from `data/v2/sources.toml` by `python -m popindex.kinds --table`
(`popindex.kinds.render_count_table_markdown`). Rewrite the marked block with
`python -m popindex.kinds --write-admission`. Tests compare the block to the
generator so counts, operators, and source names cannot drift by hand.

<!-- BEGIN GENERATED: kinds-count-table -->

**Answer:** **8** registered source plugins (platforms), **8** distinct operators, **6** taxonomy kinds, **3** pinned-active kinds, **3** kinds populated with at least one source.

### Kinds × sources × operators

| Kind | Pinned | Sources | Operators | Source names | Operator names |
|---|---|---:|---:|---|---|
| consumption | yes | 3 | 3 | naver, wikipedia, yandex | naver, wikimedia, yandex |
| news_mentions | yes | 2 | 2 | ccnews, gdelt | commoncrawl, gdelt |
| social_post_mentions | yes | 3 | 3 | bluesky, hackernews, mastodon | bluesky, mastodon, ycombinator |
| engagement | no | 0 | 0 | — | — |
| creation | no | 0 | 0 | — | — |
| following | no | 0 | 0 | — | — |

| Totals | Count |
|---|---:|
| Platforms (registry rows) | 8 |
| Distinct operators | 8 |
| Taxonomy kinds | 6 |
| Pinned kinds | 3 |
| Populated kinds | 3 |

<!-- END GENERATED: kinds-count-table -->

## What the daily step must never do

- Add a source, kind, or operator.
- Edit `pinned_kinds` or invent weights from that day's data for type shares
  (type shares are a later Method change under the same decision).
- Prompt a human. Already-admitted sources update automatically.
