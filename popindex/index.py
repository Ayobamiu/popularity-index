"""Core scoring for the Popularity Index. Source-agnostic by construction; see METHOD.md.

Pipeline (each step is explained, with the attack it defeats, in METHOD.md "## Details"):

1. Cell totals: sum raw values per (source, day, person). Non-finite or negative values are dropped.
2. Cell percentiles: inside each (source, day) cell, rank people by value (ties share the
   average rank) and map rank r of n to r / (n + 1). Only the order inside a cell is used.
3. Source weights (per day): w = agreement / redundancy. Agreement = Spearman correlation (floored
   at 0) of the source with the other sources over the people it shares with them, so sock puppets
   full of fake or inverted people get ~0. Redundancy = 1 + sum of positive correlations between its
   and other sources' deviations from the consensus, so exact copies and noisy splits share one vote.
4. Daily score: the weighted mean of a person's percentiles over all sources of the day; a source
   that does not report the person gives 0 (deleting yourself from a weak platform cannot help).
5. Period score: the mean of the daily scores over every calendar day of the period, a day on which
   the person appears on no source counting as 0. Equivalently: sum of daily scores / number of days.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable

from popindex.types import Observation

# Rounds of source-weight refinement (each source is compared with a consensus built from the weights).
_ROUNDS = 4
_EPS = 1e-12


def _cell_totals(observations: Iterable[Observation]) -> dict[date, dict[str, dict[str, float]]]:
    """day -> source -> person -> total raw value (only finite, non-negative values)."""
    cells: dict[date, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    for o in observations:
        v = float(o.value)
        if not math.isfinite(v) or v < 0:
            continue
        cells[o.date][o.source][o.person_id] += v
    return cells


def _cell_percentiles(values: dict[str, float]) -> dict[str, float]:
    """Fair rank percentile inside one cell: average rank r (1 = least attention) of n people -> r / (n + 1).

    The result is always strictly between 0 and 1, does not depend on the source's units, and is
    pulled towards 1/2 when n is small (a lone person gets exactly 1/2)."""
    n = len(values)
    order = sorted(values, key=lambda p: (values[p], p))
    out: dict[str, float] = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg_rank = (i + j) / 2 + 1  # 1-based average rank of the tie block
        for k in range(i, j + 1):
            out[order[k]] = avg_rank / (n + 1)
        i = j + 1
    return out


def _corr(a: list[float], b: list[float]) -> float:
    """Pearson correlation; 0 when either side is constant (no evidence either way)."""
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    saa = sum((x - ma) ** 2 for x in a)
    sbb = sum((y - mb) ** 2 for y in b)
    return sab / math.sqrt(saa * sbb) if saa > _EPS and sbb > _EPS else 0.0


def _source_weights(q: dict[str, list[float]], rep: dict[str, set[int]]) -> dict[str, float]:
    """Weight per source on one day. q[s] scores every person of the day, listed in the same order
    (0 where s does not report them); rep[s] holds the positions of the people s reports.

    w_s = agreement_s / redundancy_s, refined for a few rounds (the consensus depends on the weights):
    * agreement_s = max(0, Spearman corr of q_s with the weighted mean of the other sources), over the
      people s reports that some other source also reports (0 if fewer than 3). A sock puppet whose
      people exist nowhere else, or which orders shared people unlike everyone else, loses its say.
    * redundancy_s = 1 + sum over other sources t of sim(s, t), where sim = max(0, corr of residuals)
      over the people both report, residual = q - consensus (sim = 1 for exact copies). A platform
      split into noisy sub-sources deviates from the consensus in lockstep, so its pieces share about
      one vote; independent platforms' residuals don't co-move, since common fame is in the consensus.
    Agreement is settled before residuals are compared (start: only exact copies are redundant), so
    an outlier's pattern is discounted before it can make honest sources look alike."""
    srcs = sorted(q)
    n = len(q[srcs[0]])
    cover = {s: sorted(i for i in rep[s] if any(i in rep[t] for t in srcs if t != s)) for s in srcs}
    both = {(s, t): sorted(rep[s] & rep[t]) for s in srcs for t in srcs if s != t}
    sim = {(s, t): float(_close(q[s], q[t])) for (s, t) in both}
    w = {s: 1.0 for s in srcs}
    for _ in range(_ROUNDS):
        same = {s: 1.0 + sum(sim[s, t] for t in srcs if t != s) for s in srcs}
        agree = {s: float(len(srcs) == 1) for s in srcs}
        for s in srcs:
            rest = sum(w[t] for t in srcs if t != s)
            if rest > _EPS and len(cover[s]) >= 3:
                other = [sum(w[t] * q[t][i] for t in srcs if t != s) / rest for i in cover[s]]
                agree[s] = max(0.0, _corr(_ranks([q[s][i] for i in cover[s]]), _ranks(other)))
        if sum(agree.values()) <= _EPS:  # no source is corroborated by any other: one vote each
            agree = {s: 1.0 for s in srcs}
        w = {s: agree[s] / same[s] for s in srcs}
        tot = sum(w.values())
        cons = [sum(w[s] * q[s][i] for s in srcs) / tot for i in range(n)]
        for (s, t), idx in both.items():
            if s < t and not sim[s, t] == 1.0 and len(idx) >= 3:
                c = max(0.0, _corr([q[s][i] - cons[i] for i in idx], [q[t][i] - cons[i] for i in idx]))
                sim[s, t] = sim[t, s] = c
    same = {s: 1.0 + sum(sim[s, t] for t in srcs if t != s) for s in srcs}
    return {s: agree[s] / same[s] for s in srcs}


def _ranks(xs: list[float]) -> list[float]:
    """Percentile ranks (ties averaged), so agreement is a Spearman correlation: one wildly pumped
    person shifts it by at most one place's worth instead of dominating it."""
    pct = _cell_percentiles(dict(enumerate(xs)))
    return [pct[i] for i in range(len(xs))]


def _close(a: list[float], b: list[float]) -> bool:
    return all(abs(x - y) < 1e-9 for x, y in zip(a, b))


def _day_scores(by_source: dict[str, dict[str, float]]) -> dict[str, float]:
    """person -> daily score for one day, from source -> person -> raw total.

    Each source ranks the people it reports (r / (n + 1)); a person it does not report scores 0 there,
    so deleting yourself from a weak platform can never raise your score. Daily score = weighted mean
    over every source of the day, with the weights of _source_weights."""
    people = sorted({p for vals in by_source.values() for p in vals})
    pos = {p: i for i, p in enumerate(people)}
    q: dict[str, list[float]] = {}
    rep: dict[str, set[int]] = {}
    for s in sorted(by_source):
        if by_source[s]:
            pct = _cell_percentiles(by_source[s])
            q[s] = [pct.get(p, 0.0) for p in people]
            rep[s] = {pos[p] for p in pct}
    if not q:
        return {}
    w = _source_weights(q, rep)
    tot = sum(w.values())
    return {p: sum(w[s] * q[s][i] for s in q) / tot for i, p in enumerate(people)}


def daily_scores(observations: Iterable[Observation]) -> dict[str, dict[date, float]]:
    """person_id -> {date: daily score in (0, 1)} for every day the person appears on at least one source."""
    out: dict[str, dict[date, float]] = defaultdict(dict)
    for day, by_source in sorted(_cell_totals(observations).items()):
        for person, score in _day_scores(by_source).items():
            out[person][day] = score
    return dict(out)


def period_score(observations: Iterable[Observation], start: date, end: date) -> dict[str, float]:
    """person_id -> mean daily score over every calendar day in [start, end] (absent days count 0).

    Defined directly from daily_scores, so "score the month" and "add up the month's days" are the
    same computation and can never disagree. Everyone observed inside the window is returned."""
    if end < start:
        return {}
    window = [o for o in observations if start <= o.date <= end]
    n_days = (end - start).days + 1
    return {p: sum(days.values()) / n_days for p, days in daily_scores(window).items()}


def rank(scores: dict[str, float]) -> list[str]:
    """Most popular first; ties (and NaN, treated as lowest) broken by person_id ascending."""

    def key(p: str) -> tuple[float, str]:
        s = scores[p]
        return (-s if s == s else math.inf, p)

    return sorted(scores, key=key)


def dates_between(start: date, end: date) -> list[date]:
    """Every calendar day from start to end inclusive (helper for callers building trends)."""
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]
