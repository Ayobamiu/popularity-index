"""Located worlds for the v2 location contract (research/v2/W6-location.md §3).

* ``located`` — synthetic dense world (split/relabel/pump stress).
* ``located_real`` — committed Wikimedia DP ``wikipedia_geo`` snapshot
  (real recorded per-country counts for the universe; see
  ``data/snapshots/wikipedia_geo.meta.json``).
"""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from popindex.geo import geo_registry
from popindex.types_v2 import LocatedObservation

SOURCES = ["wiki_geo_syn", "press_geo_syn"]
COUNTRIES = ["FR", "DE", "IT", "US"]
START = date(2026, 1, 1)
DAYS = 30
END = START + timedelta(days=DAYS - 1)

# Committed wikipedia_geo window (data/snapshots/wikipedia_geo.meta.json).
REAL_START = date(2026, 9, 15)
REAL_END = date(2026, 9, 17)
REAL_COUNTRIES = ["FR", "DE", "IT", "US", "GB", "ES"]


def make_located(n_people: int = 40, seed: int = 11) -> list[LocatedObservation]:
    """Latent fame × country taste × platform noise → located observations."""
    rng = random.Random(seed)
    obs: list[LocatedObservation] = []
    for p in range(n_people):
        fame = rng.lognormvariate(0, 1.2)
        for c_i, country in enumerate(COUNTRIES):
            country_taste = rng.lognormvariate(0, 0.4) * (1.0 + 0.1 * c_i)
            for s_i, source in enumerate(SOURCES):
                units = 10 ** (s_i + 1)
                for d in range(DAYS):
                    value = fame * country_taste * units * rng.lognormvariate(0, 0.25)
                    obs.append(
                        LocatedObservation(
                            f"p{p:02d}",
                            source,
                            START + timedelta(days=d),
                            value,
                            country,
                        )
                    )
    return obs


def load_real_wikipedia_geo(
    start: date = REAL_START,
    end: date = REAL_END,
) -> list[LocatedObservation]:
    """Offline load of the committed Wikimedia DP per-country snapshot."""
    return geo_registry()["wikipedia_geo"].fetch(None, start, end)


@pytest.fixture
def located() -> list[LocatedObservation]:
    return make_located()


@pytest.fixture
def located_real() -> list[LocatedObservation]:
    obs = load_real_wikipedia_geo()
    assert obs, "wikipedia_geo snapshot must contain recorded rows"
    return obs
