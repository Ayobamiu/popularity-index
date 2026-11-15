"""Red team R2 re-test of the built W4 weights (redteam/round2/rt-retest-fixes.md).

Read-only instrumentation of the LIVE index (popindex.index, WEIGHTING = "w4"): nothing here changes
scoring. Attacks that need a fake platform to be *admitted* (a registry row with a declared kind and
operator) run under `admitted(...)`, which temporarily serves an extended copy of the committed kind
registry (data/v2/sources.toml) and plugin list. This models an attacker who got past the human
admission review, the only way W4 lets a new source carry weight.
"""

from __future__ import annotations

import math
import random
from contextlib import contextmanager
from dataclasses import replace

from popindex import kinds
from popindex.index import daily_scores, period_score, rank
from popindex.kinds import KindRegistry, SourceKind
from popindex.w4weights import _kind_weights, declarations

from tests.redteam import _real

START, END = _real.START, _real.END
TARGET_IDX = 105  # median of the 210 real people, as in the R2 Sybil swarm


@contextmanager
def admitted(rows: dict[str, tuple[str, str, str]], pin: tuple[str, ...] = ()):
    """Serve the committed registry plus fake rows {name: (kind, operator, measure)}; `pin` adds pinned kinds."""
    base = kinds.load_registry()
    srcs = dict(base.sources)
    for name, (kind, op, measure) in rows.items():
        srcs[name] = SourceKind(name=name, kind=kind, operator=op, measure=measure)
    reg = KindRegistry(path=base.path, taxonomy=base.taxonomy, pinned_kinds=base.pinned_kinds | set(pin), sources=srcs)
    plugins = kinds.plugin_source_names() | set(rows)
    old_load, old_plugins = kinds.load_registry, kinds.plugin_source_names
    kinds.load_registry = lambda path=None: reg
    kinds.plugin_source_names = lambda: plugins
    try:
        yield reg
    finally:
        kinds.load_registry, kinds.plugin_source_names = old_load, old_plugins


def fakes(obs, target, names, sigma=0.2, boost=1.0, seed=0):
    """One fake feed per name: honest consensus D(p, d) + fresh N(0, sigma) noise, target boosted to the top
    (the R2 Sybil swarm's strongest setting, tests/redteam/_sybil.py)."""
    honest = daily_scores(obs)
    rng = random.Random(seed)
    people = sorted(honest)
    days = sorted({d for v in honest.values() for d in v})
    tpl = obs[0]
    out = list(obs)
    for name in names:
        for d in days:
            for p in people:
                if d in honest[p]:
                    v = 100.0 + honest[p][d] + sigma * rng.gauss(0, 1) + (boost if p == target else 0.0)
                    out.append(replace(tpl, person_id=p, source=name, date=d, value=v))
    return out


def copy_of(obs, source, name, near=False, boost_target=None):
    """Copy `source` as `name`. near=True: not-quite-exact (the two lowest-valued people swap places
    each day, so the percentile vector differs by 2/(n+1) in two cells). boost_target: that person's
    copied value is multiplied by 1e6 (copy + pump)."""
    rows = [o for o in obs if o.source == source]
    out = list(obs)
    by_day: dict = {}
    for o in rows:
        by_day.setdefault(o.date, []).append(o)
    for d, os_ in by_day.items():
        vals = {o.person_id: o.value for o in os_}
        if near and len(vals) >= 2:
            lo = sorted(vals, key=lambda p: (vals[p], p))[:2]
            a, b = lo
            if vals[a] != vals[b]:
                vals[a], vals[b] = vals[b], vals[a]
            else:
                vals[a] = vals[a] + 0.5  # break a tie: still not an exact copy
        for o in os_:
            v = vals[o.person_id]
            if o.person_id == boost_target:
                v = v * 1e6 + 1e6
            out.append(replace(o, source=name, value=v))
    return out


def outcome(obs, target):
    """(0-based September rank of target, target period score)."""
    s = period_score(obs, START, END)
    return rank(s).index(target), s[target]


def shares(obs, day=None):
    """source -> live W4 weight share on one day (default: Sep 15), summing to 1."""
    from datetime import date as _d

    day = day or _d(2026, 9, 15)
    day_obs = [o for o in obs if o.date == day]
    tot: dict = {}
    for o in day_obs:
        tot.setdefault(o.source, {}).setdefault(o.person_id, 0.0)
        tot[o.source][o.person_id] += o.value
    people = sorted({p for v in tot.values() for p in v})
    from popindex.index import _cell_percentiles

    q = {}
    for s in sorted(tot):
        pct = _cell_percentiles(tot[s])
        q[s] = [pct.get(p, 0.0) for p in people]
    w = _kind_weights(q, declarations(set(q)))
    t = sum(w.values())
    return {s: x / t for s, x in w.items()}


def target():
    return _real.month_rank()[TARGET_IDX]


def close(a, b, tol=1e-12):
    return math.isclose(a, b, abs_tol=tol)
