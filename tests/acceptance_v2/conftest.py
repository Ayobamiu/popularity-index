"""Synthetic located world for the v2 location contract (research/v2/W6-location.md §3)."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from popindex.types_v2 import LocatedObservation

SOURCES = ["wiki_geo_syn", "press_geo_syn"]
COUNTRIES = ["FR", "DE", "IT", "US"]
START = date(2026, 1, 1)
DAYS = 30
END = START + timedelta(days=DAYS - 1)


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


@pytest.fixture
def located() -> list[LocatedObservation]:
    return make_located()
