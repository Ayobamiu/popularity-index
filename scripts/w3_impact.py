#!/usr/bin/env python3
"""W3 score impact: index before vs after the owner-approved W3 changes.

"Before" = the Wikipedia main-article snapshot alone (= wikipedia.csv.gz minus
wikipedia_redirects.csv.gz); "after" = the committed wikipedia.csv.gz. Every
other source is read unchanged from the registry. Scores use the frozen v1
scoring code (popindex.index.period_score / rank).

Writes research/v2/results/w3-impact.json and .md.

Usage: uv run python scripts/w3_impact.py
"""

from __future__ import annotations

import csv
import gzip
import json
import statistics
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.index import period_score, rank  # noqa: E402
from popindex.sources import registry  # noqa: E402

SNAP = ROOT / "data" / "snapshots"
OUT_JSON = ROOT / "research" / "v2" / "results" / "w3-impact.json"
OUT_MD = ROOT / "research" / "v2" / "results" / "w3-impact.md"
PERIODS = {
    "full window 2025-01-01..2026-10-31": (date(2025, 1, 1), date(2026, 10, 31)),
    "September 2026 (red-team reference month)": (date(2026, 9, 1), date(2026, 9, 30)),
    "October 2026 (latest month)": (date(2026, 10, 1), date(2026, 10, 31)),
}


def _read(path: Path) -> dict[tuple[str, date], int]:
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        return {(r["person_id"], date.fromisoformat(r["date"])): int(r["value"]) for r in csv.DictReader(f)}


def spearman(a: dict[str, float], b: dict[str, float]) -> float:
    keys = sorted(set(a) & set(b))

    def ranks(xs: list[float]) -> list[float]:
        order = sorted(range(len(xs)), key=lambda i: xs[i])
        r = [0.0] * len(xs)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r

    ra, rb = ranks([a[k] for k in keys]), ranks([b[k] for k in keys])
    ma, mb = statistics.fmean(ra), statistics.fmean(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return cov / (va * vb)


def main() -> int:
    names = {}
    with (ROOT / "data" / "reference" / "people.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            names[r["person_id"]] = r["name"]
    redirects = _read(SNAP / "wikipedia_redirects.csv.gz")
    sources = registry()
    lo = min(s for s, _ in PERIODS.values())
    hi = max(e for _, e in PERIODS.values())
    after_all = [o for _, s in sorted(sources.items()) for o in s.fetch(None, lo, hi)]
    before_all = [
        replace(o, value=o.value - redirects.get((o.person_id, o.date), 0)) if o.source == "wikipedia" else o
        for o in after_all
    ]
    assert all(o.value >= 0 for o in before_all)

    # Redirect share of Wikipedia views per person (full window).
    main_tot: dict[str, float] = {}
    red_tot: dict[str, float] = {}
    for o in after_all:
        if o.source == "wikipedia":
            add = redirects.get((o.person_id, o.date), 0)
            main_tot[o.person_id] = main_tot.get(o.person_id, 0) + o.value - add
            red_tot[o.person_id] = red_tot.get(o.person_id, 0) + add
    gain = {p: red_tot[p] / main_tot[p] for p in main_tot if main_tot[p] > 0}
    gains_sorted = sorted(gain.items(), key=lambda kv: -kv[1])

    result: dict = {
        "decision": "decisions/w3-names.md",
        "changes_measured": ["Q3 Wikipedia redirect pageviews (C2-unique redirects only)"],
        "redirect_gain_pct": {
            "median": 100 * statistics.median(gain.values()),
            "p90": 100 * statistics.quantiles(gain.values(), n=10)[-1],
            "max": 100 * gains_sorted[0][1],
            "total": 100 * sum(red_tot.values()) / sum(main_tot.values()),
            "top10": [(p, names.get(p, p), round(100 * g, 2)) for p, g in gains_sorted[:10]],
        },
        "periods": {},
    }
    for label, (start, end) in PERIODS.items():
        obs_a = [o for o in after_all if start <= o.date <= end]
        obs_b = [o for o in before_all if start <= o.date <= end]
        sa, sb = period_score(obs_a, start, end), period_score(obs_b, start, end)
        ra, rb = rank(sa), rank(sb)
        pos_a = {p: i + 1 for i, p in enumerate(ra)}
        pos_b = {p: i + 1 for i, p in enumerate(rb)}
        top50 = [
            (pos_b[p], pos_a[p], p, names.get(p, p))
            for p in rb[:50]
            if pos_a[p] != pos_b[p]
        ]
        entered = [p for p in ra[:50] if p not in set(rb[:50])]
        moves = [abs(pos_a[p] - pos_b[p]) for p in pos_b]
        result["periods"][label] = {
            "n_people": len(sa),
            "spearman_scores": spearman(sa, sb),
            "top10_before": rb[:10],
            "top10_after": ra[:10],
            "top10_identical": ra[:10] == rb[:10],
            "top50_overlap": len(set(ra[:50]) & set(rb[:50])),
            "top50_changed": top50,
            "entered_top50": entered,
            "max_abs_rank_move": max(moves),
            "mean_abs_rank_move": statistics.fmean(moves),
            "people_moved": sum(1 for m in moves if m),
        }
    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    g = result["redirect_gain_pct"]
    md = [
        "# W3 score impact (owner-approved changes only)",
        "",
        "Generated by `uv run python scripts/w3_impact.py` (numbers below are copied from",
        "`w3-impact.json`). Decision: [decisions/w3-names.md](../../../decisions/w3-names.md).",
        "",
        "**What changed in the scores:** only owner answer Q3, Wikipedia redirect pageviews for",
        "redirects that pass the uniqueness rule C2. No other source changed (see METHOD.md,",
        "\"W3 name matching\": P's context rule is not yet applied to name-queried sources).",
        "\"Before\" = main-article Wikipedia views only (v1); \"after\" = main + C2 redirect views.",
        "Scores from the unchanged v1 scoring code (`popindex.index.period_score`).",
        "",
        "## Size of the Wikipedia change",
        "",
        f"Redirect views as a share of main-article views, per person, full window: median "
        f"{g['median']:.2f}%, 90th percentile {g['p90']:.2f}%, max {g['max']:.2f}%; all people "
        f"together {g['total']:.2f}%. (Research measured +1% to +7% on two enwiki examples.)",
        "",
        "| Person | Redirect gain |",
        "|---|---|",
        *[f"| {n} ({p}) | +{v}% |" for p, n, v in g["top10"]],
        "",
        "Spot check of the largest gains (raw cache `data/raw/wikipedia/redirects/`): Leo XIV's are",
        "his pre-papal name (en `Robert_Francis_Prevost` 5.42M views, es/pl `Robert_Prevost`); Lisa's",
        "are her disambiguated titles (ja `リサ_(BLACKPINK)`, en `Lisa_(Thai_rapper)`); Addison Rae's",
        "is her full name. Known wrong-target redirects that still pass C2 are small: for Taylor",
        "Swift, `Andrea_Finlay` (her mother, 66 views), `Monologue_Song` (46), `Taylor_(fragrance)` (33)",
        "against 83,978 for `Taylor_swift` alone. C2 is pinned and is not retuned to remove them.",
        "",
        "## Rank impact",
        "",
    ]
    for label, r in result["periods"].items():
        md += [
            f"### {label}",
            "",
            f"* Spearman (scores before vs after, n={r['n_people']}): **{r['spearman_scores']:.5f}**",
            f"* Top 10 identical: **{'yes' if r['top10_identical'] else 'no'}**; top-50 overlap "
            f"{r['top50_overlap']}/50; people whose rank moved: {r['people_moved']}; "
            f"max move {r['max_abs_rank_move']}, mean move {r['mean_abs_rank_move']:.2f}.",
            "",
        ]
        if r["top50_changed"]:
            md += ["Rank changes among the before-top-50:", "", "| Before | After | Person |", "|---|---|---|"]
            md += [f"| {b} | {a} | {n} ({p}) |" for b, a, p, n in r["top50_changed"]]
            md += [""]
        else:
            md += ["No rank change in the before-top-50.", ""]
        if r["entered_top50"]:
            md += [f"Entered the top 50: {', '.join(names.get(p, p) for p in r['entered_top50'])}.", ""]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(OUT_MD.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
