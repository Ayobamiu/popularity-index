"""Attack (d) MISSING-DATA EXPLOITATION: delete yourself from the platforms where you are weak.

Before the fix a person's daily score averaged only the platforms they appear on, so dropping weak
platforms raised it: e.g. #25 -> #17 by keeping only their best platform, #5 -> #2 by dropping their
worst one. Bound: having no presence on a platform is the least attention there is (it now scores 0
on that platform), so deleting yourself can never raise your period score, for anyone.
"""

import pytest

from popindex.index import period_score

from ._world import END, SOURCES, START, base


def _platform_scores(obs, person):
    return {s: period_score([o for o in obs if o.source == s], START, END)[person] for s in SOURCES}


@pytest.mark.parametrize("pos", [5, 15, 25, 35])
def test_deleting_weak_platforms_never_helps(pos):
    obs, order = base()
    target = order[pos]
    before = period_score(obs, START, END)[target]
    q = _platform_scores(obs, target)
    best, worst = max(q, key=q.get), min(q, key=q.get)
    only_best = [o for o in obs if not (o.person_id == target and o.source != best)]
    drop_worst = [o for o in obs if not (o.person_id == target and o.source == worst)]
    assert period_score(only_best, START, END)[target] <= before
    assert period_score(drop_worst, START, END)[target] <= before


def test_deleted_person_is_still_scored():
    obs, order = base()
    gone = [o for o in obs if not (o.person_id == order[0] and o.source != "alpha")]
    s = period_score(gone, START, END)[order[0]]
    assert s == s and s > 0
