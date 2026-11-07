"""Grid search for the strongest Sybil-swarm configuration (red team R2, redteam/round2/rt-sybil.md).

Run: uv run python scripts/redteam_sybil_search.py [real|synthetic|all] > redteam/round2/rt-sybil-grid.tsv
Prints one TSV row per configuration: world, target base rank, k, sigma, alpha, boost, rank after,
rank gain, score before, score after, score gain.
"""

import sys

sys.path.insert(0, ".")

from tests.redteam import _real, _world  # noqa: E402
from tests.redteam._sybil import outcome, swarm  # noqa: E402

KS = [1, 2, 3, 5, 10, 20]
SIGMAS = [0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5]
ALPHAS = [0.0, 1.0]
BOOSTS = [0.05, 0.1, 0.2, 0.5, 1.0]


def worlds(which):
    if which in ("real", "all"):
        obs = _real.load()
        order = _real.month_rank()
        yield "real", obs, _real.START, _real.END, order[len(order) // 2], lambda p: True
    if which in ("synthetic", "all"):
        obs, order = _world.base()
        yield "synthetic", obs, _world.START, _world.END, order[25], lambda p: p.startswith("p")


def main(which="all"):
    print("world\tbase_rank\tk\tsigma\talpha\tboost\trank\tgain\tscore0\tscore\tdscore", flush=True)
    for name, obs, start, end, target, keep in worlds(which):
        r0, s0 = outcome(obs, start, end, target, keep)
        for k in KS:
            for sigma in SIGMAS:
                for alpha in (ALPHAS if sigma > 0 else [0.0]):
                    for boost in BOOSTS:
                        r, s = outcome(swarm(obs, target, k, sigma, boost, alpha), start, end, target, keep)
                        print(f"{name}\t{r0}\t{k}\t{sigma}\t{alpha}\t{boost}\t{r}\t{r0 - r}\t{s0:.4f}\t{s:.4f}\t{s - s0:.4f}",
                              flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
