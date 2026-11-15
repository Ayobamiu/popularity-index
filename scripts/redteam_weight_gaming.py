"""Print the weight-gaming grid for redteam/round2/weight-gaming.md (synthetic, seeded, offline).

Usage: uv run python scripts/redteam_weight_gaming.py > redteam/round2/weight-gaming-grid.txt
"""

import sys

sys.path.insert(0, ".")

from tests.redteam import _weightgame as W  # noqa: E402


def row(label, raw, meta, schemes=W.SCHEMES, frozen=None):
    for s in schemes:
        r, sc, tw, fake = W.outcome(s, raw, meta, frozen if s == "Cfrz" else None)
        tws = " ".join(f"{t}={x:.3f}" for t, x in sorted(tw.items()))
        print(f"{label:<34} {s:<5} rank={r:>2} score={sc:.4f} attacker_w={fake:.3f}  {tws}")


def main():
    raw, meta = W.world()
    print(f"client={W.client()}  people={W.N_PEOPLE} days={W.N_DAYS} seed={W.SEED}")
    q = W.percentiles(raw)
    clean_pca = W.pca_shares(meta, q, range(W.N_DAYS))
    print("clean PCA type shares:", {t: round(x, 4) for t, x in clean_pca.items()})
    row("baseline", raw, meta, W.SCHEMES + ("Cfrz",), clean_pca)
    for k in (1, 3, 5):
        row(f"G1 fake social k={k}", *W.add_fakes(raw, meta, k), W.SCHEMES + ("Cfrz",), clean_pca)
    for k in (1, 3, 5):
        row(f"G1b exact mirror k={k}", *W.mirror(raw, meta, k), ("N", "B"))
    for typ in ("consumption", "news", "engagement"):
        row(f"G2 relabel mastodon->{typ}", *W.relabel(raw, meta, "mastodon", typ), ("N", "A", "B", "Bpin"))
    row("G2c 1 fake in empty engagement", *W.add_fakes(raw, meta, 1, typ="engagement"), ("N", "A", "B", "Bpin"))
    for k in (2, 3, 5):
        row(f"G3 split k={k} same op", *W.split(raw, meta, "mastodon", k, True), ("N", "Bsrc", "B"))
        row(f"G3 split k={k} own ops", *W.split(raw, meta, "mastodon", k, False), ("N", "Bsrc", "B"))
    for k in (1, 3, 5):
        a_raw, a_meta = W.consensus_fakes(raw, meta, k)
        shares = W.pca_shares(a_meta, W.percentiles(a_raw), range(W.N_DAYS))
        print(f"G4 consensus fakes k={k}: refit PCA shares", {t: round(x, 4) for t, x in shares.items()})
        row(f"G4 consensus fakes k={k}", a_raw, a_meta, ("B", "C", "Cfrz"), clean_pca)


def sabotage():
    raw, meta = W.world()
    clean_pca = W.pca_shares(meta, W.percentiles(raw), range(W.N_DAYS))
    for k in (1, 3, 5, 10):
        a_raw, a_meta = W.noise_fakes(raw, meta, k)
        shares = W.pca_shares(a_meta, W.percentiles(a_raw), range(W.N_DAYS))
        print(f"G4b noise fakes in news k={k}: refit PCA shares", {t: round(x, 4) for t, x in shares.items()})
        row(f"G4b noise fakes news k={k}", a_raw, a_meta, ("B", "C", "Cfrz"), clean_pca)


if __name__ == "__main__":
    main()
    sabotage()
