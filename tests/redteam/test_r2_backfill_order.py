"""R2-6: adversarial backfill orders and staggered split starts (A7).

(i) Deliver the same honest withheld days through ``update.run`` in forward vs
reverse order; final folded values and history scores must be bit-identical.
(ii) Stagger one piece of a same-operator Wikipedia split by 15 days; under W4
(same operator → one slot; co-movement unused for admitted sources) Kendall tau
vs a simultaneous split is 1.0 — the planned first-days gap does not buy rank.
"""

from __future__ import annotations

import socket
from datetime import date, timedelta
from pathlib import Path

import pytest

from popindex import storage, update
from popindex.index import period_score, rank
from popindex.kinds import load_registry
from popindex.types import Observation
from tests.acceptance.conftest import kendall_tau
from tests.redteam import _real
from tests.redteam._retest import admitted

D0 = date(2026, 10, 1)
ONE = timedelta(days=1)
PEOPLE = [f"P{j}" for j in range(6)]
BOOT_FIRST, BOOT_LAST = 8, 29


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def _blocked(*a, **k):
        raise AssertionError("network access attempted in offline red-team test")

    monkeypatch.setattr(socket, "socket", _blocked)


class ScriptSource:
    def __init__(self, name: str, seed: int, lag_days: int = 1):
        self.name = name
        self.lag_days = lag_days
        self.data = {
            D0 + i * ONE: {
                p: 100.0 + 10 * j + ((i * 7 + j * 3 + seed) % 5) for j, p in enumerate(PEOPLE)
            }
            for i in range(60)
        }
        self.extra: dict[date, list[Observation]] = {}

    def fetch(self, person_ids, start, end):
        return self.fetch_latest(person_ids, start, end)

    def fetch_latest(self, person_ids, start, end):
        out: list[Observation] = []
        d = start
        while d <= end:
            out.extend(Observation(p, self.name, d, v) for p, v in self.data.get(d, {}).items())
            out.extend(self.extra.get(d, []))
            d += ONE
        return out


class World:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.alpha = ScriptSource("alpha", 0)
        self.beta = ScriptSource("beta", 1)
        self.dirs = dict(
            v2_dir=tmp / "v2",
            derived_dir=tmp / "derived",
            scores_dir=tmp / "scores",
            cache_dir=tmp / "cache",
            people_path=None,
        )

    @property
    def sources(self):
        return {"alpha": self.alpha, "beta": self.beta}

    def run(self, today: date, **kw):
        return update.run(today, sources=self.sources, **self.dirs, **kw)

    def boot(self):
        for i in range(BOOT_FIRST, BOOT_LAST + 1):
            self.run(D0 + i * ONE)
        return self

    def history(self) -> dict[tuple[str, str], float]:
        rows = storage.read_csv_gz(self.dirs["scores_dir"] / "history.csv.gz")
        return {(r["person_id"], r["date"]): float(r["score"]) for r in rows}

    def folded_alpha(self) -> dict[tuple[str, str], str]:
        return storage.fold_vintages("alpha", self.dirs["v2_dir"])


def _backfill_in_order(tmp: Path, order: list[date]) -> tuple[dict, dict]:
    """Withhold three honest days, boot, then reveal them one-per-run in ``order``."""
    w = World(tmp)
    targets = [D0 + i * ONE for i in (27, 28, 29)]
    honest = {d: dict(w.alpha.data[d]) for d in targets}
    for d in targets:
        w.alpha.data[d] = {}
    w.boot()
    w.run(D0 + 30 * ONE)  # gaps recorded for the withheld days
    # Reveal days one at a time on successive updater days (adversarial order).
    for i, day in enumerate(order):
        # Keep not-yet-revealed days empty; restore only those already in the prefix.
        revealed = set(order[: i + 1])
        for d in targets:
            w.alpha.data[d] = honest[d] if d in revealed else {}
        w.run(D0 + (31 + i) * ONE)
    keys = {(p, d.isoformat()) for d in targets for p in PEOPLE}
    hist = {k: v for k, v in w.history().items() if k in keys}
    fold = {k: v for k, v in w.folded_alpha().items() if k in keys}
    return hist, fold


def test_adversarial_backfill_order_leaves_scores_bit_identical(tmp_path):
    """Forward vs reverse delivery of the same three honest days → identical history and fold."""
    targets = [D0 + i * ONE for i in (27, 28, 29)]
    forward, fold_f = _backfill_in_order(tmp_path / "fwd", targets)
    reverse, fold_r = _backfill_in_order(tmp_path / "rev", list(reversed(targets)))
    assert forward == reverse
    assert fold_f == fold_r
    assert len(forward) == 3 * len(PEOPLE)
    # Every backfilled person-day is present (no order-dependent drop).
    assert all(forward[(p, d.isoformat())] > 0 for d in targets for p in PEOPLE)


def test_staggered_split_start_does_not_move_ranks_under_w4():
    """Same-operator Wikipedia split: piece B starts 15 days late. W4 shares one slot and
    skips co-movement for admitted sources, so tau vs a simultaneous split is 1.0."""
    obs = _real.load()
    start, end = _real.START, _real.END
    sk = load_registry().sources["wikipedia"]
    lag = 15

    def split_full(rows):
        out = []
        for o in rows:
            if o.source != "wikipedia":
                out.append(o)
                continue
            out.append(_real.replace(o, source="wiki_a", value=o.value * 0.5))
            out.append(_real.replace(o, source="wiki_b", value=o.value * 0.5))
        return out

    def split_stagger(rows):
        out = []
        cut = start + timedelta(days=lag)
        for o in rows:
            if o.source != "wikipedia":
                out.append(o)
                continue
            if o.date < cut:
                out.append(_real.replace(o, source="wiki_a", value=o.value))
            else:
                out.append(_real.replace(o, source="wiki_a", value=o.value * 0.5))
                out.append(_real.replace(o, source="wiki_b", value=o.value * 0.5))
        return out

    rows = {
        "wiki_a": (sk.kind, sk.operator, sk.measure),
        "wiki_b": (sk.kind, sk.operator, sk.measure),
    }
    with admitted(rows):
        r_full = rank(period_score(split_full(obs), start, end))
        r_stag = rank(period_score(split_stagger(obs), start, end))
    assert kendall_tau(r_full, r_stag) == pytest.approx(1.0)
    assert r_full == r_stag
    assert len(set(r_full[:20]) & set(r_stag[:20])) == 20
