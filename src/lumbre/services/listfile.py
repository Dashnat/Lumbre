"""Lumbre's own playlist file (``.lumbre``): plain JSON nothing else tries to play.

Each entry keeps the path relative to the list (so a copied folder still works), the
full path, and the file name, which is how it is found again on another computer.
"""
from __future__ import annotations

import errno
import json
import os
from collections.abc import Callable
from pathlib import Path, PureWindowsPath

from lumbre.core.formats import kind_of

SUFFIX = ".lumbre"
MAX_BYTES = 4 * 1024 * 1024


def write(destination: str | Path, name: str, paths: list[str]) -> Path:
    destination = Path(destination)
    if destination.suffix.lower() != SUFFIX:
        destination = destination.with_name(destination.name + SUFFIX)
        if os.path.lexists(destination):  # nobody confirmed replacing this one
            raise FileExistsError(errno.EEXIST, f"ya existe {destination.name}")
    items = []
    for path in paths:
        try:
            relative = Path(os.path.relpath(path, destination.parent)).as_posix()
        except ValueError:  # another drive on Windows
            relative = ""
        items.append({"file": Path(path).name, "relative": relative, "path": path})
    data = {"lumbre_list": 1, "name": name, "items": items}
    destination.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return destination


def read(source: str | Path,
         find_by_name: Callable[[str], str | None] = lambda name: None,
         ) -> tuple[str, list[str], int]:
    """Return (list name, existing media files, number of entries not found).

    Only local files are opened: addresses are ignored.
    """
    source = Path(source)
    if source.stat().st_size > MAX_BYTES:
        raise ValueError("La lista es demasiado grande.")
    try:
        data = json.loads(source.read_text(encoding="utf-8-sig"))
        items = data["items"]
        if data.get("lumbre_list") != 1 or not isinstance(items, list):
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ValueError("No es una lista de Lumbre.") from None
    found, missing = [], 0
    for item in items:
        path = _locate(item, source.parent, find_by_name)
        if path is None:
            missing += 1
        else:
            found.append(path)
    name = data.get("name")
    return (name if isinstance(name, str) and name.strip() else source.stem), found, missing


def _locate(item: object, base: Path, find_by_name: Callable[[str], str | None]) -> str | None:
    if not isinstance(item, dict):
        return None
    values = {k: v for k, v in item.items()
              if isinstance(v, str) and v and "\x00" not in v and "://" not in v}
    # A list from someone else must not make Lumbre knock on a network server.
    for key in ("path", "relative"):
        if values.get(key, "").startswith(("\\\\", "//")):
            del values[key]
    candidates = []
    if "relative" in values:
        candidates.append(base / values["relative"])
    if "path" in values:
        candidates.append(Path(values["path"]))
    name = PureWindowsPath(values.get("file", "")).name  # splits on both separators
    if name:
        candidates.append(base / name)
    for candidate in candidates:
        try:
            if candidate.is_absolute() and kind_of(candidate) and candidate.is_file():
                return os.path.abspath(candidate)
        except (OSError, ValueError):
            continue
    return find_by_name(name) if name and kind_of(name) else None
