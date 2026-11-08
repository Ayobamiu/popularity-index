"""Every CLI command documented in docs/v2-tools.md must exit 0 offline.

Commands match the runnable examples in that file. The offline update uses
POPINDEX_* directory overrides so the test does not write bulky v2 state into
the repo. W7 check CLIs rewrite research/v2/results/; this test snapshots and
restores those files so a docs run leaves the tree clean.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "research" / "v2" / "results"

# Runnable examples from docs/v2-tools.md (popindex subcommands).
POPINDEX_COMMANDS = [
    ["update", "--gaps", "--date", "2026-11-07"],
    ["update", "--as-of", "2026-11-02"],
    ["rank", "--date", "2026-09-15", "--top", "5"],
    ["rank", "--from", "2026-09-01", "--to", "2026-09-30", "--top", "5"],
    ["rank", "--month", "2026-09", "--top", "5"],
    ["rank", "--month", "2026-09", "--person", "Taylor Swift"],
    ["history", "--person", "Q26876", "--from", "2026-09-01", "--to", "2026-09-07"],
    ["rank", "--month", "2026-09", "--top", "3", "--format", "csv"],
    ["history", "--person", "Taylor Swift", "--from", "2026-09-01", "--to", "2026-09-03", "--format", "json"],
    ["rank", "--date", "2026-09-15", "--country", "FR", "--top", "5"],
    ["rank", "--date", "2026-09-15", "--region", "FR,DE,IT", "--top", "5"],
    ["history", "--person", "Q26876", "--from", "2026-09-15", "--to", "2026-09-17", "--country", "US"],
]

W7_MODULES = ("check_lopo", "check_surveys", "check_stability")


def _run(args: list[str], *, env: dict | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "popindex", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        stdin=subprocess.DEVNULL,
    )


@pytest.mark.parametrize("args", POPINDEX_COMMANDS, ids=[" ".join(a) for a in POPINDEX_COMMANDS])
def test_documented_popindex_command_exits_0(args):
    out = _run(args)
    assert out.returncode == 0, f"cmd={args}\nstdout={out.stdout}\nstderr={out.stderr}"


def test_documented_update_offline_exits_0(tmp_path):
    env = os.environ.copy()
    env["POPINDEX_V2_DIR"] = str(tmp_path / "v2")
    env["POPINDEX_DERIVED_DIR"] = str(tmp_path / "derived")
    env["POPINDEX_SCORES_DIR"] = str(tmp_path / "scores")
    env["POPINDEX_CACHE"] = str(tmp_path / "cache")
    out = _run(["update", "--offline", "--date", "2026-11-07"], env=env, timeout=600)
    assert out.returncode == 0, f"stdout={out.stdout}\nstderr={out.stderr}"


def test_documented_w7_check_commands_exit_0():
    watched = sorted(RESULTS.glob("*"))
    snapshots = {p: p.read_bytes() for p in watched if p.is_file()}
    try:
        for mod in W7_MODULES:
            out = subprocess.run(
                [sys.executable, "-m", f"popindex.{mod}"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=600,
                stdin=subprocess.DEVNULL,
            )
            assert out.returncode == 0, f"mod={mod}\nstdout={out.stdout}\nstderr={out.stderr}"
    finally:
        for p, data in snapshots.items():
            p.write_bytes(data)


def _shell_form(args: list[str]) -> str:
    """How the argv list appears in docs/v2-tools.md (quote multi-word values)."""
    return " ".join(f'"{a}"' if " " in a else a for a in args)


def test_docs_v2_tools_lists_the_commands():
    text = (ROOT / "docs" / "v2-tools.md").read_text(encoding="utf-8")
    for args in POPINDEX_COMMANDS:
        needle = _shell_form(args)
        assert needle in text, f"docs/v2-tools.md missing example: {needle}"
    assert "update --offline --date 2026-11-07" in text
    for mod in W7_MODULES:
        assert f"python -m popindex.{mod}" in text
    assert "v2-tools.md" in (ROOT / "README.md").read_text(encoding="utf-8")
