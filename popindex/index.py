"""Core scoring for the Popularity Index. Source-agnostic by construction; see METHOD.md.

Pipeline (each step is explained, with the attack it defeats, in METHOD.md "## Details"):

1. Cell totals: sum raw values per (source, day, person). Non-finite or negative values are dropped.
2. Cell percentiles: inside each (source, day) cell, rank people by value (ties share the
   average rank) and map rank r of n to r / (n + 1). Only the order inside a cell is used.
3. Duplicate sources: on a given day, sources whose percentile maps are identical (same people,
   same positions) are one measurement split into pieces; each of the k copies gets weight 1/k.
4. Daily score: the weighted mean of a person's percentiles over the sources they appear on that day.
5. Period score: the mean of the daily scores over every calendar day of the period, a day on which
   the person appears on no source counting as 0. Equivalently: sum of daily scores / number of days.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable

from popindex.types import Observation

# Percentiles are rounded to this many digits when testing whether two sources are duplicates,
# so that float noise from rescaling a source (e.g. value / 5) never breaks the match.
_DUP_DIGITS = 9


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


def _source_weights(percentiles: dict[str, dict[str, float]]) -> dict[str, float]:
    """Weight 1/k for each of k sources that produced exactly the same percentile map on this day."""
    groups: dict[tuple, list[str]] = defaultdict(list)
    for source, pct in percentiles.items():
        key = tuple(sorted((p, round(v, _DUP_DIGITS)) for p, v in pct.items()))
        groups[key].append(source)
    weights: dict[str, float] = {}
    for members in groups.values():
        for source in members:
            weights[source] = 1.0 / len(members)
    return weights


def _day_scores(by_source: dict[str, dict[str, float]]) -> dict[str, float]:
    """person -> daily score for one day, from source -> person -> raw total."""
    percentiles = {s: _cell_percentiles(vals) for s, vals in by_source.items() if vals}
    weights = _source_weights(percentiles)
    num: dict[str, float] = defaultdict(float)
    den: dict[str, float] = defaultdict(float)
    for source in sorted(percentiles):
        w = weights[source]
        for person, pct in percentiles[source].items():
            num[person] += w * pct
            den[person] += w
    return {p: num[p] / den[p] for p in num if den[p] > 0}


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
