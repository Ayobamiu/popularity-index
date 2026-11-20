"""Shared helpers for key-gated, opt-in source plugins (W2 B2).

B2 search-intent panels need free API keys the owner supplies later
(``decisions/W2-platforms.md``). Plugins that use this helper:

* read credentials **only** from environment variables (never from files or
  committed config);
* set ``opt_in = True`` so ``python -m popindex update`` (no ``--sources``)
  does not fetch them;
* set ``scored = False`` until W4 settles relative-index anchoring / type
  weights, so even after an explicit ``--sources`` pull their vintages do
  not enter the default scored set;
* expose ``credentials_ready()`` / ``credentials_hint()`` so the updater can
  skip cleanly (exit 0, clear log line) when keys are absent.
"""

from __future__ import annotations

import os


def env_credentials(*names: str) -> dict[str, str] | None:
    """Return ``{name: value}`` when every name is set and non-empty; else None."""
    out: dict[str, str] = {}
    for name in names:
        value = os.environ.get(name, "").strip()
        if not value:
            return None
        out[name] = value
    return out


def is_opt_in(source) -> bool:
    """True when the source is excluded from the default update set."""
    return bool(getattr(source, "opt_in", False))


def is_scored(source) -> bool:
    """False when vintages must not enter period/daily scores (W4 pending)."""
    return bool(getattr(source, "scored", True))


def credentials_ready(source) -> bool | None:
    """True/False when the source declares credentials; None if none required."""
    meth = getattr(source, "credentials_ready", None)
    if callable(meth):
        return bool(meth())
    return None


def credentials_hint(source) -> str:
    """Human-readable missing-key hint for the update log line."""
    meth = getattr(source, "credentials_hint", None)
    if callable(meth):
        return str(meth())
    return "set the required POPINDEX_* environment variables"
