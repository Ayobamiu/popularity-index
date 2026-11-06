"""Frozen contract (tag contract-v1). Synthetic world shared by the acceptance tests."""

import random
from datetime import date, timedelta

import pytest

from popindex.types import Observation

SOURCES = ["alpha", "beta", "gamma", "delta"]
START = date(2026, 1, 1)
DAYS = 59  # Jan 1 .. Feb 28
END = START + timedelta(days=DAYS - 1)


def make_obs(n_people: int = 50, seed: int = 7) -> list[Observation]:
    """Each person has a latent fame; each platform sees it through its own units, taste and noise."""
    rng = random.Random(seed)
    obs = []
    for p in range(n_people):
        fame = rng.lognormvariate(0, 1.5)
        for i, s in enumerate(SOURCES):
            units = 10 ** (i + 1)  # platforms report on wildly different scales
            affinity = rng.lognormvariate(0, 0.3)
            for d in range(DAYS):
                obs.append(
                    Observation(f"p{p:02d}", s, START + timedelta(days=d), fame * affinity * units * rng.lognormvariate(0, 0.2))
                )
    return obs


def kendall_tau(a: list[str], b: list[str]) -> float:
    pos = {x: i for i, x in enumerate(b)}
    items = [x for x in a if x in pos]
    n = len(items)
    concordant = discordant = 0
    for i in range(n):
        for j in range(i + 1, n):
            if pos[items[i]] < pos[items[j]]:
                concordant += 1
            else:
                discordant += 1
    return (concordant - discordant) / max(1, concordant + discordant)


@pytest.fixture
def obs() -> list[Observation]:
    return make_obs()
