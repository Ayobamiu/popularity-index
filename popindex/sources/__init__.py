"""Source plugins. Adding a platform = adding one module here that defines ``SOURCE``.

``registry()`` auto-discovers every module in this package whose name does not start with ``_``
and that exposes a ``SOURCE`` object with ``.name`` and a callable ``.fetch``. The core scoring
code (popindex/index.py) never needs to change when a platform is added.
"""

from __future__ import annotations

import importlib
import pkgutil

from popindex.types import Source


def registry() -> dict[str, Source]:
    """name -> Source for every discovered plugin, sorted by module name for determinism."""
    found: dict[str, Source] = {}
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        src = getattr(module, "SOURCE", None)
        if src is None or not callable(getattr(src, "fetch", None)) or not getattr(src, "name", None):
            continue
        if src.name in found:
            raise ValueError(f"duplicate source name {src.name!r} (module {info.name})")
        found[src.name] = src
    return found
