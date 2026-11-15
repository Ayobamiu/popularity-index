"""Offline tests for the key-gated Yandex Wordstat source (W2 B2).

No network: a socket guard fails any real connection. API payloads are the
synthetic fixtures under ``tests/fixtures/sources/yandex/`` (clearly labelled;
shaped like the official ``/v1/dynamics`` response).
"""

from __future__ import annotations

import io
import json
import socket
import sys
from datetime import date
from pathlib import Path

import pytest

from popindex import update
from popindex.sources import registry, yandex
from popindex.sources._keyed import is_opt_in, is_scored

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "sources" / "yandex" / "sample_response.json"
PEOPLE = {"Q1": "Alice Example", "Q2": "Bob Example"}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def guard(*a, **k):
        raise AssertionError("network access attempted in an offline test")

    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket.socket, "connect", guard)


@pytest.fixture(autouse=True)
def _clear_yandex_keys(monkeypatch):
    monkeypatch.delenv("POPINDEX_YANDEX_OAUTH_TOKEN", raising=False)
    monkeypatch.delenv("POPINDEX_YANDEX_CLIENT_ID", raising=False)


def test_registered_opt_in_unscored():
    src = registry()["yandex"]
    assert src is yandex.SOURCE and src.name == "yandex"
    assert is_opt_in(src) and not is_scored(src)


def test_not_in_default_update_set():
    assert "yandex" not in update._default_sources(registry())


def test_phrase_rule_is_uniform():
    assert yandex.phrase("Taylor Swift") == "Taylor Swift"
    assert yandex.phrase("  A  B  ") == "A B"


def test_parse_synthetic_fixture():
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    obs = yandex.parse_dynamics(payload, "Q1")
    assert [(o.date, o.value) for o in obs] == [
        (date(2026, 11, 5), 1200.0),
        (date(2026, 11, 6), 3400.0),
    ]
    assert all(o.source == "yandex" and o.person_id == "Q1" for o in obs)


def test_missing_key_credentials_not_ready():
    assert yandex.SOURCE.credentials_ready() is False
    assert "POPINDEX_YANDEX_OAUTH_TOKEN" in yandex.SOURCE.credentials_hint()


def test_missing_key_fetch_latest_is_empty(tmp_path):
    src = yandex.YandexSource(cache_dir=tmp_path, today=lambda: date(2026, 11, 7))
    assert src.fetch_latest(None, date(2026, 11, 6), date(2026, 11, 6)) == []


def test_missing_key_update_skips_cleanly(tmp_path, monkeypatch, capsys):
    from popindex.__main__ import main

    monkeypatch.setenv("POPINDEX_V2_DIR", str(tmp_path / "v2"))
    monkeypatch.setenv("POPINDEX_DERIVED_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("POPINDEX_SCORES_DIR", str(tmp_path / "scores"))
    monkeypatch.setenv("POPINDEX_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert main(["update", "--date", "2026-11-07", "--sources", "yandex"]) == 0
    out = capsys.readouterr().out
    assert "yandex: skipped (missing API credentials" in out
    assert "POPINDEX_YANDEX_OAUTH_TOKEN" in out
    assert not (tmp_path / "v2" / "manifest" / "yandex.json").exists()


def test_update_idempotent_with_fixture_post(tmp_path, monkeypatch):
    monkeypatch.setenv("POPINDEX_YANDEX_OAUTH_TOKEN", "fixture-token")
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    calls: list[dict] = []

    def post(url, body, headers):
        calls.append(body)
        assert url == yandex.API_URL
        assert headers.get("Authorization", "").startswith("Bearer ")
        # Scale counts slightly by phrase so Q1/Q2 differ, still fixture-shaped.
        scale = 1.0 if "Alice" in body["phrase"] else 0.5
        return {
            "dynamics": [
                {
                    "date": p["date"],
                    "count": int(p["count"] * scale),
                    "share": p["share"] * scale,
                }
                for p in payload["dynamics"]
            ]
        }

    src = yandex.YandexSource(
        cache_dir=tmp_path / "yandex-raw",
        post=post,
        today=lambda: date(2026, 11, 7),
        min_interval=0.0,
        people=PEOPLE,
    )
    dirs = {
        "v2_dir": tmp_path / "v2",
        "derived_dir": tmp_path / "derived",
        "scores_dir": tmp_path / "scores",
        "cache_dir": tmp_path / "cache",
    }
    report1 = update.run(date(2026, 11, 7), sources={"yandex": src}, offline=False, **dirs)
    assert report1["sources"]["yandex"]["n_new"] >= 1
    latest = json.loads((dirs["scores_dir"] / "latest.json").read_text())
    assert "yandex" not in latest.get("sources", [])
    before = update.tree_bytes([dirs["v2_dir"], dirs["derived_dir"], dirs["scores_dir"]])
    n_calls = len(calls)
    update.run(date(2026, 11, 7), sources={"yandex": src}, offline=False, **dirs)
    assert update.tree_bytes([dirs["v2_dir"], dirs["derived_dir"], dirs["scores_dir"]]) == before
    assert len(calls) == n_calls
