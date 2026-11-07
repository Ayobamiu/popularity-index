"""R2 / A2 search: split one real platform into k noisy pieces tuned around the 0.1 move-R^2 floor.

Usage: PYTHONPATH=. uv run python scripts/redteam_split_floor_search.py > redteam/round2/rt-split-floor-grid.tsv
Columns: source k sigma alpha pieceR2 (mean pooled move R^2 between pieces) simmove (mean sim_move
prior the index applies) share (split platform's mean daily weight share; baseline in k=0 rows)
tau (Kendall vs baseline) ctl_tau (control: platform replaced by ONE piece with the same noise, no
extra votes) tgt (platform-strong target's rank gain) ctl_tgt (same target's gain in control) maxgain
(largest rank gain of anyone) ctl_maxgain."""

import sys
from concurrent.futures import ProcessPoolExecutor

from popindex.index import period_score, rank
from tests.redteam._real import END, START, kendall_tau
from tests.redteam._splitfloor import full_load, mean_sim_move, move_r2, platform_share, split_noisy

SOURCES = ["bluesky", "gdelt", "hackernews", "wikipedia"]
KS = [2, 3, 5, 10]
SIGMAS = [0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.75, 1.0, 1.5]


def _rank(obs):
    return rank(period_score(obs, START, END))


def target(obs, base, source):
    """Person whose rank on `source` alone beats their overall rank by the most (a platform-strong client)."""
    alone = _rank([o for o in obs if o.source == source])
    return max((p for p in base if p in alone), key=lambda p: (base.index(p) - alone.index(p), p))


def run(args):
    source, k, sigma, alpha = args
    obs = full_load()
    base = _rank(obs)
    tgt = target(obs, base, source)
    sp = split_noisy(obs, source, k, sigma, alpha)
    one = [o for o in split_noisy(obs, source, 1, sigma, alpha)]
    after, ctl = _rank(sp), _rank(one)
    r2 = [v for (a, b), v in move_r2(sp).items() if a.startswith(source + "_") and b.startswith(source + "_")]
    g = lambda r: max(base.index(p) - r.index(p) for p in base)
    return (source, k, sigma, alpha, sum(r2) / len(r2), mean_sim_move(sp, source, k), platform_share(sp, source),
            kendall_tau(base, after), kendall_tau(base, ctl), base.index(tgt) - after.index(tgt),
            base.index(tgt) - ctl.index(tgt), g(after), g(ctl))


if __name__ == "__main__":
    obs = full_load()
    print("source\tk\tsigma\talpha\tpieceR2\tsimmove\tshare\ttau\tctl_tau\ttgt\tctl_tgt\tmaxgain\tctl_maxgain")
    for s in SOURCES:
        print(f"{s}\t0\t0\t0\t\t\t{platform_share(obs, s):.3f}\t1\t1\t0\t0\t0\t0")
    alphas = [0.0, 0.5] if len(sys.argv) < 2 else [float(a) for a in sys.argv[1].split(",")]
    jobs = [(s, k, sg, a) for s in SOURCES for a in alphas for k in KS for sg in SIGMAS]
    with ProcessPoolExecutor() as ex:
        for row in ex.map(run, jobs):
            print("\t".join(f"{x:.3f}" if isinstance(x, float) else str(x) for x in row), flush=True)
