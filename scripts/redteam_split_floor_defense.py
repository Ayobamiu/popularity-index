"""PROTOTYPE ONLY (not the index): cutoff-free defense against the sub-floor noisy split (R2 / A2).

sim_level(s, t, d) = max(0, Pearson over people of the two sources' TRAILING-30-DAY MEAN residuals),
residual = percentile (0 if unreported) minus the unweighted mean percentile of all sources that day.
Fresh daily noise averages out over 30 days (variance / 30) while a split platform's persistent
deviation from everyone else does not, so its pieces look alike again; independent platforms keep
their own persistent deviations. Combined as sim = max(sim_day, sim_move, sim_level), no new constant
(the 30 days are the window the index already uses). Applied by monkeypatching popindex.index._comovement
in this process only; popindex/index.py is not modified.

Usage: PYTHONPATH=. uv run python scripts/redteam_split_floor_defense.py
"""

import math
from collections import defaultdict
from datetime import timedelta

from popindex import index as ix
from popindex.index import period_score, rank
from tests.redteam._real import END, START, kendall_tau
from tests.redteam._splitfloor import full_load, platform_share, split_noisy

_orig = ix._comovement


def _sim_level(cells):
    days = sorted(cells)
    res = {}
    for d in days:
        by = {s: ix._cell_percentiles(v) for s, v in cells[d].items() if v}
        people = sorted({p for v in by.values() for p in v})
        mean = {p: sum(by[s].get(p, 0.0) for s in by) / len(by) for p in people}
        res[d] = {s: {p: by[s].get(p, 0.0) - mean[p] for p in people} for s in by}
    out = {}
    one = timedelta(days=1)
    for d in days:
        acc = defaultdict(lambda: defaultdict(float))
        cnt = defaultdict(int)
        for k in range(ix._MEMORY):
            for s, r in res.get(d - k * one, {}).items():
                cnt[s] += 1
                for p, x in r.items():
                    acc[s][p] += x
        srcs = sorted(acc)
        out[d] = {}
        for i, a in enumerate(srcs):
            for b in srcs[i + 1:]:
                ps = sorted(set(acc[a]) & set(acc[b]))
                if len(ps) >= 3:
                    c = max(0.0, ix._corr([acc[a][p] / cnt[a] for p in ps], [acc[b][p] / cnt[b] for p in ps]))
                    out[d][a, b] = out[d][b, a] = c
    return out


def _patched(cells):
    mv, lv = _orig(cells), _sim_level(cells)
    return {d: {pair: max(mv.get(d, {}).get(pair, 0.0), v) for pair, v in lv.get(d, {}).items()} | {
        pair: max(v, lv.get(d, {}).get(pair, 0.0)) for pair, v in mv.get(d, {}).items()} for d in set(mv) | set(lv)}


def run(obs, base, src, k, sigma, walk=False):
    sp = split_noisy(obs, src, k, sigma, walk=walk) if k else obs
    after = rank(period_score(sp, START, END))
    tgt_gain = max(base.index(p) - after.index(p) for p in base)
    return platform_share(sp, src), kendall_tau(base, after), tgt_gain


if __name__ == "__main__":
    obs = full_load()
    base_v1 = rank(period_score(obs, START, END))
    ix._comovement = _patched
    base_d = rank(period_score(obs, START, END))
    print(f"honest data: tau(v1 baseline, defended baseline) = {kendall_tau(base_v1, base_d):.3f}")
    lv = _sim_level(ix._cell_totals(o for o in obs if o.date >= START - timedelta(days=ix._MEMORY - 1)))
    pairs = defaultdict(list)
    for d, m in lv.items():
        if START <= d <= END:
            for (a, b), v in m.items():
                if a < b:
                    pairs[a, b].append(v)
    print("honest pairs mean sim_level:", {f"{a}/{b}": round(sum(v) / len(v), 3) for (a, b), v in sorted(pairs.items())})
    for s in ["bluesky", "gdelt", "hackernews", "wikipedia"]:
        print(f"defended baseline share {s}: {platform_share(obs, s):.3f}")
    print("source\tk\tsigma\twalk\tshare\ttau_vs_defended_base\tmaxgain")
    for src, k, sigma, walk in [("wikipedia", 3, 0.5, 0), ("wikipedia", 5, 0.25, 0), ("wikipedia", 10, 0.25, 0),
                                ("bluesky", 10, 0.75, 0), ("gdelt", 10, 1.5, 0),
                                ("wikipedia", 10, 0.05, 1), ("wikipedia", 10, 0.1, 1), ("wikipedia", 10, 0.25, 1)]:
        sh, tau, g = run(obs, base_d, src, k, sigma, walk)
        print(f"{src}\t{k}\t{sigma}\t{walk}\t{sh:.3f}\t{tau:.3f}\t{g}", flush=True)
