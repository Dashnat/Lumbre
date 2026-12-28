"""Import and export M3U / M3U8 playlists of local files."""
from __future__ import annotations

import errno
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from lumbre.core.formats import kind_of

MAX_BYTES = 4 * 1024 * 1024


def read(source: str | Path) -> tuple[list[str], int]:
    """Return (existing local media paths, number of entries skipped).

    Network addresses are skipped on purpose: the library is local only.
    """
    source = Path(source)
    if source.stat().st_size > MAX_BYTES:
        raise ValueError("La lista es demasiado grande.")
    raw = source.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", "replace")
    paths, skipped = [], 0
    for line in text.splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.lower().startswith("file://"):
            entry = unquote(urlparse(entry).path)
        elif "://" in entry:
            skipped += 1
            continue
        if "\x00" in entry:
            skipped += 1
            continue
        path = _resolve(entry, source.parent)
        if path is not None:
            paths.append(os.path.abspath(path))
        else:
            skipped += 1
    return paths, skipped


def _resolve(entry: str, base: Path) -> Path | None:
    """A backslash may be part of a Linux name or a Windows separator."""
    spellings = [entry]
    if os.sep == "/" and "\\" in entry:
        spellings.append(entry.replace("\\", "/"))
    for spelling in spellings:
        path = Path(spelling)
        if not path.is_absolute():
            path = base / path
        if kind_of(path) and path.is_file():
            return path
    return None


def write(destination: str | Path, paths: list[str]) -> Path:
    destination = Path(destination)
    if destination.suffix.lower() not in (".m3u", ".m3u8"):
        destination = destination.with_name(destination.name + ".m3u8")
        if os.path.lexists(destination):  # nobody confirmed replacing this one
            raise FileExistsError(errno.EEXIST, f"ya existe {destination.name}")
    lines = ["#EXTM3U"]
    for path in paths:
        if "\n" in path or "\r" in path:
            continue  # the format is one entry per line
        try:
            entry = os.path.relpath(path, destination.parent)
        except ValueError:  # different drive on Windows
            entry = path
        if entry.startswith(".."):
            entry = path
        if entry.startswith("#") or entry != entry.strip():
            entry = os.path.join(".", entry)
        lines.append(f"#EXTINF:-1,{Path(path).stem}")
        lines.append(entry)
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return destination
