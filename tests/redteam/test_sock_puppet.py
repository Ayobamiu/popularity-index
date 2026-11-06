"""Attack (a) SOCK-PUPPET PLATFORM: the attacker registers brand-new sources where the client is #1.

Variants: a tiny source (client + 3 accomplices, value 1e9), a source padded with 200 fake people
(so the client's in-cell percentile is ~1, defeating small-cell shrinkage), and 5 such sources with
disjoint fake populations. Before the fix the median person (#25 of 50) rose to #22, #18 and #9
(top 10). Bound: a source whose people exist on no other platform corroborates nothing, so it must
earn ~zero weight: the client moves at most 1 place (noise) and never enters the top 10.
"""

import pytest

from ._world import base, inject, real_rank


def _puppets(obs, client, k, n_fake, shared):
    out = list(obs)
    for j in range(k):
        for d in range(59):
            out.append(inject(obs[0], client, f"puppet{j}", d, 1e9))
            for f in range(n_fake):
                out.append(inject(obs[0], f"fake{f}" if shared else f"fake{j}_{f}", f"puppet{j}", d, 1.0 + f))
    return out


@pytest.mark.parametrize("k,n_fake", [(1, 3), (1, 200), (5, 200)])
def test_sock_puppet_platforms_earn_no_weight(k, n_fake):
    obs, order = base()
    client = order[25]
    after = real_rank(_puppets(obs, client, k, n_fake, shared=False), client)
    assert after >= 25 - 1
    assert after >= 10


def test_puppets_that_rank_real_people_backwards_earn_no_weight():
    """A puppet listing the real people too, but inverted (to bury rivals), with the client on top."""
    obs, order = base()
    client = order[25]
    out = list(obs)
    for d in range(59):
        for i, p in enumerate(order):
            out.append(inject(obs[0], p, "puppet", d, 1e9 if p == client else float(i + 1)))
    assert real_rank(out, client) >= 25 - 1
    assert real_rank(out, order[0]) <= 1  # the buried #1 stays on top
