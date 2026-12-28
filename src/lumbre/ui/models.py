"""List model behind every grid of media.

A row is a library file, or a group standing for several of them (kind "folder" or
"playlist"), which borrows the picture of one file (``cover_row``).
"""
from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import (Property, QAbstractListModel, QByteArray, QModelIndex, Qt, QUrl,
                            Signal, Slot)

from lumbre.core.text import human_duration, human_size

ROLES = ("mediaId", "path", "name", "kind", "favorite", "thumb", "durationText", "details",
         "progress", "selected", "note", "title", "subtitle", "count", "missing", "color",
         "duration", "badge")
MAX_RUNS = 32
GROUPS = ("folder", "playlist")


def plural(n: int) -> str:
    return f"{n} archivo" if n == 1 else f"{n} archivos"


class MediaModel(QAbstractListModel):
    countChanged = Signal()
    selectionChanged = Signal()

    def __init__(self, thumbnailer, parent=None) -> None:
        super().__init__(parent)
        self._thumbs = thumbnailer
        self._rows: list[dict] = []
        self._index: dict[int, list[int]] = {}
        self._selected: set[str] = set()
        self._anchor = -1

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode())
                for i, name in enumerate(ROLES)}

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def _total(self) -> int:
        """Files inside all the folders or lists shown; 0 when it shows plain files."""
        return sum(r.get("count", 0) for r in self._rows if r["kind"] in GROUPS)

    total = Property(int, _total, notify=countChanged)

    def seconds(self) -> float:
        return sum(float(r.get("duration") or 0) for r in self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        offset = role - Qt.ItemDataRole.UserRole
        if not 0 <= offset < len(ROLES):
            return None
        return self._value(self._rows[index.row()], ROLES[offset])

    def _value(self, row: dict, name: str):
        if name == "mediaId":
            return row.get("id", 0)
        if name in ("path", "name", "kind"):
            return row[name]
        if name == "favorite":
            return bool(row.get("favorite"))
        if name == "selected":
            return row["path"] in self._selected
        if name == "thumb":
            return self.thumb_of(row)
        if name == "title":
            if row["kind"] == "audio":
                return row.get("title") or Path(row["name"]).stem
            if row["kind"] == "video":
                return Path(row["name"]).stem
            return row["name"]
        if name == "subtitle":
            if row["kind"] in GROUPS:
                return plural(row["count"])
            if row["kind"] == "audio":
                return row.get("artist") or "Artista desconocido"
            if row.get("width") and row.get("height"):
                return f"{row['width']} × {row['height']}"
            return human_size(row["size"])
        if name == "missing":
            return bool(row.get("gone"))
        if name == "color":
            return row.get("color", "")
        if name == "count":
            return row.get("count", 0)
        if name == "duration":
            return float(row.get("duration") or 0)
        if name == "badge":
            return "" if row["kind"] in GROUPS else Path(row["name"]).suffix[1:].upper()
        if name == "durationText":
            return human_duration(row.get("duration")) if row["kind"] in ("video", "audio") else ""
        if name == "details":
            if row["kind"] in GROUPS:
                return plural(row["count"])
            if row.get("width") and row.get("height"):
                return f"{row['width']} × {row['height']}"
            return human_size(row["size"])
        if name == "progress":
            if row["kind"] != "video" or not row.get("position") or not row.get("duration"):
                return 0.0
            return 1.0 if row.get("finished") else min(row["position"] / row["duration"], 1.0)
        if name == "note":
            stamp = row.get("opened_at")
            return dt.datetime.fromtimestamp(stamp).strftime("%d/%m, %H:%M") if stamp else ""
        return None

    def thumb_of(self, row: dict) -> str:
        """URL of the row's picture, asking the worker for it if it is not ready."""
        source = row.get("cover_row") or (row if "mtime" in row else None)
        if source is None:
            return ""
        target = self._thumbs.path_for(source)
        if target.exists():
            return QUrl.fromLocalFile(str(target)).toString()
        self._thumbs.request(source)
        return ""

    # ----- content -------------------------------------------------------------
    @staticmethod
    def _key(row: dict):
        if row["kind"] in GROUPS:
            return row["kind"], row["path"]
        return row["id"], row.get("opened_at")

    def set_rows(self, rows: list[dict], keep: bool = True) -> None:
        """Change only what differs, so views keep their scroll position."""
        old = [self._key(r) for r in self._rows]
        new = [self._key(r) for r in rows]
        old_set, new_set = set(old), set(new)
        same_order = (keep and [k for k in old if k in new_set] == [k for k in new if k in old_set]
                      and bool(old_set & new_set))
        # Scattered changes (a search narrowing) are cheaper as one reload.
        if same_order and self._runs(old, new_set) + self._runs(new, old_set) <= MAX_RUNS:
            self._remove_missing(new_set)
            self._insert_new(rows, old_set)
            self._rows = list(rows)
            if rows:
                self.dataChanged.emit(self.index(0), self.index(len(rows) - 1))
        else:
            self.beginResetModel()
            self._rows = list(rows)
            self.endResetModel()
        self._index = {}
        for i, row in enumerate(self._rows):
            ids = {row.get("id"), (row.get("cover_row") or {}).get("id")} - {None}
            for media_id in ids:
                self._index.setdefault(media_id, []).append(i)
        self._selected &= set(self._selectable())
        self._anchor = -1
        self.countChanged.emit()
        self.selectionChanged.emit()

    @staticmethod
    def _runs(keys: list, other: set) -> int:
        """Number of separate stretches of keys that are not in `other`."""
        runs, inside = 0, False
        for key in keys:
            missing = key not in other
            runs += missing and not inside
            inside = missing
        return runs

    def _remove_missing(self, keep: set) -> None:
        end = len(self._rows)
        while end > 0:
            if self._key(self._rows[end - 1]) in keep:
                end -= 1
                continue
            start = end - 1
            while start > 0 and self._key(self._rows[start - 1]) not in keep:
                start -= 1
            self.beginRemoveRows(QModelIndex(), start, end - 1)
            del self._rows[start:end]
            self.endRemoveRows()
            end = start

    def _insert_new(self, rows: list[dict], known: set) -> None:
        start = 0
        while start < len(rows):
            if self._key(rows[start]) in known:
                start += 1
                continue
            end = start + 1
            while end < len(rows) and self._key(rows[end]) not in known:
                end += 1
            self.beginInsertRows(QModelIndex(), start, end - 1)
            self._rows[start:start] = rows[start:end]
            self.endInsertRows()
            start = end

    def refresh_item(self, media_id: int, fresh: Callable[[int], dict | None]) -> None:
        rows = self._index.get(media_id)
        if not rows:
            return
        data = fresh(media_id)
        if data is None:
            return
        for i in rows:
            row = self._rows[i]
            if (row.get("cover_row") or {}).get("id") == media_id:
                row["cover_row"] = data
            if row.get("id") == media_id and row["kind"] not in GROUPS:
                row.update(data)
            at = self.index(i)
            self.dataChanged.emit(at, at)

    def rows(self) -> list[dict]:
        return self._rows

    def paths(self, kind: str | None = None) -> list[str]:
        return [r["path"] for r in self._rows if kind is None or r["kind"] == kind]

    def _selectable(self, rows: list[dict] | None = None) -> list[str]:
        """Groups are opened, not selected: file actions never apply to them."""
        return [r["path"] for r in (self._rows if rows is None else rows)
                if r["kind"] not in GROUPS]

    def _count(self) -> int:
        return len(self._rows)

    count = Property(int, _count, notify=countChanged)

    @Slot(int, result="QVariantMap")
    def get(self, i: int) -> dict:
        if not 0 <= i < len(self._rows):
            return {}
        return {name: self._value(self._rows[i], name) for name in ROLES if name != "thumb"}

    # ----- selection -----------------------------------------------------------
    def _notify_selection(self) -> None:
        if self._rows:
            role = Qt.ItemDataRole.UserRole + ROLES.index("selected")
            self.dataChanged.emit(self.index(0), self.index(len(self._rows) - 1), [role])
        self.selectionChanged.emit()

    def _selected_count(self) -> int:
        return len(self._selected)

    selectedCount = Property(int, _selected_count, notify=selectionChanged)

    @Slot(int)
    def toggle(self, i: int) -> None:
        if 0 <= i < len(self._rows) and self._rows[i]["kind"] not in GROUPS:
            self._selected ^= {self._rows[i]["path"]}
            self._anchor = i
            self._notify_selection()

    @Slot(int)
    def selectRange(self, i: int) -> None:
        if not 0 <= i < len(self._rows):
            return
        start = self._anchor if self._anchor >= 0 else i
        low, high = sorted((start, i))
        self._selected |= set(self._selectable(self._rows[low:high + 1]))
        self._notify_selection()

    @Slot()
    def selectAll(self) -> None:
        self._selected = set(self._selectable())
        self._notify_selection()

    @Slot()
    def clearSelection(self) -> None:
        if self._selected:
            self._selected.clear()
            self._anchor = -1
            self._notify_selection()

    @Slot(int, result="QStringList")
    def targets(self, i: int) -> list[str]:
        """Files an action on item i applies to: the selection if i is part of it."""
        if not 0 <= i < len(self._rows):
            return self.selection()
        path = self._rows[i]["path"]
        return self.selection() if path in self._selected else [path]

    @Slot(result="QStringList")
    def selection(self) -> list[str]:
        # History lists a file once per viewing; an action must run once per file.
        return list(dict.fromkeys(r["path"] for r in self._rows if r["path"] in self._selected))
