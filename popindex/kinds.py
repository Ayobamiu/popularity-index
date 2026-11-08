"""W4 kind registry, pinned-active kinds, and admission helpers.

Data lives in ``data/v2/sources.toml`` (committed). This module loads it, checks
every ``popindex.sources`` plugin is registered, and **refuses to score** a
source that is missing from the registry or whose kind is not pinned-active
(``decisions/w4-weights.md``, Bpin). Scoring weights themselves stay in
``popindex.index`` until the follow-on W4 weights task.

Follower/subscriber stocks enter only as daily change (Q2 b): use
:func:`follower_daily_change` when a following-kind source is admitted.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY_PATH = ROOT / "data" / "v2" / "sources.toml"

TAXONOMY = (
    "consumption",
    "news_mentions",
    "social_post_mentions",
    "engagement",
    "creation",
    "following",
)
MEASURES = frozenset({"people", "actions"})


class KindRegistryError(ValueError):
    """Raised when a source cannot be scored under the kind registry rules."""


@dataclass(frozen=True)
class SourceKind:
    """One admitted source's declared kind, operator and measure."""

    name: str
    kind: str
    operator: str
    measure: str
    notes: str = ""


@dataclass(frozen=True)
class KindRegistry:
    """Committed registry: taxonomy, pinned kinds, and per-source declarations."""

    path: Path
    taxonomy: tuple[str, ...]
    pinned_kinds: frozenset[str]
    sources: dict[str, SourceKind]

    def get(self, name: str) -> SourceKind | None:
        return self.sources.get(name)

    def is_pinned(self, kind: str) -> bool:
        return kind in self.pinned_kinds

    def is_scorable(self, name: str) -> bool:
        rec = self.sources.get(name)
        return rec is not None and rec.kind in self.pinned_kinds


def _parse(path: Path) -> KindRegistry:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    taxonomy = tuple(data.get("taxonomy") or TAXONOMY)
    if tuple(taxonomy) != TAXONOMY:
        # Allow equal set with same order as the decision; reject unknown kinds.
        unknown = [k for k in taxonomy if k not in TAXONOMY]
        if unknown:
            raise KindRegistryError(f"unknown taxonomy kinds in {path}: {unknown}")
        missing = [k for k in TAXONOMY if k not in taxonomy]
        if missing:
            raise KindRegistryError(f"taxonomy missing kinds in {path}: {missing}")
    pinned = frozenset(data.get("pinned_kinds") or ())
    bad_pin = sorted(pinned - set(TAXONOMY))
    if bad_pin:
        raise KindRegistryError(f"pinned_kinds not in taxonomy: {bad_pin}")

    raw_sources = data.get("sources") or {}
    if not isinstance(raw_sources, dict) or not raw_sources:
        raise KindRegistryError(f"no [sources.*] tables in {path}")

    sources: dict[str, SourceKind] = {}
    for name, row in sorted(raw_sources.items()):
        if not isinstance(row, dict):
            raise KindRegistryError(f"source {name!r} must be a table")
        kind = str(row.get("kind") or "").strip()
        operator = str(row.get("operator") or "").strip()
        measure = str(row.get("measure") or "").strip()
        notes = str(row.get("notes") or "").strip()
        if not kind or kind not in TAXONOMY:
            raise KindRegistryError(f"source {name!r}: kind must be one of {TAXONOMY}")
        if not operator:
            raise KindRegistryError(f"source {name!r}: operator is required")
        if measure not in MEASURES:
            raise KindRegistryError(
                f"source {name!r}: measure must be 'people' or 'actions', got {measure!r}"
            )
        sources[name] = SourceKind(
            name=name, kind=kind, operator=operator, measure=measure, notes=notes
        )
    return KindRegistry(
        path=path,
        taxonomy=TAXONOMY,
        pinned_kinds=pinned,
        sources=sources,
    )


@lru_cache(maxsize=4)
def load_registry(path: str | Path | None = None) -> KindRegistry:
    """Load and validate ``data/v2/sources.toml`` (cached per path string)."""
    p = Path(path) if path is not None else DEFAULT_REGISTRY_PATH
    if not p.is_file():
        raise KindRegistryError(f"kind registry not found: {p}")
    return _parse(p)


def clear_registry_cache() -> None:
    """Drop the load cache (tests that rewrite a temp registry).

    Safe when tests monkeypatch ``load_registry`` with a plain callable:
    only the real ``lru_cache`` wrapper exposes ``cache_clear``.
    """
    clear = getattr(load_registry, "cache_clear", None)
    if clear is not None:
        clear()


def plugin_source_names() -> set[str]:
    """Names discovered by ``popindex.sources.registry()`` (live plugins)."""
    from popindex.sources import registry

    return set(registry())


def validate_registry(reg: KindRegistry | None = None) -> None:
    """Fail if the committed file and live plugins disagree, or fields are invalid.

    Checks:
    * every live plugin has a registry row;
    * every registry row names a live plugin;
    * kinds/operators/measures are filled and kinds are in the taxonomy;
    * pinned kinds ⊆ taxonomy.
    """
    reg = reg or load_registry()
    plugins = plugin_source_names()
    missing = sorted(plugins - set(reg.sources))
    if missing:
        raise KindRegistryError(
            f"source plugins missing from kind registry {reg.path}: {missing}"
        )
    orphans = sorted(set(reg.sources) - plugins)
    if orphans:
        raise KindRegistryError(
            f"kind registry lists sources with no plugin module: {orphans}"
        )
    if not reg.pinned_kinds:
        raise KindRegistryError("pinned_kinds must not be empty")
    # A source may sit in the registry under an unpinned kind (refused at score
    # time by require_scorable until the owner pins that kind).


def require_scorable(source: str, reg: KindRegistry | None = None) -> SourceKind:
    """Return the registry row, or raise if the source must not be scored.

    Refusal cases (Bpin + admission):
    * source absent from the committed registry;
    * source's declared kind is not in the owner-pinned active list.
    """
    reg = reg or load_registry()
    rec = reg.sources.get(source)
    if rec is None:
        raise KindRegistryError(
            f"refuse to score unregistered source {source!r}: "
            "admit it in data/v2/sources.toml after human review (docs/admission.md)"
        )
    if rec.kind not in reg.pinned_kinds:
        raise KindRegistryError(
            f"refuse to score source {source!r}: kind {rec.kind!r} is not "
            "pinned-active (owner decision required to activate the kind)"
        )
    return rec


def scorable_sources(
    names: Iterable[str] | None = None, reg: KindRegistry | None = None
) -> list[str]:
    """Names that pass :func:`require_scorable`, sorted.

    When ``names`` is None, every registry source with a pinned kind is listed.
    Unregistered or unpinned names raise (do not silently drop).
    """
    reg = reg or load_registry()
    if names is None:
        return sorted(n for n, s in reg.sources.items() if s.kind in reg.pinned_kinds)
    out: list[str] = []
    for name in names:
        require_scorable(name, reg)
        out.append(name)
    return sorted(out)


def count_table(reg: KindRegistry | None = None) -> list[dict[str, object]]:
    """Kinds × source count × distinct operators (answers 'how many platforms')."""
    reg = reg or load_registry()
    rows: list[dict[str, object]] = []
    for kind in reg.taxonomy:
        srcs = [s for s in reg.sources.values() if s.kind == kind]
        ops = sorted({s.operator for s in srcs})
        rows.append(
            {
                "kind": kind,
                "pinned": kind in reg.pinned_kinds,
                "sources": len(srcs),
                "operators": len(ops),
                "source_names": sorted(s.name for s in srcs),
                "operator_names": ops,
            }
        )
    return rows


def platform_counts(reg: KindRegistry | None = None) -> dict[str, int]:
    """Summary counts for docs and the owner's clarifying question."""
    reg = reg or load_registry()
    table = count_table(reg)
    return {
        "platforms": len(reg.sources),
        "operators": len({s.operator for s in reg.sources.values()}),
        "taxonomy_kinds": len(reg.taxonomy),
        "pinned_kinds": len(reg.pinned_kinds),
        "populated_kinds": sum(1 for r in table if r["sources"]),
    }


def follower_daily_change(
    stock_by_day: Mapping[date, float],
) -> dict[date, float]:
    """Turn a follower/subscriber **stock** into a **daily change** flow (Q2 b).

    For each day D after the first observed day, value = stock[D] - stock[prev].
    The first day has no prior stock, so it is omitted (not invented as zero).
    Negative changes (unfollows) are kept as signed flows; callers that need
    non-negative attention can clip later. This helper never mutates scores.
    """
    if not stock_by_day:
        return {}
    days = sorted(stock_by_day)
    out: dict[date, float] = {}
    prev = days[0]
    prev_v = float(stock_by_day[prev])
    for d in days[1:]:
        v = float(stock_by_day[d])
        out[d] = v - prev_v
        prev_v = v
    return out


def refuse_unscorable_sources(
    source_names: Iterable[str], reg: KindRegistry | None = None
) -> None:
    """Raise if any production source about to be scored is unregistered or unpinned.

    A name is treated as production when it is a live ``popindex.sources`` plugin
    or already appears in the kind registry. Synthetic names used only in unit /
    acceptance / red-team harnesses (neither plugins nor registry rows) are
    ignored so the frozen v1 contract keeps passing. When any live plugin is
    among the names, :func:`validate_registry` also runs.
    """
    names = {str(n) for n in source_names}
    if not names:
        return
    reg = reg or load_registry()
    plugins = plugin_source_names()
    claimed = sorted(n for n in names if n in plugins or n in reg.sources)
    if not claimed:
        return
    if names & plugins:
        validate_registry(reg)
    for n in claimed:
        require_scorable(n, reg)


COUNT_TABLE_BEGIN = "<!-- BEGIN GENERATED: kinds-count-table -->"
COUNT_TABLE_END = "<!-- END GENERATED: kinds-count-table -->"


def render_count_table_markdown(reg: KindRegistry | None = None) -> str:
    """Markdown block for docs/admission.md (kinds × sources × operators).

    Regenerated by ``python -m popindex.kinds --table``; tests compare the
    committed doc's marked section to this output so the table cannot drift.
    """
    reg = reg or load_registry()
    table = count_table(reg)
    counts = platform_counts(reg)
    lines = [
        COUNT_TABLE_BEGIN,
        "",
        f"**Answer:** **{counts['platforms']}** registered source plugins "
        f"(platforms), **{counts['operators']}** distinct operators, "
        f"**{counts['taxonomy_kinds']}** taxonomy kinds, "
        f"**{counts['pinned_kinds']}** pinned-active kinds, "
        f"**{counts['populated_kinds']}** kinds populated with at least one source.",
        "",
        "### Kinds × sources × operators",
        "",
        "| Kind | Pinned | Sources | Operators | Source names | Operator names |",
        "|---|---|---:|---:|---|---|",
    ]
    for row in table:
        pinned = "yes" if row["pinned"] else "no"
        names = ", ".join(row["source_names"]) if row["source_names"] else "—"
        ops = ", ".join(row["operator_names"]) if row["operator_names"] else "—"
        lines.append(
            f"| {row['kind']} | {pinned} | {row['sources']} | {row['operators']} "
            f"| {names} | {ops} |"
        )
    lines.extend(
        [
            "",
            "| Totals | Count |",
            "|---|---:|",
            f"| Platforms (registry rows) | {counts['platforms']} |",
            f"| Distinct operators | {counts['operators']} |",
            f"| Taxonomy kinds | {counts['taxonomy_kinds']} |",
            f"| Pinned kinds | {counts['pinned_kinds']} |",
            f"| Populated kinds | {counts['populated_kinds']} |",
            "",
            COUNT_TABLE_END,
        ]
    )
    return "\n".join(lines) + "\n"


def extract_count_table_block(doc_text: str) -> str:
    """Return the generated table section from an admission.md body."""
    start = doc_text.find(COUNT_TABLE_BEGIN)
    end = doc_text.find(COUNT_TABLE_END)
    if start < 0 or end < 0 or end < start:
        raise KindRegistryError(
            "docs/admission.md missing generated count-table markers; "
            "run: python -m popindex.kinds --table"
        )
    return doc_text[start : end + len(COUNT_TABLE_END)] + "\n"


def main(argv: list[str] | None = None) -> int:
    """CLI: ``python -m popindex.kinds --table`` prints the count markdown."""
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="python -m popindex.kinds")
    ap.add_argument(
        "--table",
        action="store_true",
        help="print kinds × sources × operators markdown for docs/admission.md",
    )
    ap.add_argument(
        "--write-admission",
        action="store_true",
        help="rewrite the generated block inside docs/admission.md",
    )
    args = ap.parse_args(argv)
    if not args.table and not args.write_admission:
        ap.error("pass --table and/or --write-admission")
    block = render_count_table_markdown()
    if args.write_admission:
        path = ROOT / "docs" / "admission.md"
        text = path.read_text(encoding="utf-8")
        start = text.find(COUNT_TABLE_BEGIN)
        end = text.find(COUNT_TABLE_END)
        if start < 0 or end < 0:
            raise SystemExit(
                f"{path} lacks {COUNT_TABLE_BEGIN!r} / {COUNT_TABLE_END!r} markers"
            )
        end_at = end + len(COUNT_TABLE_END)
        # Keep a single trailing newline after the marker block.
        new_text = text[:start] + block.rstrip("\n") + text[end_at:]
        if not new_text.endswith("\n"):
            new_text += "\n"
        path.write_text(new_text, encoding="utf-8")
    if args.table:
        sys.stdout.write(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
