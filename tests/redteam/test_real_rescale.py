"""Attack 6: unit change / currency-style rescale of a REAL source (see redteam/REPORT.md).

A platform changes its reporting unit (views -> thousands of views, counts -> "engagement points"),
or an operator applies any order-preserving transform (sqrt, log, affine) to inflate its numbers.
On the real committed data, the ranking and every score must be exactly unchanged."""

import math

import pytest

from popindex.index import period_score
from tests.redteam._real import END, START, load, month_rank, replace

TRANSFORMS = {
    "wikipedia_per_thousand": ("wikipedia", lambda v: v / 1000.0),
    "wikipedia_times_1e6": ("wikipedia", lambda v: v * 1e6),
    "gdelt_affine": ("gdelt", lambda v: 1000.0 * v + 7.0),
    "bluesky_sqrt": ("bluesky", math.sqrt),
    "hackernews_log1p": ("hackernews", math.log1p),
}


@pytest.mark.parametrize("name", sorted(TRANSFORMS))
def test_monotone_rescale_of_a_real_source_changes_nothing(name):
    source, f = TRANSFORMS[name]
    obs = load()
    moved = [replace(o, value=f(o.value)) if o.source == source else o for o in obs]
    base, after = period_score(obs, START, END), period_score(moved, START, END)
    assert month_rank(moved) == month_rank()
    assert after.keys() == base.keys()
    assert max(abs(after[p] - base[p]) for p in base) < 1e-12
