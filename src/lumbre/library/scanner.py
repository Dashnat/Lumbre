"""Walk library folders and keep the index in step with the disk."""
from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from lumbre.core.formats import kind_of
from lumbre.core.text import is_text
from lumbre.db.database import Database


@dataclass
class ScanResult:
    added: int = 0
    updated: int = 0
    removed: int = 0
    unreadable: int = 0  # names that are not valid text
    unavailable: bool = False


def walk_media(root: str, stop: Callable[[], bool] = lambda: False) -> Iterator[os.DirEntry]:
    """Yield supported files. Hidden entries and linked directories are skipped."""
    pending = [root]
    while pending and not stop():
        try:
            entries = os.scandir(pending.pop())
        except OSError:
            continue  # unreadable directory: skip, do not abort the scan
        with entries:
            for entry in entries:
                if entry.name.startswith("."):
                    continue
                try:
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(entry.path)
                    elif entry.is_file() and kind_of(entry.name):
                        yield entry
                except OSError:
                    continue


def scan_folder(
    db: Database, folder_id: int, root: str,
    stop: Callable[[], bool] = lambda: False,
) -> ScanResult:
    result = ScanResult()
    if not os.path.isdir(root):
        # An unplugged drive must not wipe favourites and resume points.
        result.unavailable = True
        return result
    known = db.folder_index(folder_id)
    seen: set[str] = set()
    batch: list[tuple] = []

    def flush() -> None:
        with db.transaction():
            for args in batch:
                db.upsert_media(*args, folder_id=folder_id)
        batch.clear()

    for entry in walk_media(root, stop):
        try:
            stat = entry.stat()
        except OSError:
            continue
        if not is_text(entry.path):
            result.unreadable += 1
            continue
        path = str(Path(entry.path))
        seen.add(path)
        old = known.get(path)
        if old and old[1] == stat.st_size and old[2] == stat.st_mtime and not old[3]:
            continue
        if old:
            result.updated += 1
        else:
            result.added += 1
        ctime = getattr(stat, "st_birthtime", stat.st_ctime)
        batch.append((path, kind_of(path), stat.st_size, stat.st_mtime, ctime))
        if len(batch) >= 500:
            flush()
    flush()
    if stop():
        return result
    gone = [row[0] for path, row in known.items() if path not in seen and not row[3]]
    db.set_missing(gone)
    result.removed = len(gone)
    db.mark_scanned(folder_id)
    return result
