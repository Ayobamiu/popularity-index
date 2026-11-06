"""Frozen contract (tag contract-v1). Criterion 1: the idea is simple."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_definition_fits_in_a_short_paragraph():
    text = (ROOT / "METHOD.md").read_text()
    m = re.search(r"^## Definition\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert m, "METHOD.md needs a '## Definition' section"
    words = len(m.group(1).split())
    assert 20 <= words <= 120, f"definition is {words} words"


def test_core_is_small():
    lines = [
        l for l in (ROOT / "popindex" / "index.py").read_text().splitlines()
        if l.strip() and not l.strip().startswith("#")
    ]
    assert len(lines) <= 300
