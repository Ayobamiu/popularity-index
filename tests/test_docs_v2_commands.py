"""Every CLI command documented in docs/v2-tools.md must exit 0 offline.

Commands match the runnable examples in that file. The offline update uses
POPINDEX_* directory overrides so the test does not write bulky v2 state into
the repo. W7 check CLIs rewrite research/v2/results/; this test snapshots and
restores those files so a docs run leaves the tree clean.
"""

from __future__ import annotations

import os
import re
import shlex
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

W7_MODULES = ("check_lopo", "check_surveys", "check_stability", "check_events")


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


# --- b-docs-v11: W3 resolver, W8 audit, key-gated sources, output drift, decision links ---

DOC = ROOT / "docs" / "v2-tools.md"


def test_documented_resolve_eval_exits_0(tmp_path):
    md, js = tmp_path / "eval.md", tmp_path / "eval.json"
    out = _run(["resolve-eval", "--out-md", str(md), "--out-json", str(js)])
    assert out.returncode == 0, out.stderr
    text = md.read_text(encoding="utf-8")
    # The precision/recall table in docs/v2-tools.md quotes these committed numbers.
    doc = DOC.read_text(encoding="utf-8")
    for needle in ("82.3% [76.9, 86.6]", "78.9% [73.4, 83.6]", "50.0% [40.6, 59.4]",
                   "65.2% [59.8, 70.2]", "84.2% [79.1, 88.2]", "78.4% [73.3, 83.1]"):
        assert needle in text, f"resolver output no longer has {needle}"
        assert needle in doc, f"docs/v2-tools.md lacks {needle}"


def test_documented_audit_bias_command_exits_0(tmp_path):
    out = _run(["audit-bias", "--out-dir", str(tmp_path)])
    assert out.returncode == 0, out.stderr
    assert (tmp_path / "bias-audit.md").stat().st_size > 0


def test_documented_keygated_update_skips_without_keys(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("POPINDEX_NAVER", "POPINDEX_YANDEX"))}
    for name in ("V2_DIR", "DERIVED_DIR", "SCORES_DIR", "CACHE"):
        env[f"POPINDEX_{name}"] = str(tmp_path / name.lower())
    out = _run(["update", "--offline", "--sources", "naver,yandex", "--date", "2026-11-07"], env=env)
    assert out.returncode == 0, f"stdout={out.stdout}\nstderr={out.stderr}"
    log = out.stdout + out.stderr
    assert "naver: skipped (missing API credentials" in log
    assert "yandex: skipped (missing API credentials" in log


_EXAMPLE = re.compile(r"```sh\n(uv run python -m popindex [^\n]+)\n```\n\n```\n(.*?)```", re.S)


def test_pasted_outputs_match_live_runs():
    """Every `sh` block immediately followed by a plain block is a captured output."""
    examples = _EXAMPLE.findall(DOC.read_text(encoding="utf-8"))
    assert len(examples) >= 7
    for cmd, expected in examples:
        argv = shlex.split(cmd)[5:]
        out = _run(argv)
        assert out.returncode == 0, out.stderr
        assert out.stdout == expected, f"{cmd}: docs output drifted from a live run"


def test_new_v2_docs_cover_tools_and_link_decisions():
    text = DOC.read_text(encoding="utf-8")
    for needle in ("python -m popindex resolve-eval", "python -m popindex audit-bias",
                   "python -m popindex.check_events", "`mastodon`", "`ccnews`", "`naver`", "`yandex`"):
        assert needle in text, needle
    for link in set(re.findall(r"\(\.\./(decisions/[^)#]+\.md)\)", text)):
        assert (ROOT / link).is_file(), f"broken decision link {link}"
    # Every recorded decision is linked from the tools doc.
    for f in (ROOT / "decisions").glob("*.md"):
        assert f"decisions/{f.name}" in text, f"decisions/{f.name} not linked"
