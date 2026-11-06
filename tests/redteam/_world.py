"""Shared synthetic world for red-team tests (reuses the frozen acceptance generator, unmodified)."""

from dataclasses import replace
from datetime import timedelta
from functools import lru_cache

from popindex.index import period_score, rank
from tests.acceptance.conftest import DAYS, END, SOURCES, START, kendall_tau, make_obs

__all__ = ["DAYS", "END", "SOURCES", "START", "kendall_tau", "make_obs", "base", "real_rank", "inject", "replace"]


@lru_cache(maxsize=1)
def _base():
    obs = make_obs()
    return obs, rank(period_score(obs, START, END))


def base():
    """(observations, baseline period ranking) of the 50-person, 4-platform, 59-day world."""
    obs, order = _base()
    return list(obs), list(order)


def real_rank(obs, person):
    """0-based period rank of `person` among the real people p00..p49 (fake accounts filtered out)."""
    order = [p for p in rank(period_score(obs, START, END)) if p.startswith("p")]
    return order.index(person)


def inject(template, person, source, day_index, value):
    return replace(template, person_id=person, source=source, date=START + timedelta(days=day_index), value=value)
