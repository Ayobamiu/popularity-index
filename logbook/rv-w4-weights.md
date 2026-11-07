# rv-w4-weights: citation review of research/v2/w4-weights.md

Date: 2026-11-07. Role: reviewer. Only `research/v2/w4-weights.md` was edited (plus this file).
No code, METHOD.md, tests or decisions were changed.

## How I checked

* External sources: each of the 20 URLs was opened (Keenable fetch, or curl when the page was
  script-rendered) and the cited sentence compared with the page text. Quotes in the doc are now
  verbatim from the page.
* Internal claims: compared with METHOD.md (Definition, Steps 2–3, Known limits, Sources table),
  redteam/REPORT.md (R2-1, R2-2 tables), research/v2/redteam-fixes/rt-split-floor.md (option A),
  `popindex/sources/` (plugin list), `scripts/refresh_bluesky.py` (uses `hitsTotal`),
  tests/acceptance/test_simple.py and test_arbitrage_free.py, ROADMAP-v2.md W4.
* Recomputed the worked example (0.600, 0.693, 0.7375, 0.875, 0.669): all correct.
* Counted the Definition words with the same rule as test_simple.py (`split()`).

## Source-by-source result

| # | Claim | Result |
|---|---|---|
| 1 | pageviews split by agent user/spider/automated | Reference page lists endpoints only; the agent text is on the *concepts* page ("Spiders and automated traffic"). Added that URL. |
| 2 | unique devices per project, proxy for users | Supported ("counts unique devices per project per day and month"; "proxy to count users"). |
| 3 | daily edits per page by editor type | Reference page lists "Get number of edits to a page" but not editor types. Added the examples page, which shows `/edits/per-page/…/user/daily/…` and "registered users that are not bots". |
| 4 | GDELT returns article counts | Partly: `TimelineVol` is a *share* of coverage, `TimelineVolRaw` is the raw count. Reworded. |
| 5 | Bluesky searchPosts counts posts | Doc page is script-rendered, no field text. Added source 21 (atproto lexicon): optional `hitsTotal`, "may be rounded/truncated". Reworded. |
| 6 | HN stories and comments | Supported (`tags=story/comment`, `nbHits`). |
| 7 | Mastodon `uses` and `accounts` | Supported; added verbatim definitions. |
| 8 | CC-NEWS is news articles | Supported; added quote. |
| 9 | YouTube viewCount / likeCount / commentCount | Supported; commentCount quote corrected to "the number of comments for the video". |
| 10 | Trends scaled 0–100 | Supported; added quote. |
| 11 | PlumX five categories | Supported; Usage/Mentions examples corrected to the page's own lists. |
| 12 | OECD/JRC handbook | OECD page 403s scripts. Switched to the JRC full-text PDF; verified quotes on pp. 31–32 (value judgements, "most composite indicators rely on equal weighting", double counting, dimensions with more variables) and section 6 (PCA/FA, DEA, budget allocation, AHP). Grouping claim reworded to match. |
| 13 | JRC COIN slides | Supported; reasons now quoted. |
| 14 | HDI geometric mean; education = mean of two | Supported. |
| 15 | Dawes "quite robust", admissions example | Supported; added .48 figure and quote. |
| 16 | Douceur, Sybil | Supported; replaced paraphrase with abstract quote. |
| 17 | COS preregistration definition | Supported; replaced paraphrase with quote. |
| 18 | Goodhart quote | Supported; noted it is Strathern's phrasing. |
| 19 | West, G-TAB | Supported; author was "West et al." but the arXiv entry lists one author (Robert West). Fixed. |
| 20 | GNI Trends basics | Supported; quote added. |

## Other errors fixed

* **"All seven committed sources"** was wrong: `popindex/sources/` has six plugins. Fixed to six.
  (The r-w4-weights-v2 summary also says 7; later tasks should use 6.)
* **Definition word count** was marked as an unchecked assumption. Checked: today 112 words; the
  draft would make it **131, failing the frozen ≤120 test**. Added a 39-word draft that gives 115
  words, and made owner Question 7 a concrete choice (short draft / long draft / own wording).
* Summary table column renamed "Hard to game (arbitrage-free)" so all three SPEC criteria are named.

## Structure check (passes)

* Three options (A fixed by rule, B equal per type, C pre-registered data-derived), each with
  simple / scalable / arbitrage-free trade-offs, plus a summary table.
* Clear recommendation (Option B with type → operator → source tree and exact-copy merge).
* One-sentence plain idea present at the top.
* Seven owner questions, each with lettered options and a recommendation.

## Left as assumptions (already labelled in the doc)

* Stocks should enter as daily change (Question 2).
* Most red-team tests still pass under fixed weights (needs a builder to re-run tests/redteam/).
* Effect on YouGov correlation and event recall: not measured, on purpose.

## Attempt 2 (2026-11-07): fixes after reviewer rejection

The reviewer found source [21] dead (HTTP 404). Fixes:

* **[21] Bluesky lexicon** was at repo-root `lexicons/…`, which now returns 404. Replaced with
  https://github.com/bluesky-social/atproto/blob/main/packages/api/lexicons/app/bsky/feed/searchPosts.json
  (HTTP 200). Re-read the raw JSON: output `required: ["posts"]`; `hitsTotal` description is
  "Count of search hits. Optional, may be rounded/truncated, and may not be possible to paginate
  through all hits." The Taxonomy row now quotes that exact text and cites [21] as the primary
  source ([5] kept only as the endpoint page, since its field text is rendered by script).
* **[16] Douceur** Microsoft Research page returned 403 to scripts. Replaced with the full-text PDF
  (https://www.freehaven.net/anonbib/cache/sybil.pdf, 200) plus the Springer page (200). Checked the
  quoted sentence ("without a logically centralized authority, Sybil attacks are always possible
  except under extreme and unrealistic assumptions") in the abstract of the PDF.
* **[12] OECD handbook**: removed the OECD landing-page URL (403 to scripts); the JRC full-text PDF
  (200) remains the cited copy. Added ISBN 978-92-64-04345-9, checked on the PDF's front matter.
* **Link check re-run** with curl (`-L`, browser user agent) over every URL in the doc: all 24
  unique URLs return HTTP 200.
