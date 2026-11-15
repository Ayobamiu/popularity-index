"""Core scoring for the Popularity Index. Source-agnostic by construction; see METHOD.md.

Pipeline (each step is explained, with the attack it defeats, in METHOD.md "## Details"):

1. Cell totals: sum raw values per (source, day, person). Non-finite or negative values are dropped.
2. Cell percentiles: inside each (source, day) cell, rank people by value (ties share the
   average rank) and map rank r of n to r / (n + 1). Only the order inside a cell is used.
   W1 (decisions/w1-pool.md): an admitted source's cell holding reference-pool members ranks
   everyone against the pool only, so a person outside the pool moves nobody else.
3. Source weights (per day): w = agreement * vote share. Agreement = Spearman correlation (floored
   at 0) of the source with the other sources (its own copies excluded) over the people it shares
   with them, so sock puppets full of fake or inverted people get ~0. Vote share = GLS weights
   (C + lambda*I)^-1 1 over a similarity matrix C: same-day co-deviation from the consensus, or
   shared day-to-day moves over the trailing 30 days, so copies and splits share one vote.
4. Daily score: the weighted mean of a person's percentiles over all sources of the day; a source
   that does not report the person gives 0 (deleting yourself from a weak platform cannot help).
5. Period score: the mean of the daily scores over every calendar day of the period, a day on which
   the person appears on no source counting as 0. Equivalently: sum of daily scores / number of days
   (a day depends only on its own trailing 30 days of data, so it scores the same in any window).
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
# Ridge on the similarity matrix: k exact copies share k / (k + lambda) votes in total.
_LAMBDA = 0.05
# Share of daily moves (R^2) that independent platforms may have in common through shared events
# before it counts as redundancy. Measured max between the four real platforms: 0.084 (2025-01..2026-10).
_COMOVE_FLOOR = 0.1
# Trailing window (days) over which co-movement between sources is measured.
_MEMORY = 30
# Weighting rule. "w4" (live) = popindex/w4weights.py, owner decision decisions/w4-weights.md: equal
# share per populated pinned kind, split per operator, exact copies merged, people over actions, no
# agreement factor. YouGov 0.598 < 0.6 under it was accepted by the owner ("1 a", decisions/w4-yougov.md).
# Days with no registry-admitted source (synthetic test worlds) keep the v1 agreement/GLS rule.
WEIGHTING = "w4"
# W1 comparability C: admitted sources rank against the fixed reference pool in force on the day
# (decisions/w1-universe.md, decisions/w1-pool.md; helpers in popindex/universe/pool.py).
REFERENCE_POOL = True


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


def _source_weights(q: dict[str, list[float]], rep: dict[str, set[int]], prior: dict | None = None) -> dict[str, float]:
    """Weight per source on one day. q[s] scores every person of the day, listed in the same order
    (0 where s does not report them); rep[s] holds the positions of the people s reports.

    w_s = agreement_s * vote share_s, refined for a few rounds (the consensus depends on the weights):
    * agreement_s = max(0, Spearman corr of q_s with the weighted mean of the other sources), over the
      people s reports that some other source also reports (0 if fewer than 3). A sock puppet whose
      people exist nowhere else, or which orders shared people unlike everyone else, loses its say.
    * vote share_s = _votes over sim(s, t) = max(0, corr of residuals) over the people both report,
      residual = q - consensus (sim = 1 for exact copies), floored by the 30-day co-movement prior. A platform
      split into noisy sub-sources deviates from the consensus in lockstep, so its pieces share about
      one vote; independent platforms' residuals don't co-move, since common fame is in the consensus.
    Agreement is settled before residuals are compared (start: only exact copies are redundant), so
    an outlier's pattern is discounted before it can make honest sources look alike."""
    srcs = sorted(q)
    n = len(q[srcs[0]])
    cover = {s: sorted(i for i in rep[s] if any(i in rep[t] for t in srcs if t != s)) for s in srcs}
    both = {(s, t): sorted(rep[s] & rep[t]) for s in srcs for t in srcs if s != t}
    prior = prior or {}
    sim = {(s, t): max(float(_close(q[s], q[t])), prior.get((s, t), 0.0)) for (s, t) in both}
    w = {s: 1.0 for s in srcs}
    for _ in range(_ROUNDS):
        same = _votes(srcs, sim)
        agree = {s: float(len(srcs) == 1) for s in srcs}
        for s in srcs:
            v = {t: w[t] * (1.0 - sim[s, t]) for t in srcs if t != s}  # s's own copies can't vouch for s
            rest = sum(v.values())
            if rest > _EPS and len(cover[s]) >= 3:
                other = [sum(v[t] * q[t][i] for t in v) / rest for i in cover[s]]
                agree[s] = max(0.0, _corr(_ranks([q[s][i] for i in cover[s]]), _ranks(other)))
        if sum(agree.values()) <= _EPS:  # no source is corroborated by any other: one vote each
            agree = {s: 1.0 for s in srcs}
        w = {s: agree[s] * same[s] for s in srcs}
        tot = sum(w.values())
        cons = [sum(w[s] * q[s][i] for s in srcs) / tot for i in range(n)]
        for (s, t), idx in both.items():
            if s < t and not sim[s, t] == 1.0 and len(idx) >= 3:
                c = max(0.0, _corr([q[s][i] - cons[i] for i in idx], [q[t][i] - cons[i] for i in idx]))
                sim[s, t] = sim[t, s] = max(c, prior.get((s, t), 0.0))
    same = _votes(srcs, sim)
    return {s: agree[s] * same[s] for s in srcs}


def _votes(srcs: list[str], sim: dict) -> dict[str, float]:
    """Share of a vote per source, GLS-style: exact copies (sim = 1) are first merged into one group,
    then each group gets x = (C + lambda*I)^-1 1 floored at 0 (C = similarity matrix, 1 on the
    diagonal) and splits it equally among its members. A group with mutual similarity rho gets
    k / (1 + (k-1) rho) votes in total, and resembling a group of k copies costs no more than
    resembling one source (a plain 1 + sum of sims would count it k times)."""
    reps: list[str] = []
    group: dict[str, str] = {}
    for s in srcs:
        group[s] = next((r for r in reps if sim[s, r] == 1.0), s)
        if group[s] == s:
            reps.append(s)
    k = len(reps)
    a = [[(1.0 + _LAMBDA if i == j else sim[reps[i], reps[j]]) for j in range(k)] + [1.0] for i in range(k)]
    for c in range(k):  # Gauss-Jordan elimination with partial pivoting
        piv = max(range(c, k), key=lambda r: abs(a[r][c]))
        a[c], a[piv] = a[piv], a[c]
        if abs(a[c][c]) > _EPS:
            for r in range(k):
                if r != c:
                    f = a[r][c] / a[c][c]
                    a[r] = [x - f * y for x, y in zip(a[r], a[c])]
    x = {r: max(0.0, a[i][k] / a[i][i]) if abs(a[i][i]) > _EPS else 0.0 for i, r in enumerate(reps)}
    size = {r: sum(group[s] == r for s in srcs) for r in reps}
    return {s: x[group[s]] / size[group[s]] for s in srcs}


def _ranks(xs: list[float]) -> list[float]:
    """Percentile ranks (ties averaged), so agreement is a Spearman correlation: one wildly pumped
    person shifts it by at most one place's worth instead of dominating it."""
    pct = _cell_percentiles(dict(enumerate(xs)))
    return [pct[i] for i in range(len(xs))]


def _close(a: list[float], b: list[float]) -> bool:
    return all(abs(x - y) < 1e-9 for x, y in zip(a, b))


def _comovement(cells: dict) -> dict[date, dict[tuple[str, str], float]]:
    """day d -> (s, t) -> how much of their daily moves two sources share over the trailing
    _MEMORY days [d - _MEMORY + 1, d], used as a floor on their similarity on day d.

    A move is a person's day-over-day change in percentile on a source. Pieces of one split platform
    (per-language editions, regional shards, copies with noise) inherit the same daily ups and downs
    even when their levels differ person by person; independent platforms share few moves (only big
    events). Similarity = R^2 of the moves above _COMOVE_FLOOR, rescaled to [0, 1]. A day depends only
    on its trailing window, so a day's score never depends on which period it is queried in."""
    pct = {d: {s: _cell_percentiles(v) for s, v in by.items() if v} for d, by in cells.items()}
    days = sorted(pct)
    srcs = sorted({s for by in pct.values() for s in by})
    one = timedelta(days=1)
    sums: dict[date, dict[tuple[str, str], list[float]]] = {}
    for d in days:  # per-day sufficient statistics n, sum a, sum b, sum ab, sum aa, sum bb
        prev, cur, st = pct.get(d - one, {}), pct[d], {}
        mv = {s: {p: x - prev[s][p] for p, x in cur[s].items() if p in prev[s]} for s in cur if s in prev}
        for a_i, a in enumerate(srcs):
            for b in srcs[a_i + 1:]:
                if a in mv and b in mv:
                    xy = [(mv[a][p], mv[b][p]) for p in mv[a] if p in mv[b]]
                    st[a, b] = [len(xy), sum(x for x, _ in xy), sum(y for _, y in xy), sum(x * y for x, y in xy),
                                sum(x * x for x, _ in xy), sum(y * y for _, y in xy)]
        sums[d] = st
    out: dict[date, dict[tuple[str, str], float]] = {}
    for d in days:
        acc: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0] * 6)
        for k in range(_MEMORY):
            for pair, v in sums.get(d - k * one, {}).items():
                acc[pair] = [x + y for x, y in zip(acc[pair], v)]
        out[d] = {}
        for (a, b), (n, sa, sb, sab, saa, sbb) in acc.items():
            va, vb = saa - sa * sa / n if n else 0.0, sbb - sb * sb / n if n else 0.0
            if n >= 10 and va > _EPS and vb > _EPS:
                r2 = max(0.0, (sab - sa * sb / n) / math.sqrt(va * vb)) ** 2
                out[d][a, b] = out[d][b, a] = max(0.0, (r2 - _COMOVE_FLOOR) / (1.0 - _COMOVE_FLOOR))
    return out


def _day_scores(
    by_source: dict[str, dict[str, float]],
    prior: dict | None = None,
    decl: dict | None = None,
    ref: frozenset[str] | None = None,
) -> dict[str, float]:
    """person -> daily score for one day, from source -> person -> raw total.

    Each source ranks the people it reports (r / (n + 1)); a person it does not report scores 0 there,
    so deleting yourself from a weak platform can never raise your score. With a reference pool
    ``ref``, an admitted source's cell holding a pool member ranks against the pool. Daily score =
    weighted mean over every source of the day, with the weights of _source_weights."""
    people = sorted({p for vals in by_source.values() for p in vals})
    pos = {p: i for i, p in enumerate(people)}
    q: dict[str, list[float]] = {}
    rep: dict[str, set[int]] = {}
    for s in sorted(by_source):
        if by_source[s]:
            vals = by_source[s]
            if ref and decl and decl.get(s) and any(p in ref for p in vals):
                from popindex.universe.pool import pool_percentiles

                pct = pool_percentiles(vals, ref)
            else:
                pct = _cell_percentiles(vals)
            q[s] = [pct.get(p, 0.0) for p in people]
            rep[s] = {pos[p] for p in pct}
    if not q:
        return {}
    if decl and any(decl.get(s) for s in q):
        from popindex.w4weights import _kind_weights, collapse_operator_percentiles

        # One rank signal per operator (trimmed mean, n // 3 cut per end); live one-source operators unchanged.
        q = collapse_operator_percentiles(q, decl)
        w = _kind_weights(q, decl)
        if sum(w.values()) <= _EPS:
            return {}
    else:
        w = _source_weights(q, rep, prior)
    tot = sum(w.values())
    return {p: sum(w[s] * q[s][i] for s in q) / tot for i, p in enumerate(people)}


def daily_scores(observations: Iterable[Observation]) -> dict[str, dict[date, float]]:
    """person_id -> {date: daily score in (0, 1)} for every day the person appears on at least one source.

    Before scoring, production sources (live plugins or kind-registry rows) must
    pass the W4 kind gate: registered and pinned-active. Synthetic harness
    source names are unchanged. Weight formulas below are untouched.
    """
    # Materialize once so the kind gate and scoring see the same observations.
    obs_list = list(observations)
    from popindex.kinds import refuse_unscorable_sources

    refuse_unscorable_sources({o.source for o in obs_list})
    decl = None
    if WEIGHTING == "w4":
        from popindex.w4weights import declarations

        decl = declarations({o.source for o in obs_list})
    out: dict[str, dict[date, float]] = defaultdict(dict)
    cells = _cell_totals(obs_list)
    prior = _comovement({d: by for d, by in cells.items() if not decl or not any(decl.get(s) for s in by)})
    pools: dict = {}
    if REFERENCE_POOL and decl and any(decl.values()):
        from popindex.universe.pool import scoring_versions, version_for_day

        pools = scoring_versions()
    for day, by_source in sorted(cells.items()):
        ref = version_for_day(pools, day) if pools else None
        for person, score in _day_scores(by_source, prior.get(day), decl, ref).items():
            out[person][day] = score
    return dict(out)


def period_score(observations: Iterable[Observation], start: date, end: date) -> dict[str, float]:
    """person_id -> mean daily score over every calendar day in [start, end] (absent days count 0).

    Defined directly from daily_scores, so "score the month" and "add up the month's days" are the
    same computation and can never disagree (a day's score uses only its own trailing _MEMORY days of
    data, which are passed along). Everyone observed inside the window is returned."""
    if end < start:
        return {}
    window = [o for o in observations if start - timedelta(days=_MEMORY - 1) <= o.date <= end]
    n_days = (end - start).days + 1
    daily = daily_scores(window)
    inside = {p: [v for d, v in days.items() if start <= d <= end] for p, days in daily.items()}
    return {p: sum(v) / n_days for p, v in inside.items() if v}


# Length of each window in option-B month_change (decisions/redteam-fixes.md).
MONTH_DAYS = 30


def month_change_windows(end: date) -> tuple[date, date, date, date]:
    """(recent_start, recent_end, prev_start, prev_end) for option-B ``month_change``.

    recent = [end − 29 … end], previous = [end − 59 … end − 30].
    """
    recent_end = end
    recent_start = end - timedelta(days=MONTH_DAYS - 1)
    prev_end = end - timedelta(days=MONTH_DAYS)
    prev_start = prev_end - timedelta(days=MONTH_DAYS - 1)
    return recent_start, recent_end, prev_start, prev_end


def month_changes(observations: Iterable[Observation], end: date) -> dict[str, float]:
    """person_id -> ``period_score(D−29…D) − period_score(D−59…D−30)`` (option B).

    Shared by the CLI rank path, the daily updater's ``latest.json``, and research
    queries. Absent people in either window count as 0 on that side.
    """
    recent_start, recent_end, prev_start, prev_end = month_change_windows(end)
    obs = list(observations)
    recent = period_score(obs, recent_start, recent_end)
    previous = period_score(obs, prev_start, prev_end)
    return {p: recent.get(p, 0.0) - previous.get(p, 0.0) for p in set(recent) | set(previous)}


def rank(scores: dict[str, float]) -> list[str]:
    """Most popular first; ties (and NaN, treated as lowest) broken by person_id ascending."""

    def key(p: str) -> tuple[float, str]:
        s = scores[p]
        return (-s if s == s else math.inf, p)

    return sorted(scores, key=key)


def dates_between(start: date, end: date) -> list[date]:
    """Every calendar day from start to end inclusive (helper for callers building trends)."""
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]
