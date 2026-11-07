# Logbook: rv-w1-universe (review of W1 universe research)

Date: 2026-11-07. Role: reviewer.

- Fetched all 23 external URLs cited in research/v2/w1-universe.md, and the GKG codebook PDF. All returned HTTP 200. I checked each claim against the page text.
- I re-ran every measurement and all of them reproduced:
  - the QLever counts (within 0.001% index drift);
  - the dump Content-Lengths and the sitematrix count of 348;
  - `w1_iia_toy.py`;
  - the 12-file GDELT sample (exact);
  - the full `w1_measure_top.py` run (all 21 rows exact).
- Fixed:
  - The "~5% automated, varies by site" claim cited [7], which no longer states it. It now cites [6]: 5.6% overall, 8–10% on English, under 1% on Japanese.
  - "Updates every 15 minutes" was re-cited from [12] to [11].
  - The Top-25 "bot traffic gets through" sentence is now labelled as an inference.
  - Source [24] is now cited in the text.
  - Added the re-run with `ar`, `sw` and `vi`, which loaded later on 2026-11-07: the 24-wiki union is 8,593 humans, 19% of them without an English article.
- The recommendation is unchanged, because all of its evidence holds. The file compares options with trade-offs, makes a recommendation and gives a one-sentence idea.
- Details: the "## Review notes" section of research/v2/w1-universe.md. No code changed.
