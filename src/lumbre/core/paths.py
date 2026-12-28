"""Per-user data and cache locations.

LUMBRE_HOME overrides both, which keeps tests and portable installs isolated.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _base(kind: str) -> Path:
    override = os.environ.get("LUMBRE_HOME")
    if override:
        return Path(override) / kind
    home = Path.home()
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        return root / "Lumbre" / kind
    if sys.platform == "darwin":
        library = home / "Library"
        return library / ("Caches" if kind == "cache" else "Application Support") / "Lumbre"
    env, fallback = (
        ("XDG_CACHE_HOME", ".cache") if kind == "cache" else ("XDG_DATA_HOME", ".local/share")
    )
    return Path(os.environ.get(env) or home / fallback) / "lumbre"


def data_dir() -> Path:
    path = _base("data")
    path.mkdir(parents=True, exist_ok=True)
    return path


def cache_dir() -> Path:
    path = _base("cache")
    path.mkdir(parents=True, exist_ok=True)
    return path
