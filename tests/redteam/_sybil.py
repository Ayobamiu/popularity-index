"""Round-2 Sybil swarm (R2 / A1): k fake sources that copy the honest consensus with independent noise,
each with a consistent boost for one target person. Shared by the search script
(scripts/redteam_sybil_search.py) and the regression test (tests/redteam/test_r2_sybil_swarm.py).

Attacker model (strongest realistic knowledge): the attacker sees the honest daily scores D(p, d) of
the published index (computed here from the honest observations) and fabricates, for fake source j,

    value(j, p, d) = D(p, d) + sigma * (alpha * u(j, p) + sqrt(1 - alpha^2) * e(j, p, d)) + boost * [p == target]

with u (persistent per person) and e (fresh per day) independent standard normals per source, and a
large constant offset so values stay positive. Only the order inside a cell matters, so `boost` is in
daily-score units (boost >= 1 puts the target on top of every fake cell). The fakes report every
person the honest sources report, on every day, so they earn the maximum possible corroboration.
"""

from __future__ import annotations

import math
import random
from dataclasses import replace
from functools import lru_cache

from popindex.index import daily_scores, period_score, rank

_OFFSET = 100.0


def swarm(obs, target, k, sigma, boost, alpha=0.0, seed=0):
    """Honest observations plus k fake sources ('sybil{j}') built as described in the module docstring."""
    honest = daily_scores(obs)
    template = obs[0]
    rng = random.Random(seed)
    people = sorted(honest)
    days = sorted({d for v in honest.values() for d in v})
    out = list(obs)
    beta = math.sqrt(max(0.0, 1.0 - alpha * alpha))
    for j in range(k):
        u = {p: rng.gauss(0, 1) for p in people}
        for d in days:
            for p in people:
                if d not in honest[p]:
                    continue
                v = _OFFSET + honest[p][d] + sigma * (alpha * u[p] + beta * rng.gauss(0, 1))
                if p == target:
                    v += boost
                out.append(replace(template, person_id=p, source=f"sybil{j}", date=d, value=v))
    return out


def outcome(obs, start, end, target, keep=lambda p: True):
    """(0-based rank of target among kept people, target's period score) for the given observations."""
    scores = period_score(obs, start, end)
    order = [p for p in rank(scores) if keep(p)]
    return order.index(target), scores[target]
