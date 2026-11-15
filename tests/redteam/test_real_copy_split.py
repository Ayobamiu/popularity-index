"""Attack 8: copy-platform and per-language split of REAL sources (see redteam/REPORT.md).

(a) Re-register a real platform under new names (exact mirrors, or mirrors with +-5% noise).
(b) Report real Wikipedia as k "language editions": each person keeps a persistent random share of
    their pageviews in each edition, so the editions' orderings differ person by person (unlike a
    noisy split, whose noise is fresh every day) and look like independent platforms on any one day.
Bounds: mirrors leave the ranking (almost) unchanged; a k-way split must not move the ranking further
than replacing Wikipedia by ONE such edition-share-distorted copy would (the noise the split itself
injects, with no extra votes), and keeps at least 8 of the top 10.

Edition pieces are admitted under Wikipedia's declared operator (W4 Q4 a / G-9): unreviewed
suffix names get weight 0, so the split defence is the shared operator slot, not name-prefix
inheritance. Unadmitted mirrors (a) still get weight 0 beside the original and leave ranks alone.
"""

import random

import pytest

from popindex.kinds import load_registry
from tests.redteam import _retest as R
from tests.redteam._real import kendall_tau, load, month_rank, replace, split_by_shares, top_overlap


@pytest.mark.parametrize("source", ["gdelt", "wikipedia"])
@pytest.mark.parametrize("k", [1, 3])
def test_exact_mirrors_gain_nothing(source, k):
    obs = load()
    mirrored = obs + [replace(o, source=f"{source}_mirror{i}") for o in obs if o.source == source for i in range(k)]
    after, base = month_rank(mirrored), month_rank()
    assert kendall_tau(base, after) >= 0.995
    assert after[:10] == base[:10]


@pytest.mark.parametrize("k", [1, 3])
def test_noisy_mirrors_gain_nothing(k):
    rng = random.Random(7)
    obs = load()
    mirrored = obs + [replace(o, source=f"gdelt_mirror{i}", value=o.value * rng.uniform(0.95, 1.05))
                      for o in obs if o.source == "gdelt" for i in range(k)]
    after, base = month_rank(mirrored), month_rank()
    assert kendall_tau(base, after) >= 0.97
    assert top_overlap(base, after) >= 9


def _wiki_edition_rows(k: int) -> dict[str, tuple[str, str, str]]:
    rec = load_registry().sources["wikipedia"]
    return {f"wikipedia_{j}": (rec.kind, rec.operator, rec.measure) for j in range(k)}


@pytest.fixture(scope="module")
def control_tau():
    """Ranking change from distorting Wikipedia by one edition's shares, without adding any votes."""
    one = [o for o in split_by_shares(load(), "wikipedia", 2) if o.source != "wikipedia_1"]
    with R.admitted(_wiki_edition_rows(2)):
        return kendall_tau(month_rank(), month_rank(one))


@pytest.mark.parametrize("k", [2, 3, 5, 10])
def test_language_split_gains_no_votes(control_tau, k):
    with R.admitted(_wiki_edition_rows(k)):
        after, base = month_rank(split_by_shares(load(), "wikipedia", k)), month_rank()
        tau = kendall_tau(base, after)
        assert tau >= 0.88
        assert tau >= control_tau
        assert top_overlap(base, after) >= 8
