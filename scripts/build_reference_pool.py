"""Build the committed W1 reference-pool versions from committed data (decisions/w1-pool.md).

    uv run python scripts/build_reference_pool.py [--snapshot PATH] [--out data/v2]

For every calendar quarter of the committed scoring window, writes
``<out>/universe/pool/<YYYY-Qn>.csv`` (+ ``.meta.json``) with pool rule A:
top ``TOP_N_PER_SOURCE`` people per source over the prior quarter, unioned with a
``STRATIFIED_SAMPLE_SIZE`` region × field sample from a rule-D snapshot (when one is
given). The first quarter has no prior quarter of data, so its base is that quarter
itself (bootstrap, disclosed in the meta). The daily update (``python -m popindex
update``) refreshes the pool itself on each new quarter with the same functions; this
script only rebuilds the committed history and is idempotent.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from popindex.sources import registry  # noqa: E402
from popindex.universe import params, pool, snapshot  # noqa: E402
from popindex.validate import END, START  # noqa: E402


def _quarter_start(d: date) -> date:
    return date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)


def _next_quarter(d: date) -> date:
    return date(d.year + 1, 1, 1) if d.month >= 10 else date(d.year, d.month + 3, 1)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--snapshot", type=Path, default=None, help="rule-D snapshot for the stratified sample")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "v2")
    args = ap.parse_args(argv)

    rows: list[tuple[date, str, str, float]] = []
    for name, src in sorted(registry().items()):
        for o in src.fetch(None, START, END):
            rows.append((o.date, o.source, o.person_id, float(o.value)))
    attrs: dict[str, tuple[str, str]] = {}
    if args.snapshot is not None:
        attrs = dict(snapshot.attrs_from_rows(snapshot.parse_snapshot_file(args.snapshot)))

    q = _quarter_start(START)
    first = q
    while q <= END:
        if q == first:
            base_start, base_end, base_q = q, _next_quarter(q).replace(day=1), pool.quarter_id(q)
            base_end = date.fromordinal(base_end.toordinal() - 1)
            note = "bootstrap: first quarter of data, base period is the quarter itself"
        else:
            base_start, base_end, base_q = pool.prior_quarter_bounds(q)
            note = None
        base = [(s, p, v) for d, s, p, v in rows if base_start <= d <= base_end]
        tops = pool.top_n_per_source(base, n=params.TOP_N_PER_SOURCE)
        sample = pool.stratified_sample(attrs, size=params.STRATIFIED_SAMPLE_SIZE, seed_key=pool.quarter_id(q))
        if not attrs:
            extra = "stratified sample not drawn: no rule-D snapshot available at build time"
            note = f"{note}; {extra}" if note else extra
        members = pool.build_pool_members(per_source_tops=tops, sample=sample)
        meta = pool.write_pool(
            args.out, today=q, members=members, base_start=base_start, base_end=base_end,
            base_quarter=base_q, per_source_tops=tops, stratified=sample, note=note,
        )
        print(f"{meta['version']}: base {base_q}, {meta['n_members']} members "
              f"({meta['n_from_tops']} from tops, {meta['n_from_sample']} sampled)")
        q = _next_quarter(q)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
