"""Real committed data for red-team tests: every registered source, offline (popindex.sources.registry())."""

from dataclasses import replace
from datetime import date, timedelta
from functools import lru_cache
import random

from popindex.index import daily_scores, period_score, rank
from popindex.sources import registry
from tests.acceptance.conftest import kendall_tau

__all__ = ["START", "END", "PREV", "load", "month_rank", "kendall_tau", "replace", "split_by_shares", "top_overlap",
           "daily_scores", "timedelta", "date"]

# One full month of committed data (all four platforms are complete here), plus the month before it
# for 30-day trends.
START, END = date(2026, 9, 1), date(2026, 9, 30)
PREV = date(2026, 8, 1)


@lru_cache(maxsize=2)
def _load(start, end):
    return tuple(o for name, s in sorted(registry().items()) for o in s.fetch(None, start, end))


def load(start=START, end=END):
    return list(_load(start, end))


@lru_cache(maxsize=1)
def _base_rank():
    return tuple(rank(period_score(load(), START, END)))


def month_rank(obs=None):
    """Full September ranking (most popular first); baseline when obs is None."""
    if obs is None:
        return list(_base_rank())
    return rank(period_score(obs, START, END))


def top_overlap(a, b, n=10):
    return len(set(a[:n]) & set(b[:n]))


def split_by_shares(obs, source, k, seed=1):
    """Report `source` as k sub-sources (like per-language editions): each person has a persistent,
    random share of their attention in each piece (exponential weights, normalised to sum 1)."""
    rng = random.Random(seed)
    shares, out = {}, []
    for o in obs:
        if o.source != source:
            out.append(o)
            continue
        if o.person_id not in shares:
            w = [rng.expovariate(1.0) for _ in range(k)]
            shares[o.person_id] = [x / sum(w) for x in w]
        out.extend(replace(o, source=f"{source}_{i}", value=o.value * x) for i, x in enumerate(shares[o.person_id]))
    return out
