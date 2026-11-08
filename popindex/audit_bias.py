"""Shared-bias audit (ROADMAP-v2.md W8; recipe in research/v2/W8-bias.md).

Read-only diagnostic: compares who sits in the top ranks with frozen external
reference tables (UN population R1, Pantheon fame-shaped R2) and measures how
much each platform moves composition when removed. **Never** feeds references
into ``period_score`` or changes any stored scores.

Metrics (pre-registered shape; informational — no pass/fail bar until an owner
decision records one):

* **M1** composition of eligible universe and top-k (k in {100, 1000}) vs R1/R2
  (absolute gaps, total variation, population-normalised country presence);
* **M2** leave-one-platform-out: Spearman of full vs leave-i ranks, top-100
  pairwise order-flip fraction, and change in M1 gaps when i is removed;
* **M3** per-platform top-100 gap vectors vs the same references, mean gap and
  pairwise correlation of gap vectors;
* **M4** monthly time series of TV(region), TV(gender), US/Anglo/tech shares
  from one ``daily_scores`` pass (no extra network).

Entry: ``python -m popindex audit-bias`` writes ``reports/bias-audit.md``
(+ ``reports/bias-audit.json``). Exit 0 always.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

from popindex.index import daily_scores, period_score, rank
from popindex.sources import registry
from popindex.types import Observation
from popindex.validate import END as WINDOW_END
from popindex.validate import START as WINDOW_START
from popindex.validate import spearman

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_DIR = ROOT / "data" / "reference"
REPORTS_DIR = ROOT / "reports"

TOP_KS = (100, 1000)
ANGLO = frozenset({"US", "CA", "GB", "IE", "AU", "NZ"})
TECH_FIELDS = frozenset({"tech", "internet"})
# Language footprint buckets from Pantheon L (Wikipedia language-edition count).
L_BUCKETS = ((25, "L<25"), (50, "L<50"), (100, "L<100"), (math.inf, "L>=100"))


def read_csv(path: Path) -> list[dict[str, str]]:
    """CSV rows, skipping ``#`` provenance comment lines."""
    with path.open(newline="", encoding="utf-8") as f:
        lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
    return list(csv.DictReader(lines))


def total_variation(p: dict[str, float], q: dict[str, float]) -> float:
    """TV distance ½ Σ_b |p[b] − q[b]| over the union of buckets (missing = 0)."""
    keys = set(p) | set(q)
    return 0.5 * sum(abs(p.get(b, 0.0) - q.get(b, 0.0)) for b in keys)


def shares_of(ids: Iterable[str], attrs: dict[str, dict[str, str]], key: str) -> dict[str, float]:
    """Share of people in ``ids`` by attribute ``key`` (unknown if missing)."""
    ids = list(ids)
    if not ids:
        return {}
    counts: Counter[str] = Counter()
    for pid in ids:
        counts[attrs.get(pid, {}).get(key, "unknown") or "unknown"] += 1
    n = len(ids)
    return {b: c / n for b, c in sorted(counts.items())}


def absolute_gaps(p: dict[str, float], ref: dict[str, float]) -> dict[str, float]:
    """p[b] − ref[b] for every bucket in either distribution."""
    return {b: p.get(b, 0.0) - ref.get(b, 0.0) for b in sorted(set(p) | set(ref))}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    """Cosine similarity of two sparse gap vectors (0 if either is zero)."""
    keys = sorted(set(a) | set(b))
    if not keys:
        return 0.0
    va = [a.get(k, 0.0) for k in keys]
    vb = [b.get(k, 0.0) for k in keys]
    na = math.sqrt(sum(x * x for x in va))
    nb = math.sqrt(sum(x * x for x in vb))
    if na < 1e-15 or nb < 1e-15:
        return 0.0
    return sum(x * y for x, y in zip(va, vb)) / (na * nb)


def pearson_corr(a: dict[str, float], b: dict[str, float]) -> float:
    """Pearson correlation of aligned gap vectors (0 if either is constant)."""
    keys = sorted(set(a) | set(b))
    if len(keys) < 2:
        return 0.0
    va = [a.get(k, 0.0) for k in keys]
    vb = [b.get(k, 0.0) for k in keys]
    ma, mb = sum(va) / len(va), sum(vb) / len(vb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(va, vb))
    va_ = sum((x - ma) ** 2 for x in va)
    vb_ = sum((y - mb) ** 2 for y in vb)
    return cov / math.sqrt(va_ * vb_) if va_ > 1e-15 and vb_ > 1e-15 else 0.0


def pairwise_flip_fraction(order_a: list[str], order_b: list[str], top: int = 100) -> float:
    """Fraction of pairs among the union of the two top-``top`` lists that disagree on order.

    Equivalent to a normalised Kendall-tau distance on that restricted set
    (ties broken by the input list order already established by ``rank``).
    """
    a = order_a[:top]
    b = order_b[:top]
    people = sorted(set(a) | set(b))
    if len(people) < 2:
        return 0.0
    ra = {p: i for i, p in enumerate(a)}
    rb = {p: i for i, p in enumerate(b)}
    # People missing from one side sort after everyone present there.
    n_a, n_b = len(a), len(b)
    flips = 0
    pairs = 0
    for i, p in enumerate(people):
        for q in people[i + 1 :]:
            pairs += 1
            ap, aq = ra.get(p, n_a), ra.get(q, n_a)
            bp, bq = rb.get(p, n_b), rb.get(q, n_b)
            if (ap - aq) * (bp - bq) < 0:
                flips += 1
    return flips / pairs if pairs else 0.0


def l_bucket(l_value: str | float | None) -> str:
    """Map Pantheon language-edition count L into a coarse footprint bucket."""
    try:
        l = float(l_value) if l_value is not None and str(l_value).strip() != "" else 0.0
    except ValueError:
        l = 0.0
    for bound, label in L_BUCKETS:
        if l < bound:
            return label
    return "L>=100"


def load_attributes(ref_dir: Path = REFERENCE_DIR) -> dict[str, dict[str, str]]:
    """person_id -> audit attributes (field, country, region, gender, occupation, language)."""
    people = read_csv(ref_dir / "people.csv")
    regions = {r["country"]: r["region"] for r in read_csv(ref_dir / "un_m49_regions.csv")}
    genders = {r["person_id"]: r["gender"] for r in read_csv(ref_dir / "wikidata_attributes.csv")}
    pantheon = {r["person_id"]: r for r in read_csv(ref_dir / "pantheon.csv")}
    out: dict[str, dict[str, str]] = {}
    for row in people:
        pid = row["person_id"]
        country = row["country"]
        pan = pantheon.get(pid, {})
        field = row["field"]
        out[pid] = {
            "name": row["name"],
            "field": field,
            "country": country,
            "region": regions.get(country, "unknown"),
            "gender": genders.get(pid, "unknown"),
            "occupation": pan.get("occupation") or "unknown",
            "language": l_bucket(pan.get("l")),
            "language_sphere": "anglo" if country in ANGLO else "non_anglo",
            "techish": "tech_internet" if field in TECH_FIELDS else "other",
        }
    return out


def load_r1(ref_dir: Path = REFERENCE_DIR) -> dict[str, dict[str, float]]:
    """R1 UN population shares: country iso2 -> world_share, region name -> world_share."""
    rows = read_csv(ref_dir / "un_population_2023.csv")
    country: dict[str, float] = {}
    region: dict[str, float] = {}
    for r in rows:
        share = float(r["world_share"])
        if r["kind"] == "country":
            country[r["key"]] = share
        elif r["kind"] == "region":
            region[r["key"]] = share
    return {"country": country, "region": region}


def load_r2(ref_dir: Path = REFERENCE_DIR) -> dict[str, dict[str, float]]:
    """R2 Pantheon fame-shaped shares by gender and occupation."""
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for r in read_csv(ref_dir / "pantheon_ref_shares.csv"):
        out[r["attribute"]][r["bucket"]] = float(r["share"])
    return dict(out)


def _period_from_daily(
    daily: dict[str, dict[date, float]], start: date, end: date
) -> dict[str, float]:
    """Mean daily score over [start, end]; absent days count 0; people with any day in window."""
    n_days = (end - start).days + 1
    if n_days <= 0:
        return {}
    out: dict[str, float] = {}
    for p, days in daily.items():
        inside = [v for d, v in days.items() if start <= d <= end]
        if inside:
            # Full calendar mean (zeros on silent days), matching period_score.
            out[p] = sum(days.get(start + timedelta(days=i), 0.0) for i in range(n_days)) / n_days
    return out


def composition_block(
    people_ids: list[str],
    attrs: dict[str, dict[str, str]],
    r1: dict[str, dict[str, float]],
    r2: dict[str, dict[str, float]],
    label: str,
) -> dict:
    """One M1 block: shares, gaps vs R1/R2, TV, and population-normalised country presence."""
    keys = ("field", "gender", "country", "region", "occupation", "language", "language_sphere")
    shares = {k: shares_of(people_ids, attrs, k) for k in keys}
    # R1: region + country vs UN population.
    gaps_r1_region = absolute_gaps(shares["region"], r1["region"])
    gaps_r1_country = absolute_gaps(shares["country"], r1["country"])
    # R2: gender + occupation vs Pantheon.
    gaps_r2_gender = absolute_gaps(shares["gender"], r2.get("gender", {}))
    gaps_r2_occupation = absolute_gaps(shares["occupation"], r2.get("occupation", {}))
    pop_norm = {
        c: (shares["country"].get(c, 0.0) / r1["country"][c]) if r1["country"].get(c, 0) > 0 else None
        for c in sorted(set(shares["country"]) | set(r1["country"]))
        if c in shares["country"]
    }
    return {
        "label": label,
        "n": len(people_ids),
        "shares": shares,
        "tv_r1_region": total_variation(shares["region"], r1["region"]),
        "tv_r1_country": total_variation(shares["country"], r1["country"]),
        "tv_r2_gender": total_variation(shares["gender"], r2.get("gender", {})),
        "tv_r2_occupation": total_variation(shares["occupation"], r2.get("occupation", {})),
        "gaps_r1_region": gaps_r1_region,
        "gaps_r1_country": gaps_r1_country,
        "gaps_r2_gender": gaps_r2_gender,
        "gaps_r2_occupation": gaps_r2_occupation,
        "population_normalised_country": pop_norm,
        "us_share": shares["country"].get("US", 0.0),
        "anglo_share": shares["language_sphere"].get("anglo", 0.0),
        "tech_internet_share": shares_of(people_ids, attrs, "techish").get("tech_internet", 0.0),
        "male_share": shares["gender"].get("male", 0.0),
    }


def m1_for_ranking(
    ranked: list[str],
    attrs: dict[str, dict[str, str]],
    r1: dict[str, dict[str, float]],
    r2: dict[str, dict[str, float]],
) -> dict:
    """Universe + top-k composition blocks for one ranked list."""
    universe = composition_block(ranked, attrs, r1, r2, "eligible_universe")
    top: dict[str, dict] = {}
    for k in TOP_KS:
        kk = min(k, len(ranked))
        top[str(k)] = composition_block(ranked[:kk], attrs, r1, r2, f"top_{kk}")
    return {"universe": universe, "top": top}


def platform_raw_totals(
    observations: Iterable[Observation], source: str, start: date, end: date
) -> dict[str, float]:
    """One platform's own ranking signal: sum of raw values in [start, end]."""
    totals: dict[str, float] = {}
    for o in observations:
        if o.source != source or not (start <= o.date <= end):
            continue
        v = float(o.value)
        if not math.isfinite(v) or v < 0:
            continue
        totals[o.person_id] = totals.get(o.person_id, 0.0) + v
    return totals


def gap_vector(block: dict, which: str = "gaps_r1_region") -> dict[str, float]:
    return dict(block.get(which, {}))


def run_audit(
    observations: list[Observation] | None = None,
    start: date = WINDOW_START,
    end: date = WINDOW_END,
    ref_dir: Path = REFERENCE_DIR,
) -> dict:
    """Compute M1–M4 offline from observations + committed reference tables."""
    attrs = load_attributes(ref_dir)
    r1 = load_r1(ref_dir)
    r2 = load_r2(ref_dir)

    if observations is None:
        sources = registry()
        observations = []
        for name in sorted(sources):
            observations.extend(sources[name].fetch(None, start, end))

    present = sorted({o.source for o in observations})
    # One daily_scores pass powers M1 (full window) and M4 (monthly).
    daily = daily_scores(
        [o for o in observations if start - timedelta(days=29) <= o.date <= end]
    )
    full_scores = _period_from_daily(daily, start, end)
    # Keep only people we have attributes for (reference universe); others can't enter M1 joins.
    full_scores = {p: s for p, s in full_scores.items() if p in attrs}
    ranked = rank(full_scores)

    m1 = m1_for_ranking(ranked, attrs, r1, r2)

    # --- M2: leave-one-platform-out ---
    m2_sources: dict[str, dict] = {}
    top_key = "100" if "100" in m1["top"] else next(iter(m1["top"]))
    base_top = m1["top"][top_key]
    base_region_gaps = gap_vector(base_top, "gaps_r1_region")
    base_gender_gaps = gap_vector(base_top, "gaps_r2_gender")
    base_tech = base_top["tech_internet_share"]
    base_anglo = base_top["anglo_share"]

    for src in present:
        rest = [o for o in observations if o.source != src]
        leave_scores = period_score(rest, start, end)
        leave_scores = {p: s for p, s in leave_scores.items() if p in attrs}
        leave_ranked = rank(leave_scores)
        # Align spearman over union of scored people (0 where missing).
        people = sorted(set(full_scores) | set(leave_scores))
        rho = (
            spearman(
                [full_scores.get(p, 0.0) for p in people],
                [leave_scores.get(p, 0.0) for p in people],
            )
            if len(people) >= 2
            else None
        )
        leave_m1 = m1_for_ranking(leave_ranked, attrs, r1, r2)
        leave_top = leave_m1["top"][top_key]
        m2_sources[src] = {
            "spearman_vs_full": rho,
            "top100_pairwise_flip_fraction": pairwise_flip_fraction(ranked, leave_ranked, 100),
            "delta_tv_r1_region": leave_top["tv_r1_region"] - m1["top"][top_key]["tv_r1_region"],
            "delta_tv_r2_gender": leave_top["tv_r2_gender"] - m1["top"][top_key]["tv_r2_gender"],
            "delta_tech_internet_share": leave_top["tech_internet_share"] - base_tech,
            "delta_anglo_share": leave_top["anglo_share"] - base_anglo,
            "delta_gaps_r1_region": {
                b: leave_top["gaps_r1_region"].get(b, 0.0) - base_region_gaps.get(b, 0.0)
                for b in sorted(set(leave_top["gaps_r1_region"]) | set(base_region_gaps))
            },
            "delta_gaps_r2_gender": {
                b: leave_top["gaps_r2_gender"].get(b, 0.0) - base_gender_gaps.get(b, 0.0)
                for b in sorted(set(leave_top["gaps_r2_gender"]) | set(base_gender_gaps))
            },
        }

    # --- M3: per-platform demographic tilt ---
    platform_gaps: dict[str, dict[str, float]] = {}
    platform_blocks: dict[str, dict] = {}
    for src in present:
        totals = platform_raw_totals(observations, src, start, end)
        totals = {p: v for p, v in totals.items() if p in attrs}
        plat_ranked = rank(totals)
        block = composition_block(plat_ranked[: min(100, len(plat_ranked))], attrs, r1, r2, f"{src}_top100")
        platform_blocks[src] = block
        # Gap vector used for shared-bias correlation: region (R1) + gender (R2) + tech share as one dim.
        vec = dict(block["gaps_r1_region"])
        for b, g in block["gaps_r2_gender"].items():
            vec[f"gender:{b}"] = g
        vec["tech_internet_share_gap"] = block["tech_internet_share"] - (
            sum(1 for p in attrs if attrs[p]["techish"] == "tech_internet") / max(len(attrs), 1)
        )
        platform_gaps[src] = vec

    pair_corr: dict[str, float] = {}
    pair_cos: dict[str, float] = {}
    for i, s in enumerate(present):
        for t in present[i + 1 :]:
            pair_corr[f"{s}__{t}"] = pearson_corr(platform_gaps[s], platform_gaps[t])
            pair_cos[f"{s}__{t}"] = cosine(platform_gaps[s], platform_gaps[t])

    mean_gap: dict[str, float] = {}
    if present:
        keys = sorted({k for g in platform_gaps.values() for k in g})
        for k in keys:
            mean_gap[k] = sum(platform_gaps[s].get(k, 0.0) for s in present) / len(present)

    m3 = {
        "per_platform_top100": {
            s: {
                "n": platform_blocks[s]["n"],
                "tv_r1_region": platform_blocks[s]["tv_r1_region"],
                "tv_r2_gender": platform_blocks[s]["tv_r2_gender"],
                "us_share": platform_blocks[s]["us_share"],
                "anglo_share": platform_blocks[s]["anglo_share"],
                "male_share": platform_blocks[s]["male_share"],
                "tech_internet_share": platform_blocks[s]["tech_internet_share"],
                "gaps_r1_region": platform_blocks[s]["gaps_r1_region"],
                "gaps_r2_gender": platform_blocks[s]["gaps_r2_gender"],
            }
            for s in present
        },
        "mean_gap_vector": mean_gap,
        "pairwise_gap_pearson": pair_corr,
        "pairwise_gap_cosine": pair_cos,
        "mean_pairwise_pearson": (sum(pair_corr.values()) / len(pair_corr)) if pair_corr else None,
    }

    # --- M4: monthly time series from the same daily map ---
    series: list[dict] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        first = date(y, m, 1)
        if m == 12:
            last = date(y, 12, 31)
        else:
            last = date(y, m + 1, 1) - timedelta(days=1)
        a, b = max(first, start), min(last, end)
        month_scores = _period_from_daily(daily, a, b)
        month_scores = {p: s for p, s in month_scores.items() if p in attrs}
        month_ranked = rank(month_scores)
        kk = min(100, len(month_ranked))
        if kk:
            block = composition_block(month_ranked[:kk], attrs, r1, r2, f"{y:04d}-{m:02d}")
            series.append(
                {
                    "month": f"{y:04d}-{m:02d}",
                    "n_top": kk,
                    "tv_r1_region": block["tv_r1_region"],
                    "tv_r2_gender": block["tv_r2_gender"],
                    "us_share": block["us_share"],
                    "anglo_share": block["anglo_share"],
                    "tech_internet_share": block["tech_internet_share"],
                    "male_share": block["male_share"],
                }
            )
        if m == 12:
            y, m = y + 1, 1
        else:
            m += 1

    return {
        "recipe": "research/v2/W8-bias.md M1–M4",
        "severity": "informational_only",
        "score_input": False,
        "window": f"{start.isoformat()}..{end.isoformat()}",
        "sources": present,
        "n_observations": len(observations),
        "n_ranked": len(ranked),
        "top_ids_100": ranked[:100],
        "m1": m1,
        "m2": {"held_out": m2_sources, "top_k_compared": top_key},
        "m3": m3,
        "m4": {"monthly": series},
        "references": {
            "R1": "data/reference/un_population_2023.csv (+ un_m49_regions.csv)",
            "R2": "data/reference/pantheon_ref_shares.csv",
            "attributes": "data/reference/people.csv + wikidata_attributes.csv + pantheon.csv",
        },
        "assumptions": [
            "Q1: compare to both R1 and R2 every time (research recommendation; no decisions/ yet).",
            "Q2: informational only — no CI fail/pass bar.",
            "Q3: Wikidata P21 snapshot committed for audit joins only.",
            "R3 (Wikidata universe prior) deferred until W1 open universe.",
            "M5 (location lens) deferred until W6 ships.",
        ],
    }


def _pct(x: float | None) -> str:
    return f"{100 * x:.1f}%" if x is not None else "n/a"


def _fmt(x: float | None, digits: int = 3) -> str:
    return f"{x:.{digits}f}" if x is not None else "n/a"


def _top_gaps(gaps: dict[str, float], n: int = 8) -> list[tuple[str, float]]:
    return sorted(gaps.items(), key=lambda kv: -abs(kv[1]))[:n]


def render_markdown(result: dict) -> str:
    """Human-readable bias audit report (informational; no pass/fail)."""
    m1 = result["m1"]
    uni = m1["universe"]
    top100 = m1["top"].get("100") or next(iter(m1["top"].values()))
    lines = [
        "# Shared-bias audit",
        "",
        "W8 diagnostic per `research/v2/W8-bias.md`. **Informational only** — gaps are",
        "reported, not gated. Reference tables (UN population R1, Pantheon R2) audit the",
        "index; they never enter `period_score`. This run changes no scores.",
        "",
        f"Window: {result['window']}; sources: {', '.join(result['sources'])};",
        f"observations: {result['n_observations']}; ranked people: {result['n_ranked']}.",
        "",
        "## Assumptions",
        "",
    ]
    for a in result["assumptions"]:
        lines.append(f"- {a}")
    lines += [
        "",
        "## M1 — Composition vs reference",
        "",
        "Eligible universe vs top-100 (top-1000 equals the universe while n ≤ 1000).",
        "",
        "| slice | n | TV region (R1) | TV gender (R2) | US | Anglo | male | tech+internet |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        f"| universe | {uni['n']} | {_fmt(uni['tv_r1_region'])} | {_fmt(uni['tv_r2_gender'])} | "
        f"{_pct(uni['us_share'])} | {_pct(uni['anglo_share'])} | {_pct(uni['male_share'])} | "
        f"{_pct(uni['tech_internet_share'])} |",
        f"| top-100 | {top100['n']} | {_fmt(top100['tv_r1_region'])} | {_fmt(top100['tv_r2_gender'])} | "
        f"{_pct(top100['us_share'])} | {_pct(top100['anglo_share'])} | {_pct(top100['male_share'])} | "
        f"{_pct(top100['tech_internet_share'])} |",
        "",
        "Largest absolute region gaps (top-100 − R1 world population share):",
        "",
    ]
    for b, g in _top_gaps(top100["gaps_r1_region"]):
        lines.append(f"- {b}: {g:+.3f}")
    lines += ["", "Largest gender gaps (top-100 − R2 Pantheon):", ""]
    for b, g in _top_gaps(top100["gaps_r2_gender"]):
        lines.append(f"- {b}: {g:+.3f}")

    lines += [
        "",
        "Population-normalised country presence (top-100 share / world pop share), highest:",
        "",
    ]
    pn = [
        (c, v)
        for c, v in top100["population_normalised_country"].items()
        if v is not None and top100["shares"]["country"].get(c, 0) > 0
    ]
    for c, v in sorted(pn, key=lambda kv: -kv[1])[:10]:
        lines.append(f"- {c}: {v:.2f}×")

    lines += [
        "",
        "## M2 — Leave-one-platform-out (composition movement)",
        "",
        "Rebuild the headline with each source removed. High Spearman + tiny composition",
        "deltas ⇒ remaining platforms still share the skew.",
        "",
        "| held out | Spearman vs full | top-100 order-flip frac | Δ TV region | Δ Anglo | Δ tech+internet |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s, row in result["m2"]["held_out"].items():
        lines.append(
            f"| {s} | {_fmt(row['spearman_vs_full'])} | {_fmt(row['top100_pairwise_flip_fraction'])} | "
            f"{row['delta_tv_r1_region']:+.3f} | {row['delta_anglo_share']:+.3f} | "
            f"{row['delta_tech_internet_share']:+.3f} |"
        )

    lines += [
        "",
        "## M3 — Cross-platform agreement of demographic tilt",
        "",
        "Each platform's own top-100 (raw totals) vs the same references. High mean",
        "Western/male/tech gaps **and** high pairwise gap correlation ⇒ shared bias.",
        "",
        "| platform | TV region | US | Anglo | male | tech+internet |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s, row in result["m3"]["per_platform_top100"].items():
        lines.append(
            f"| {s} | {_fmt(row['tv_r1_region'])} | {_pct(row['us_share'])} | "
            f"{_pct(row['anglo_share'])} | {_pct(row['male_share'])} | {_pct(row['tech_internet_share'])} |"
        )
    lines += [
        "",
        f"Mean pairwise Pearson of gap vectors: {_fmt(result['m3']['mean_pairwise_pearson'])}.",
        "",
        "Pairwise Pearson:",
        "",
    ]
    for k, v in sorted(result["m3"]["pairwise_gap_pearson"].items()):
        lines.append(f"- {k.replace('__', ' vs ')}: {_fmt(v)}")

    lines += [
        "",
        "## M4 — Monthly series (top-100)",
        "",
        "| month | TV region | TV gender | US | Anglo | male | tech+internet |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in result["m4"]["monthly"]:
        lines.append(
            f"| {row['month']} | {_fmt(row['tv_r1_region'])} | {_fmt(row['tv_r2_gender'])} | "
            f"{_pct(row['us_share'])} | {_pct(row['anglo_share'])} | {_pct(row['male_share'])} | "
            f"{_pct(row['tech_internet_share'])} |"
        )

    lines += [
        "",
        "## References",
        "",
        f"- R1: `{result['references']['R1']}`",
        f"- R2: `{result['references']['R2']}` (CC BY-SA 4.0; Yu et al. 2016)",
        f"- Attributes: `{result['references']['attributes']}`",
        "",
        "Machine-readable twin: `reports/bias-audit.json`.",
        "",
    ]
    return "\n".join(lines)


def write_report(result: dict, out_dir: Path = REPORTS_DIR) -> tuple[Path, Path]:
    """Write bias-audit.md + bias-audit.json; returns both paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path, json_path = out_dir / "bias-audit.md", out_dir / "bias-audit.json"
    md_path.write_text(render_markdown(result), encoding="utf-8")
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return md_path, json_path


def main(argv: list[str] | None = None) -> int:
    out_dir = Path(argv[0]) if argv else REPORTS_DIR
    result = run_audit()
    md_path, json_path = write_report(result, out_dir)
    top = result["m1"]["top"].get("100") or next(iter(result["m1"]["top"].values()))
    print(
        f"bias audit (informational): top-100 TV(region)={_fmt(top['tv_r1_region'])} "
        f"US={_pct(top['us_share'])} Anglo={_pct(top['anglo_share'])} "
        f"mean pairwise gap Pearson={_fmt(result['m3']['mean_pairwise_pearson'])}"
    )
    print(f"wrote {md_path} and {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
