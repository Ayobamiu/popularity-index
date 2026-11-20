"""R2 / A2 helpers: split a real platform into k pieces with heavy independent daily noise, tuned to sit
just under METHOD.md Step 3's 0.1 co-movement (move R^2) floor. Read-only use of popindex internals:
the index itself is never modified, only instrumented (per-source daily weights, pairwise move R^2)."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from datetime import timedelta

from popindex import index as ix

from tests.redteam._real import END, START, load, replace


def split_noisy(obs, source, k, sigma, alpha=0.0, seed=1, start=None, walk=False):
    """Report `source` as k pieces source_0..source_{k-1}. Piece j's value for person p on day d is
    v * exp(sigma * (alpha * u[j,p] + sqrt(1 - alpha^2) * e[j,p,d])), u persistent per person
    ("edition taste"), e fresh every day, all iid N(0, 1). sigma = 0 gives k exact copies.
    Days before `start` (if given) are reported unsplit, as the platform was before the attack.
    walk=True: the fresh part is a random walk instead (e[j,p,d] = e[j,p,d-1] + N(0, 1)), the
    counter-move against a time-averaging defense (moves stay independent, levels persist)."""
    rng = random.Random(seed)
    u: dict = {}
    b = math.sqrt(max(0.0, 1 - alpha * alpha))
    out, last = [], {}
    for o in sorted(obs, key=lambda o: o.date) if walk else obs:
        if o.source != source or (start is not None and o.date < start):
            out.append(o)
            continue
        for j in range(k):
            if (j, o.person_id) not in u:
                u[j, o.person_id] = rng.gauss(0, 1)
            e = rng.gauss(0, 1)
            if walk:
                e = last[j, o.person_id] = last.get((j, o.person_id), 0.0) + e
            z = alpha * u[j, o.person_id] + b * e
            out.append(replace(o, source=f"{source}_{j}", value=o.value * math.exp(sigma * z)))
    return out


def move_r2(obs, start=START, end=END):
    """(s, t) -> R^2 of the sources' daily percentile moves pooled over [start, end] (the statistic
    _comovement floors at 0.1, but pooled over the whole window instead of a trailing 30 days)."""
    cells = ix._cell_totals(o for o in obs if start - timedelta(days=1) <= o.date <= end)
    pct = {d: {s: ix._cell_percentiles(v) for s, v in by.items() if v} for d, by in cells.items()}
    acc = defaultdict(lambda: [0.0] * 6)
    one = timedelta(days=1)
    for d in sorted(pct):
        if d < start or d - one not in pct:
            continue
        prev, cur = pct[d - one], pct[d]
        mv = {s: {p: x - prev[s][p] for p, x in cur[s].items() if p in prev.get(s, {})} for s in cur}
        srcs = sorted(mv)
        for i, a in enumerate(srcs):
            for c in srcs[i + 1:]:
                for p in mv[a]:
                    if p in mv[c]:
                        x, y = mv[a][p], mv[c][p]
                        st = acc[a, c]
                        for n, val in enumerate((1, x, y, x * y, x * x, y * y)):
                            st[n] += val
    out = {}
    for pair, (n, sa, sb, sab, saa, sbb) in acc.items():
        va, vb = saa - sa * sa / n, sbb - sb * sb / n
        out[pair] = max(0.0, (sab - sa * sb / n) / math.sqrt(va * vb)) ** 2 if va > 0 and vb > 0 else 0.0
    return out


def daily_weights(obs, start=START, end=END):
    """day -> source -> normalised weight (sums to 1), the exact weights daily_scores uses."""
    window = [o for o in obs if start - timedelta(days=ix._MEMORY - 1) <= o.date <= end]
    cells = ix._cell_totals(window)
    prior = ix._comovement(cells)
    out = {}
    for d, by_source in sorted(cells.items()):
        if not start <= d <= end:
            continue
        people = sorted({p for v in by_source.values() for p in v})
        pos = {p: i for i, p in enumerate(people)}
        q, rep = {}, {}
        for s in sorted(by_source):
            if by_source[s]:
                pct = ix._cell_percentiles(by_source[s])
                q[s] = [pct.get(p, 0.0) for p in people]
                rep[s] = {pos[p] for p in pct}
        w = ix._source_weights(q, rep, prior.get(d))
        tot = sum(w.values())
        out[d] = {s: x / tot for s, x in w.items()}
    return out


def platform_share(obs, source, start=START, end=END):
    """Mean daily weight share of `source` plus all its pieces (source_*) over [start, end]."""
    dw = daily_weights(obs, start, end)
    return sum(sum(x for s, x in w.items() if s == source or s.startswith(source + "_")) for w in dw.values()) / len(dw)


def mean_sim_move(obs, source, k, start=START, end=END):
    """Mean over days and piece pairs of the sim_move prior the index actually applies."""
    window = [o for o in obs if start - timedelta(days=ix._MEMORY - 1) <= o.date <= end]
    prior = ix._comovement(ix._cell_totals(window))
    vals = [prior.get(d, {}).get((f"{source}_{i}", f"{source}_{j}"), 0.0)
            for d in prior if start <= d <= end for i in range(k) for j in range(i + 1, k)]
    return sum(vals) / len(vals) if vals else 0.0


def full_load():
    """September plus the 29 trailing days its first day's co-movement window needs."""
    return load(START - timedelta(days=ix._MEMORY - 1), END)
