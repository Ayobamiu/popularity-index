"""Measure the R2 re-test attacks on the live W4 index (redteam/round2/rt-retest-fixes.md).

Prints one line per attack: target rank before/after, period-score gain, and the attacker's live weight
share on 2026-09-15. Read-only: uses tests/redteam/_retest.py; scoring code is untouched."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.redteam import _real, _retest as R  # noqa: E402
from tests.redteam._splitfloor import split_noisy  # noqa: E402

obs = _real.load()
t = R.target()
r0, s0 = R.outcome(obs, t)
print(f"baseline target {t} rank {r0} score {s0:.4f} shares {R.shares(obs)}")


def show(label, att, rows=None, pin=()):
    with R.admitted(rows or {}, pin):
        try:
            r, s = R.outcome(att, t)
            sh = R.shares(att)
        except Exception as e:  # noqa: BLE001
            print(f"{label}: RAISES {type(e).__name__}: {str(e)[:90]}")
            return
    fake = sum(v for k, v in sh.items() if k not in ("wikipedia", "gdelt", "bluesky", "hackernews"))
    print(f"{label}: rank {r0}->{r} gain {s - s0:+.4f} attacker_share {fake:.4f} shares {{{', '.join(f'{k}:{v:.3f}' for k, v in sorted(sh.items()))}}}")


# re-run: unregistered Sybil swarm and suffix-named split
for k in (1, 5, 20):
    show(f"S1 unregistered swarm k={k}", R.fakes(obs, t, [f"sybil{j}" for j in range(k)]))
for src, k, sig in (("wikipedia", 5, 0.25), ("wikipedia", 10, 0.25), ("bluesky", 10, 0.75)):
    sp = split_noisy(obs, src, k, sig)
    print(f"S2 split {src} k={k} sigma={sig}: W4 share of pieces {sum(v for s, v in R.shares(sp).items() if s.startswith(src)):.4f}; "
          f"tau-free max rank gain {max(_real.month_rank().index(p) - _real.month_rank(sp).index(p) for p in _real.month_rank())}")
# new: fake operators, admitted
for kind in ("social_post_mentions", "news_mentions", "consumption"):
    for k in (1, 5, 20):
        names = [f"fake{j}" for j in range(k)]
        show(f"F1 fake operators kind={kind} k={k}", R.fakes(obs, t, names), {n: (kind, f"op{n}", "actions") for n in names})
# fake sources under ONE fake operator
show("F1b one fake operator, 20 sources, social", R.fakes(obs, t, [f"fake{j}" for j in range(20)]),
     {f"fake{j}": ("social_post_mentions", "opX", "actions") for j in range(20)})
# fake operator claims people measure next to actions (Q5) under same operator as bluesky
show("F1c fake bluesky-operator source claiming people", R.fakes(obs, t, ["fakeppl"]),
     {"fakeppl": ("social_post_mentions", "bluesky", "people")})
# kind mislabel: unpinned kind, and newly pinned empty kind
show("F2 mislabel into unpinned engagement", R.fakes(obs, t, ["fake0"]), {"fake0": ("engagement", "opE", "actions")})
show("F3 lone fake in empty kind engagement (pinned)", R.fakes(obs, t, ["fake0"]), {"fake0": ("engagement", "opE", "actions")}, pin=("engagement",))
for k in (5, 20):
    names = [f"fake{j}" for j in range(k)]
    show(f"F3b k={k} fakes in empty pinned engagement", R.fakes(obs, t, names), {n: ("engagement", f"op{n}", "actions") for n in names}, pin=("engagement",))
# copies
show("C1 exact gdelt copy new operator", R.copy_of(obs, "gdelt", "gcopy"), {"gcopy": ("news_mentions", "opC", "actions")})
show("C2 near gdelt copy new operator", R.copy_of(obs, "gdelt", "gcopy", near=True), {"gcopy": ("news_mentions", "opC", "actions")})
show("C3 exact gdelt copy + target pump, new operator", R.copy_of(obs, "gdelt", "gcopy", boost_target=t), {"gcopy": ("news_mentions", "opC", "actions")})
show("C4 near wikipedia copy new operator", R.copy_of(obs, "wikipedia", "wcopy", near=True), {"wcopy": ("consumption", "opC", "actions")})
show("C5 exact wikipedia copy declared news", R.copy_of(obs, "wikipedia", "wcopy"), {"wcopy": ("news_mentions", "opC", "actions")})
show("C6 near bluesky copy new operator", R.copy_of(obs, "bluesky", "bcopy", near=True), {"bcopy": ("social_post_mentions", "opC", "actions")})
show("C7 suffix-named gdelt mirror + pump, unadmitted", R.copy_of(obs, "gdelt", "gdelt_mirror", boost_target=t))
show("C8 suffix-named wikipedia swarm k=5 unadmitted", R.fakes(obs, t, [f"wikipedia_s{j}" for j in range(5)]))
show("C9 suffix-named wikipedia swarm k=20 unadmitted", R.fakes(obs, t, [f"wikipedia_s{j}" for j in range(20)]))
