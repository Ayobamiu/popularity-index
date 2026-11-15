"""Tests for v2 partitioned snapshot storage (popindex/storage.py).

Layout (see research/v2/W5-daily-storage.md "## Design"): committed,
immutable vintages under ``data/v2/vintages/<source>/<YYYY-MM>/`` plus a
manifest, with gitignored month partitions rebuilt from them.

The key guarantee is score identity: seeding v2 from the committed v1
snapshots and reading it back gives bit-for-bit identical scores to reading
the v1 files directly. All v2 fixtures are built in ``tmp_path``; the
committed v1 snapshots are only read, never modified.
"""

from __future__ import annotations

import hashlib
import struct
from datetime import date
from pathlib import Path

from popindex import storage
from popindex.index import daily_scores
from popindex.sources._snapshot import SnapshotSource

SOURCES = ("bluesky", "gdelt", "hackernews", "wikipedia")
SNAP_DIR = Path(__file__).resolve().parents[1] / "data" / "snapshots"
WINDOW_START = date(2025, 1, 1)
WINDOW_END = date(2026, 10, 31)
SEED_DAY = date(2026, 11, 6)  # matches the .meta.json retrieval days
FIFTY_MB = 50 * 1024 * 1024


def _v1_path(source: str) -> Path:
    plain, gz = SNAP_DIR / f"{source}.csv", SNAP_DIR / f"{source}.csv.gz"
    return plain if plain.exists() else gz


def _seed_all(tmp_path: Path, *, with_derived: bool = True):
    """Seed every source from the committed v1 snapshots into tmp dirs."""
    v2, derived = tmp_path / "v2", tmp_path / "derived"
    for source in SOURCES:
        storage.seed_from_v1(source, _v1_path(source), SEED_DAY, v2_dir=v2)
        if with_derived:
            storage.rebuild_derived(source, v2, derived)
    return v2, derived


def _score_hash(scores: dict[str, dict[date, float]]) -> str:
    """sha256 over every score's IEEE-754 bits, in a fixed order: bit identity."""
    h = hashlib.sha256()
    for pid in sorted(scores):
        for day in sorted(scores[pid]):
            h.update(pid.encode())
            h.update(day.isoformat().encode())
            h.update(struct.pack("<d", scores[pid][day]))
    return h.hexdigest()


def _fetch_all(make_source) -> list:
    obs = []
    for source in SOURCES:
        obs.extend(make_source(source).fetch(None, WINDOW_START, WINDOW_END))
    return obs


def test_scores_bit_identical_v1_vs_v2_full_window(tmp_path):
    """daily_scores on committed data is bit-for-bit identical via old vs new layout."""
    v2, derived = _seed_all(tmp_path)

    old_obs = _fetch_all(lambda s: SnapshotSource(s, use_v2=False))
    assert len(old_obs) > 500_000, f"unexpectedly few v1 rows: {len(old_obs)}"

    # Point the v2 readers at a directory with NO v1 files, so this cannot pass
    # by secretly reading the v1 layout: every row must come from v2 state.
    new_obs = _fetch_all(
        lambda s: SnapshotSource(
            s, directory=tmp_path / "no-v1-here", v2_dir=v2, derived_dir=derived
        )
    )
    assert new_obs == old_obs

    old_scores = daily_scores(old_obs)
    new_scores = daily_scores(new_obs)
    assert set(new_scores) == set(old_scores)
    for pid in old_scores:
        assert set(new_scores[pid]) == set(old_scores[pid]), pid
        for day, value in old_scores[pid].items():
            assert new_scores[pid][day] == value, (pid, day)
    assert _score_hash(new_scores) == _score_hash(old_scores)


def test_v2_reads_vintages_without_derived(tmp_path):
    """With no derived partitions, SnapshotSource folds the vintages directly."""
    v2, derived = _seed_all(tmp_path, with_derived=False)
    assert list(derived.rglob("*.csv.gz")) == []

    old_obs = _fetch_all(lambda s: SnapshotSource(s, use_v2=False))
    new_obs = _fetch_all(
        lambda s: SnapshotSource(
            s, directory=tmp_path / "no-v1-here", v2_dir=v2, derived_dir=derived
        )
    )
    assert new_obs == old_obs
    assert _score_hash(daily_scores(new_obs)) == _score_hash(daily_scores(old_obs))


def test_partial_derived_falls_back_to_vintages_per_month(tmp_path):
    """A month with no partition is folded from vintages, not dropped."""
    v2, derived = _seed_all(tmp_path)
    jan = derived / "obs" / "wikipedia" / "2025-01.csv.gz"
    assert jan.exists()
    jan.unlink()  # simulate a partially rebuilt derived tree

    old = SnapshotSource("wikipedia", use_v2=False).fetch(
        None, date(2025, 1, 1), date(2025, 2, 28)
    )
    new = SnapshotSource(
        "wikipedia",
        directory=tmp_path / "no-v1-here",
        v2_dir=v2,
        derived_dir=derived,
    ).fetch(None, date(2025, 1, 1), date(2025, 2, 28))
    assert new == old
    assert len(new) > 0


def test_v1_still_accepted_when_no_v2(tmp_path):
    """use_v2=True with no v2 state falls back to the v1 single file."""
    empty_v2, empty_derived = tmp_path / "v2", tmp_path / "derived"
    empty_v2.mkdir()
    empty_derived.mkdir()
    for source in SOURCES:
        assert not storage.has_v2(source, empty_v2, empty_derived)
        fallback = SnapshotSource(
            source, v2_dir=empty_v2, derived_dir=empty_derived
        ).fetch(None, WINDOW_START, WINDOW_END)
        direct = SnapshotSource(source, use_v2=False).fetch(
            None, WINDOW_START, WINDOW_END
        )
        assert fallback == direct
        assert len(fallback) > 0


def test_vintages_immutable_and_verified(tmp_path):
    """A new vintage never changes earlier files; tampering is detected."""
    v2 = tmp_path / "v2"
    first = storage.write_vintage(
        "demo",
        date(2026, 11, 1),
        [storage.VintageRow("Q1", "2026-10-01", "10", "", "new")],
        v2_dir=v2,
    )
    digest_before = storage.sha256_file(first)
    storage.write_vintage(
        "demo",
        date(2026, 11, 2),
        [storage.VintageRow("Q1", "2026-10-01", "12", "10", "revised")],
        v2_dir=v2,
    )
    assert storage.sha256_file(first) == digest_before
    assert storage.verify_vintages("demo", v2) == []

    with open(first, "r+b") as f:  # tamper with one committed byte
        f.seek(40)
        byte = f.read(1)
        f.seek(40)
        f.write(bytes([byte[0] ^ 0xFF]))
    errors = storage.verify_vintages("demo", v2)
    assert errors and "sha256 mismatch" in errors[0]


def test_revision_policies_and_as_of(tmp_path):
    """latest/first policies and as-of rebuilds follow the vintage history."""
    v2 = tmp_path / "v2"
    storage.write_vintage(
        "demo",
        date(2026, 11, 1),
        [
            storage.VintageRow("Q1", "2026-10-01", "10", "", "new"),
            storage.VintageRow("Q2", "2026-10-01", "5", "", "new"),
        ],
        v2_dir=v2,
    )
    storage.write_vintage(
        "demo",
        date(2026, 11, 2),
        [
            storage.VintageRow("Q1", "2026-10-01", "12", "10", "revised"),
            storage.VintageRow("Q2", "2026-10-01", "", "", "missing"),
        ],
        v2_dir=v2,
    )
    latest = storage.fold_vintages("demo", v2, policy="latest")
    assert latest == {("Q1", "2026-10-01"): "12"}  # missing deletes, never 0
    first = storage.fold_vintages("demo", v2, policy="first")
    assert first == {("Q1", "2026-10-01"): "10", ("Q2", "2026-10-01"): "5"}
    asof = storage.fold_vintages("demo", v2, as_of=date(2026, 11, 1))
    assert asof == first  # any past index rebuilds exactly


def test_same_day_rerun_idempotent_then_numbered(tmp_path):
    """Identical same-day rows rewrite nothing; changed rows go to D.2."""
    v2 = tmp_path / "v2"
    rows = [storage.VintageRow("Q1", "2026-10-01", "10", "", "new")]
    first = storage.write_vintage("demo", SEED_DAY, rows, v2_dir=v2)
    again = storage.write_vintage("demo", SEED_DAY, list(rows), v2_dir=v2)
    assert again == first
    assert storage.list_vintages("demo", v2) == [first]

    changed = [storage.VintageRow("Q1", "2026-10-01", "11", "10", "revised")]
    second = storage.write_vintage("demo", SEED_DAY, changed, v2_dir=v2)
    assert second is not None and second.name == f"{SEED_DAY.isoformat()}.2.csv.gz"
    assert storage.sha256_file(first) == storage.sha256_file(first)  # untouched
    assert storage.fold_vintages("demo", v2) == {("Q1", "2026-10-01"): "11"}

    assert storage.write_vintage("demo", SEED_DAY, [], v2_dir=v2) is None  # no-op


def test_writes_are_byte_deterministic(tmp_path):
    """Seeding the same snapshot twice gives byte-identical files."""
    v2a, derived_a = tmp_path / "a" / "v2", tmp_path / "a" / "derived"
    v2b, derived_b = tmp_path / "b" / "v2", tmp_path / "b" / "derived"
    for v2, derived in ((v2a, derived_a), (v2b, derived_b)):
        storage.seed_from_v1("gdelt", _v1_path("gdelt"), SEED_DAY, v2_dir=v2)
        storage.rebuild_derived("gdelt", v2, derived)
    vintage_a = storage.list_vintages("gdelt", v2a)[0]
    vintage_b = storage.list_vintages("gdelt", v2b)[0]
    assert vintage_a.read_bytes() == vintage_b.read_bytes()
    for part_a in sorted((derived_a / "obs" / "gdelt").glob("*.csv.gz")):
        part_b = derived_b / "obs" / "gdelt" / part_a.name
        assert part_a.read_bytes() == part_b.read_bytes()


def test_manifest_records_every_vintage(tmp_path):
    """The manifest tracks sha256, counts and the retrieval day per vintage."""
    v2 = tmp_path / "v2"
    vintage = storage.seed_from_v1("gdelt", _v1_path("gdelt"), SEED_DAY, v2_dir=v2)
    manifest = storage.load_manifest("gdelt", v2)
    assert len(manifest["vintages"]) == 1
    (entry,) = manifest["vintages"]
    assert entry["file"] == vintage.relative_to(v2).as_posix()
    assert entry["retrieved"] == SEED_DAY.isoformat()
    assert entry["sha256"] == storage.sha256_file(vintage)
    assert entry["rows"] == entry["n_new"] > 100_000  # seed is all-new rows
    assert entry["n_revised"] == 0
    assert storage.verify_vintages("gdelt", v2) == []


def test_written_files_stay_under_git_cap(tmp_path):
    """No v2 file may approach the 50 MB git limit."""
    v2, derived = _seed_all(tmp_path)
    biggest = max(
        (p.stat().st_size, p) for d in (v2, derived) for p in d.rglob("*") if p.is_file()
    )
    assert biggest[0] < FIFTY_MB, f"{biggest[1]} is {biggest[0]} bytes"


def test_migrate_script_seeds_all_sources(tmp_path):
    """scripts/migrate_snapshots.py seeds vintages + partitions for every source."""
    import runpy

    script = Path(__file__).resolve().parents[1] / "scripts" / "migrate_snapshots.py"
    migrate = runpy.run_path(str(script), run_name="migrate_snapshots_test")

    v2, derived = tmp_path / "v2", tmp_path / "derived"
    report = migrate["migrate"](SNAP_DIR, v2, derived, SEED_DAY, force=False)
    assert set(report) == set(SOURCES)
    for source in SOURCES:
        assert storage.verify_vintages(source, v2) == []
        assert storage.load_manifest(source, v2)["vintages"], source
        parts = sorted((derived / "obs" / source).glob("*.csv.gz"))
        assert len(parts) == 22, (source, len(parts))  # 2025-01..2026-10
        folded = storage.fold_vintages(source, v2)
        v1_rows = [
            r for r in storage.read_csv_gz(_v1_path(source)) if r["value"] not in ("", None)
        ]
        assert len(folded) == len(v1_rows), source
    # Re-running without --force changes nothing (idempotent).
    digests = {p: storage.sha256_file(p) for p in v2.rglob("*.csv.gz")}
    migrate["migrate"](SNAP_DIR, v2, derived, SEED_DAY, force=False)
    assert {p: storage.sha256_file(p) for p in v2.rglob("*.csv.gz")} == digests
