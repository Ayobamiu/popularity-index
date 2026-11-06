# 2026-11-05 — Final review: audit against acceptance criteria

(Run on 2026-11-06; file named per task convention.)

## Results

| # | Check | Result |
|---|---|---|
| 1 | `git diff --quiet contract-v1 HEAD -- tests/acceptance popindex/types.py` | exit 0 (contract untouched) |
| 2 | `uv run pytest tests -q` | 111 passed (before and after my edits) |
| 3 | METHOD.md `## Definition` vs `popindex/index.py` | small drift, **fixed** (below) |
| 4 | Provenance spot-checks | **no mismatches** (below); 4 independent platforms in `data/snapshots` (Wikipedia, GDELT, Bluesky, Hacker News) |
| 5 | redteam/REPORT.md | 10 distinct attacks, each mapped to a test file in `tests/redteam/` (all pass). `git log -p tests/redteam` (3 commits): no removed/loosened assertion lines; redteam-2 only added files |
| 6 | README run instructions | missing, **fixed**: added "Running the index" (rank / rank --json / validate / pytest / refresh scripts) |

## 3. Definition vs code

I read `index.py` line by line: per-cell sum → within-cell percentile r/(n+1) → per-day source weight =
Spearman agreement with the other sources (own copies excluded) × GLS vote share over a similarity
matrix (same-day residual correlation, floored by 30-day co-movement R²) → weighted mean with 0 for
unreported people → period = sum of daily scores / calendar days.

Drift: the old Definition said only "platforms whose daily moves track each other share one vote". The code
also merges platforms that *stray from the consensus in the same way on the same day*, and the vote is
shared "about" once (ridge λ = 0.05, so it's not exact). It also didn't mention that a source's own copies are left out of its agreement score. I rewrote the
paragraph to cover all three (119 words, under the 120-word limit). I also fixed a stale `_source_weights` docstring that still described
the pre-redteam-2 `1 + sum of sims` redundancy formula (comment-only change, no logic changed).

Not in the Definition, but correctly documented in METHOD.md Details: non-finite and negative values are dropped, and repeat values in one cell are summed.

## 4. Provenance spot-checks (live, 2026-11-06)

- **yougov.csv, 10 random rows** (seed 7): Mohamed Salah 43/29, Oprah Winfrey 97/49, Michael Schumacher 48/29,
  Khaby Lame 44/28, Shania Twain 86/57, Paul McCartney 91/71, Richard Branson 70/29, Björk 64/34,
  Caitlin Clark 73/50, Dan Brown 52/30. Each source_url page's embedded `"fame"`/`"popularity"` JSON
  matches exactly: **10/10**.
- **events.csv, 8 random rows**: I checked each against the raw wikitext of its `portal_url` (Wikipedia Current Events page for that
  date). For all 8 (Musk 2025-01-20, Sheinbaum 2025-11-04, Putin 2025-03-13, Trump 2025-01-20, Trudeau
  2025-02-01, Verstappen 2025-09-06, McGregor 2025-07-31, Pope Francis 2025-01-21), the event text is
  on that day's page and the row's `source_url` is cited there: **8/8**. I didn't fetch the news articles themselves.
- **Snapshots, 5 random nonzero values per source**, using the meta.json URL templates:
  - Hacker News (Algolia nbHits): 5/5 exact.
  - Bluesky (hitsTotal): 5/5. Four were exact. Donald Trump 2025-07-25 = 13464 live returns the documented 10000
    cap; two half-day queries return 4677 + 8787 = 13464, which confirms the split-and-sum rule in meta.json.
  - Wikipedia (sum of the 10 language editions, from Wikidata sitelinks): 5/5 exact. Jung Kook needed one retry after an
    HTTP 429 on ruwiki (6123 + 386 = 6509).
  - GDELT: I re-derived 5 values for 2025-12-03 independently from the live GKG 1.0 daily zip (sum of NUMARTS over rows whose
    folded PERSONS field contains the name): Omar Sy 1, Lewis Hamilton 33, Claudia Sheinbaum 51, Jack Ma 6,
    Sophia Loren 0. **5/5 exact.**

## Notes for later work

- CLI on the committed data: top 3 = Donald Trump, Elon Musk, Sam Altman. `validate`: yougov_spearman 0.601
  (n=169), event_recall 0.854 (n=41).
- Wikimedia and GDELT DOC rate-limit aggressively. Future refresh or audit scripts need backoff.
