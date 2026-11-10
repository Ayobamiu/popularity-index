"""W4 scoring weights (decisions/w4-weights.md, decisions/w4-single-operator-kind.md).

Live: popindex.index.WEIGHTING = "w4" (YouGov 0.598 < 0.6 accepted by the owner, "1 a",
decisions/w4-yougov.md).

Equal share per populated pinned kind (Q3 B), split equally per declared operator with exact copies
merged first (Q4 a), counts of people over counts of actions inside an operator (Q5 a), and no
agreement factor, co-movement floor or GLS redundancy (Q6). Weights never look at the data except to
detect exact copies, so a fake source can only ever share its operator's (or its copy's) slot.
"""

from __future__ import annotations

from collections import defaultdict


def _close(a: list[float], b: list[float]) -> bool:
    return all(abs(x - y) < 1e-9 for x, y in zip(a, b))


# W4 (decisions/w4-weights.md + decisions/w4-single-operator-kind.md): a kind reported by only one
# independent operator gets this fraction of a full kind share until a second operator is admitted.
_LONE_OPERATOR_SHARE = 0.5


def _declared(source: str, reg) -> tuple[str, str, str] | None:
    """(kind, operator, measure) of a source from the kind registry, or None if it was never admitted.

    A name "<registered>_<suffix>" (a route, edition or mirror of an admitted platform, as test
    harnesses build them) belongs to that platform's kind and operator: it claims nothing new."""
    rec = reg.get(source)
    if rec is None:
        base = max((r for r in reg.sources if source.startswith(r + "_")), key=len, default=None)
        rec = reg.get(base) if base else None
    return (rec.kind, rec.operator, rec.measure) if rec is not None else None


def _kind_weights(q: dict[str, list[float]], decl: dict[str, tuple[str, str, str] | None]) -> dict[str, float]:
    """W4 weight per source on one day (owner decision W4 Q3 B, Q4 a, Q5 a, Q6; no agreement factor).

    * A source with no registry row (never admitted) gets 0.
    * Units: inside a kind, the sources of one declared operator form one unit; sources whose
      percentiles are exact copies of each other are merged into one unit first, whatever operator
      they declare. Inside a unit, counts of people are used over counts of actions when both exist.
    * Each populated kind gets one equal share, split equally per unit, then equally per source of
      the unit. A kind with a single unit gets _LONE_OPERATOR_SHARE of a share (one operator alone
      cannot speak for a whole kind; decisions/w4-single-operator-kind.md).
    Adding sources under one operator, or copies under new operators, never raises a kind's weight."""
    srcs = sorted(s for s in q if decl.get(s))
    unit = {s: (decl[s][0], decl[s][1]) for s in srcs}
    for i, s in enumerate(srcs):  # merge exact copies (same kind) into one unit
        for t in srcs[i + 1:]:
            if unit[s] != unit[t] and unit[s][0] == unit[t][0] and _close(q[s], q[t]):
                old = unit[t]
                unit = {x: (unit[s] if u == old else u) for x, u in unit.items()}
    members: dict[tuple[str, str], list[str]] = defaultdict(list)
    for s in srcs:
        members[unit[s]].append(s)
    for u, ms in members.items():  # Q5 a: prefer counts of people inside a unit
        people = [s for s in ms if decl[s][2] == "people"]
        members[u] = people or ms
    units_of: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for u in members:
        units_of[u[0]].append(u)
    w = {s: 0.0 for s in q}
    for kind, us in units_of.items():
        share = 1.0 if len(us) >= 2 else _LONE_OPERATOR_SHARE
        for u in us:
            for s in members[u]:
                w[s] = share / len(us) / len(members[u])
    return w


def declarations(names, reg=None) -> dict[str, tuple[str, str, str] | None]:
    """source name -> (kind, operator, measure) or None, from the committed kind registry."""
    if reg is None:
        from popindex.kinds import load_registry

        reg = load_registry()
    return {s: _declared(s, reg) for s in names}
