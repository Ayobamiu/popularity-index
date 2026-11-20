"""Per-source diagnostics for the Sybil swarm defense ideas (redteam/round2/rt-sybil.md, "Defense").

For honest and fake sources under one swarm configuration, prints the source's weight on a mid-month
day (popindex.index internals, read-only) and two candidate cutoff-free signatures, each measured
against the published consensus D (daily scores of the attacked observations):
  persist = mean over days of corr_p(q_s(d) - D(d), q_s(d-1) - D(d-1))   (does the source have a lasting taste?)
  move_r2 = R^2 of the source's daily moves on the consensus's daily moves, pooled over the month
Run: uv run python scripts/redteam_sybil_signatures.py K SIGMA ALPHA BOOST
"""

import sys
from datetime import timedelta

sys.path.insert(0, ".")

from popindex.index import _cell_percentiles, _cell_totals, _comovement, _corr, _day_scores, _source_weights  # noqa: E402
from tests.redteam import _real  # noqa: E402
from tests.redteam._sybil import swarm  # noqa: E402


def main(k="5", sigma="0.1", alpha="0.0", boost="1.0"):
    obs = _real.load()
    target = _real.month_rank()[len(_real.month_rank()) // 2]
    obs = swarm(obs, target, int(k), float(sigma), float(boost), float(alpha))
    cells = _cell_totals(obs)
    prior = _comovement(cells)
    days = sorted(cells)
    cons = {d: _day_scores(cells[d], prior.get(d)) for d in days}
    pct = {d: {s: _cell_percentiles(v) for s, v in cells[d].items()} for d in days}
    mid = days[len(days) // 2]
    people = sorted({p for v in cells[mid].values() for p in v})
    pos = {p: i for i, p in enumerate(people)}
    q = {s: [pct[mid][s].get(p, 0.0) for p in people] for s in pct[mid]}
    rep = {s: {pos[p] for p in pct[mid][s]} for s in pct[mid]}
    w = _source_weights(q, rep, prior.get(mid))
    tot = sum(w.values())
    print("source\tweight_share\tpersist\tmove_r2")
    one = timedelta(days=1)
    for s in sorted(pct[mid]):
        per, xs, ys = [], [], []
        for d in days[1:]:
            a, b = pct[d].get(s, {}), pct[d - one].get(s, {})
            ps = [p for p in a if p in b and p in cons[d] and p in cons[d - one]]
            if len(ps) >= 3:
                per.append(_corr([a[p] - cons[d][p] for p in ps], [b[p] - cons[d - one][p] for p in ps]))
                xs += [a[p] - b[p] for p in ps]
                ys += [cons[d][p] - cons[d - one][p] for p in ps]
        r = _corr(xs, ys)
        print(f"{s}\t{w[s] / tot:.3f}\t{sum(per) / len(per):.3f}\t{max(0.0, r) ** 2:.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
