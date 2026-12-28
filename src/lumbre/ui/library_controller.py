"""Library, search, folders, playlists and file operations for QML."""
from __future__ import annotations

import datetime as dt
import logging
import os
import queue
import threading
import time
from pathlib import Path

from PySide6.QtCore import (Property, QFileSystemWatcher, QObject, Qt, QTimer, QUrl, Signal,
                            Slot)
from PySide6.QtGui import QGuiApplication

from lumbre.core import paths
from lumbre.core.formats import PLAYABLE, kind_of
from lumbre.core.text import fold, human_duration, human_size, is_text, resembling
from lumbre.db.database import Database
from lumbre.library import coverart
from lumbre.library.scanner import scan_folder
from lumbre.library.thumbnails import Thumbnailer
from lumbre.services import fileops, listfile, m3u
from lumbre.ui.models import MediaModel

log = logging.getLogger(__name__)
MAX_WATCHED = 1000
#: Sections that show one kind of file, and may group it by folder.
KIND_SECTIONS = {"videos": "video", "images": "image", "music": "audio"}
LIST_COLOURS = ("#ffb547", "#ef5a6f", "#4cc3ff", "#7bd88f", "#b493ff", "#ff8a4c")


def list_colour(playlist_id: int) -> str:
    return LIST_COLOURS[playlist_id % len(LIST_COLOURS)]


def local_path(value: str) -> str:
    """Accept both file:// URLs from dialogs and plain paths."""
    return QUrl(value).toLocalFile() if value.startswith("file:") else value


class LibraryController(QObject):
    message = Signal(str, bool)  # text, is_error
    foldersChanged = Signal()
    playlistsChanged = Signal()
    scanningChanged = Signal()
    viewChanged = Signal()
    homeChanged = Signal()
    playlistItemsChanged = Signal()
    removedFromList = Signal(str)  # said with an offer to undo it
    filesRemoved = Signal("QStringList")
    fileRenamed = Signal(str, str)
    filesChanging = Signal(list)  # about to be renamed, moved or trashed
    filesSettled = Signal()

    _thumbReady = Signal(int, str)
    _scanFinished = Signal("QVariantMap", "QStringList")
    _batchDone = Signal()

    def __init__(self, db: Database, settings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.db, self.settings = db, settings
        self.thumbnailer = Thumbnailer(db.path, paths.cache_dir(), self._thumbReady.emit)
        self._thumbReady.connect(self._on_thumb, Qt.ConnectionType.QueuedConnection)
        self._scanFinished.connect(self._on_scanned, Qt.ConnectionType.QueuedConnection)

        self.grid = MediaModel(self.thumbnailer, self)
        self.strips = {name: MediaModel(self.thumbnailer, self)
                       for name in ("continue", "played", "videos", "images", "music",
                                    "favorites", "folders")}
        self.lists = MediaModel(self.thumbnailer, self)  # one tile per playlist
        self.items = MediaModel(self.thumbnailer, self)  # the files of the open playlist
        self.queue = MediaModel(self.thumbnailer, self)  # what the player has lined up

        self._section = "videos"
        self._filters = {"text": "", "ext": "", "days": 0, "kind": ""}
        self._directory = ""
        self._playlist_id = 0
        self._view_cache: dict | None = None
        self._similar = False  # the search shows what resembles the words, not what has them
        self._removed: tuple[int, list[tuple[int, str]]] | None = None  # for undoing

        self._stop = threading.Event()
        self._scanner: threading.Thread | None = None
        self._scan_again = False
        self._workers: list[threading.Thread] = []
        self._rewriting: set[str] = set()  # files a background job is writing into
        self._finished: queue.Queue = queue.Queue()
        self._batchDone.connect(self._finish_batches, Qt.ConnectionType.QueuedConnection)

        self._watcher = QFileSystemWatcher(self)
        self._debounce = QTimer(self, singleShot=True, interval=2500)
        self._debounce.timeout.connect(self.rescan)
        self._watcher.directoryChanged.connect(lambda _: self._debounce.start())

    # ----- properties -----------------------------------------------------------
    gridModel = Property(QObject, lambda self: self.grid, constant=True)
    continueModel = Property(QObject, lambda self: self.strips["continue"], constant=True)
    playedModel = Property(QObject, lambda self: self.strips["played"], constant=True)
    recentVideosModel = Property(QObject, lambda self: self.strips["videos"], constant=True)
    recentImagesModel = Property(QObject, lambda self: self.strips["images"], constant=True)
    musicModel = Property(QObject, lambda self: self.strips["music"], constant=True)
    favoritesModel = Property(QObject, lambda self: self.strips["favorites"], constant=True)
    homeFoldersModel = Property(QObject, lambda self: self.strips["folders"], constant=True)
    listsModel = Property(QObject, lambda self: self.lists, constant=True)
    itemsModel = Property(QObject, lambda self: self.items, constant=True)
    queueModel = Property(QObject, lambda self: self.queue, constant=True)

    def _folders(self) -> list:
        return [{**f, "name": Path(f["path"]).name or f["path"],
                 "available": os.path.isdir(f["path"])} for f in self.db.folders()]

    folders = Property("QVariantList", _folders, notify=foldersChanged)

    def _playlists(self) -> list:
        return [{**p, "color": list_colour(p["id"])} for p in self.db.playlists()]

    playlists = Property("QVariantList", _playlists, notify=playlistsChanged)

    def _items_duration(self) -> str:
        seconds = self.items.seconds()
        return human_duration(seconds) if seconds else ""

    itemsDuration = Property(str, _items_duration, notify=playlistItemsChanged)

    def _scanning(self) -> bool:
        return self._scanner is not None

    scanning = Property(bool, _scanning, notify=scanningChanged)

    def _view_key(self) -> str:
        """Which saved preferences (order, shape, grouping) the current page uses."""
        return self._section if self._section in KIND_SECTIONS else "other"

    def _sort_key(self) -> str:
        key = self._view_key()
        return "videos" if key == "other" else key

    def _grouped(self) -> bool:
        return (self._section in KIND_SECTIONS and not self._directory
                and self.settings.get(f"group_{self._section}"))

    def _view(self) -> dict:
        if self._view_cache is None:
            self._view_cache = self._describe_view()
        return self._view_cache

    def _describe_view(self) -> dict:
        key = self._sort_key()
        directory = self._directory
        return {**self._filters, "section": self._section, "directory": directory,
                "directoryName": (os.path.basename(directory) or directory) if directory else "",
                "sort": self.settings.get(f"sort_{key}"),
                "descending": self.settings.get(f"sort_desc_{key}"),
                "mode": self.settings.get(f"view_{self._view_key()}"),
                "modeKey": self._view_key(),
                "grouped": bool(self._section in KIND_SECTIONS
                                and self.settings.get(f"group_{self._section}")),
                "extensions": self.db.extensions(KIND_SECTIONS.get(self._section)),
                "folderMatches": self._folder_matches(), "playlistMatches": self._playlist_matches(),
                "similar": self._similar}

    view = Property("QVariantMap", _view, notify=viewChanged)

    # ----- rows -----------------------------------------------------------------
    def _decorate(self, rows: list[dict]) -> list[dict]:
        """Attach the covers the user chose for single songs and videos."""
        chosen = self.db.covers("media")
        if chosen:
            for row in rows:
                cover = self._cover_row(chosen.get(row["path"]))
                if cover:
                    row["cover_row"] = cover
        return rows

    def _cover_row(self, path: str | None) -> dict | None:
        if not path or not os.path.isfile(path):
            return None
        return self.ensure_media(path)

    def _folder_row(self, path: str, rows: list[dict], custom: str | None,
                    name: str = "") -> dict:
        """A tile for a folder: its chosen cover, else its first picture or video."""
        cover = self._cover_row(custom)
        if cover is None and rows:
            visual = [r for r in rows if r["kind"] != "audio"] or rows
            cover = min(visual, key=lambda r: (os.path.dirname(r["path"]) != path,
                                               fold(r["name"])))
        return {"kind": "folder", "path": path, "id": 0, "count": len(rows), "cover_row": cover,
                "name": name or os.path.basename(path) or path}

    def _albums(self, kind: str) -> list[dict]:
        """One tile per folder that holds files of this kind."""
        groups: dict[str, list[dict]] = {}
        for row in self._filtered(kind):
            groups.setdefault(os.path.dirname(row["path"]), []).append(row)
        covers = self.db.covers("folder")
        names = [os.path.basename(p) or p for p in groups]
        tiles = []
        for path, rows in groups.items():
            name = os.path.basename(path) or path
            if names.count(name) > 1:  # two folders called the same: say where each is
                name = f"{name} ({os.path.basename(os.path.dirname(path))})"
            tile = self._folder_row(path, rows, covers.get(path), name)
            tile["newest"] = max(r.get("taken_at") or r["mtime"] for r in rows)
            tiles.append(tile)
        key = self._sort_key()
        if self.settings.get(f"sort_{key}") == "date":
            tiles.sort(key=lambda t: t["newest"], reverse=self.settings.get(f"sort_desc_{key}"))
        else:
            tiles.sort(key=lambda t: (fold(t["name"]), t["path"]),
                       reverse=self.settings.get(f"sort_desc_{key}"))
        return tiles

    def _subfolder_rows(self, directory: str) -> list[dict]:
        """Folders inside `directory` (or the library's own folders) as tiles."""
        everything = self.db.query()
        covers = self.db.covers("folder")

        def below(path: str) -> list[dict]:
            prefix = path.rstrip(os.sep) + os.sep
            return [r for r in everything if r["path"].startswith(prefix)]

        if not directory:
            found = [f["path"] for f in self.db.folders()]
        else:
            try:
                with os.scandir(directory) as entries:
                    found = sorted((e.path for e in entries if not e.name.startswith(".")
                                    and e.is_dir(follow_symlinks=False)),
                                   key=lambda p: fold(os.path.basename(p)))
            except OSError:
                return []
        tiles = [self._folder_row(path, below(path), covers.get(path)) for path in found]
        return [t for t in tiles if t["count"] or not directory]

    def _options(self) -> dict:
        key = self._sort_key()
        return dict(sort=self.settings.get(f"sort_{key}"),
                    descending=self.settings.get(f"sort_desc_{key}"),
                    text=self._filters["text"], ext=self._filters["ext"],
                    since=time.time() - self._filters["days"] * 86400
                    if self._filters["days"] else None)

    def _filtered(self, kind: str) -> list[dict]:
        return self.db.query(kind=kind, **self._options())

    # ----- views ----------------------------------------------------------------
    @Slot(str, str)
    def show(self, section: str, argument: str = "") -> None:
        if section != self._section:
            self._filters.update(ext="", days=0, kind="")
            if section != "search":
                self._filters["text"] = ""
        directory = argument if section == "folder" or section in KIND_SECTIONS else ""
        same = (section, directory) == (self._section, self._directory)
        if not same:
            self.grid.clearSelection()
        self._section, self._directory = section, directory
        self.refresh(keep=same)

    @Slot(str, "QVariant")
    def setFilter(self, key: str, value: object) -> None:
        if key in ("sort", "descending"):
            name = "sort" if key == "sort" else "sort_desc"
            self.settings.set(f"{name}_{self._sort_key()}", value)
        elif key == "mode":
            self.settings.set(f"view_{self._view_key()}", str(value))
            self._view_cache = None
            self.viewChanged.emit()
            return
        elif key == "grouped":
            if self._section not in KIND_SECTIONS:
                return
            self.settings.set(f"group_{self._section}", bool(value))
        elif key in self._filters:
            self._filters[key] = int(value) if key == "days" else str(value)
        self.refresh(keep=False)

    def _query(self) -> list[dict]:
        section = self._section
        self._similar = False
        if section in KIND_SECTIONS:
            kind = KIND_SECTIONS[section]
            if self._grouped():
                return self._albums(kind)
            if self._directory:
                rows = self.db.query(kind=kind, directory=self._directory, **self._options())
                return [r for r in rows if r["folder_id"] is not None or r["imported"]]
            return self._filtered(kind)
        common = self._options()
        if section == "favorites":
            return self.db.query(favorites=True, kind=self._filters["kind"] or None, **common)
        if section == "search":
            if not (self._filters["text"].strip() or self._filters["ext"] or self._filters["days"]):
                return []
            kind = self._filters["kind"] or None
            rows = self.db.query(kind=kind, **common)
            if not rows and self._filters["text"].strip():
                rows = self._resembling(kind, common)
                self._similar = bool(rows)
            return rows
        if section == "folder":
            if not self._directory:
                return self._subfolder_rows("")
            return (self._subfolder_rows(self._directory)
                    + self.db.query(directory=self._directory,
                                    kind=self._filters["kind"] or None, **common))
        if section == "recent":
            return self.db.recent(limit=200)
        if section == "history":
            return self.db.history()
        return []

    def _resembling(self, kind: str | None, options: dict) -> list[dict]:
        """Nothing has the words as typed: offer what differs by a slip or two."""
        rows = self.db.query(kind=kind, **{**options, "text": ""})
        found = resembling(self._filters["text"], [row["search"] for row in rows])
        return [rows[i] for i in found[:60]]

    @Slot()
    def refresh(self, keep: bool = True) -> None:
        """keep: the view shows the same thing, so stay where the user was."""
        self.grid.set_rows(self._decorate(self._query()), keep)
        self._view_cache = None
        self.viewChanged.emit()

    @Slot()
    def refreshHome(self) -> None:
        newest = dict(sort="date", descending=True)
        for name, rows in (
                ("continue", self.db.continue_watching()),
                ("played", self.db.recent(limit=14)),
                ("videos", self.db.query(kind="video", limit=14, **newest)),
                ("images", self.db.query(kind="image", limit=18, **newest)),
                ("music", self.db.query(kind="audio", limit=14, **newest)),
                ("favorites", self.db.query(favorites=True, limit=14, **newest))):
            self.strips[name].set_rows(self._decorate(rows))
        self.strips["folders"].set_rows(self._subfolder_rows(""))
        self.homeChanged.emit()

    def refresh_all(self) -> None:
        self.refresh()
        self.refreshHome()
        self.foldersChanged.emit()
        self.refreshLists()
        if self._playlist_id:
            self.openPlaylist(self._playlist_id)

    def _folder_matches(self) -> list:
        text = fold(self._filters["text"].strip())
        if self._section != "search" or not text:
            return []
        found = []
        for path in dict.fromkeys([f["path"] for f in self.db.folders()] + self.db.directories()):
            name = os.path.basename(path) or path
            if text in fold(name):
                found.append({"path": path, "name": name})
                if len(found) == 12:
                    break
        return found

    def _playlist_matches(self) -> list:
        text = self._filters["text"].strip()
        return self.db.playlists(text) if self._section == "search" and text else []

    # ----- folders and scanning ---------------------------------------------------
    @Slot(str)
    def addFolder(self, url: str) -> None:
        path = local_path(url)
        if not os.path.isdir(path):
            self.message.emit("Esa carpeta no existe.", True)
            return
        try:
            self.db.add_folder(str(Path(path).resolve()))
        except ValueError as exc:
            self.message.emit(str(exc), True)
            return
        self.foldersChanged.emit()
        self.rescan()

    def covers(self, path: str) -> bool:
        """Is this folder already part of the library?"""
        wanted = Path(path)
        return any(wanted == Path(f["path"]) or Path(f["path"]) in wanted.parents
                   for f in self.db.folders())

    @Slot(int)
    def removeFolder(self, folder_id: int) -> None:
        self.db.remove_folder(folder_id)
        self.message.emit("Carpeta quitada de la biblioteca. Los archivos siguen en tu disco.", False)
        self.refresh_all()
        self._watch([])
        self.rescan()

    @Slot()
    def rescan(self) -> None:
        if self._stop.is_set():
            return  # closing: the database is about to go away
        if self._scanner is not None:
            self._scan_again = True
            return
        self._check_imported()
        folders = [(f["id"], f["path"]) for f in self.db.folders()]
        if not folders:
            return
        self._scanner = threading.Thread(target=self._scan, args=(folders,), daemon=True)
        self.scanningChanged.emit()
        self._scanner.start()

    def _check_imported(self) -> None:
        """Single files have no folder scan: see that they are still there."""
        changed = False
        for row in self.db.imported_files():
            gone = not os.path.isfile(row["path"])
            if gone != bool(row["missing"]):
                self.db.set_missing([row["id"]], gone)
                changed = True
        if changed:
            self.refresh_all()

    def _scan(self, folders: list[tuple[int, str]]) -> None:
        totals = {"added": 0, "removed": 0, "updated": 0, "unreadable": 0,
                  "unavailable": 0, "failed": 0}
        directories: list[str] = []
        db = Database(self.db.path)
        try:
            for folder_id, root in folders:
                try:
                    result = scan_folder(db, folder_id, root, self._stop.is_set)
                except Exception:
                    log.exception("scan failed for %s", root)
                    totals["failed"] += 1
                    continue
                for key in ("added", "removed", "updated", "unreadable"):
                    totals[key] += getattr(result, key)
                totals["unavailable"] += result.unavailable
                for current, names, _ in os.walk(root):
                    names[:] = [n for n in names if not n.startswith(".")]
                    if len(directories) >= MAX_WATCHED or self._stop.is_set():
                        break
                    directories.append(current)
        finally:
            db.close()
            self._scanFinished.emit(totals, directories)

    def _watch(self, directories: list[str]) -> None:
        if self._watcher.directories():
            self._watcher.removePaths(self._watcher.directories())
        if directories and self.settings.get("watch_folders"):
            self._watcher.addPaths(directories)

    def _on_scanned(self, totals: dict, directories: list) -> None:
        if self._stop.is_set():
            return
        self._scanner = None
        self.scanningChanged.emit()
        self._watch(directories)
        if totals["failed"]:
            self.message.emit("No se pudo analizar alguna carpeta.", True)
        elif totals["unreadable"] and totals["added"]:
            self.message.emit(f"{totals['unreadable']} archivos se han omitido: su nombre no es "
                              "texto válido.", True)
        elif totals["added"] or totals["removed"]:
            parts = []
            if totals["added"]:
                parts.append(f"{totals['added']} nuevos")
            if totals["removed"]:
                parts.append(f"{totals['removed']} ya no están")
            self.message.emit("Biblioteca actualizada: " + ", ".join(parts) + ".", False)
        self.refresh_all()
        if self.settings.get("thumbnail_background"):
            for row in self.db.unprobed():
                self.thumbnailer.request(row, priority=1)
        if self._scan_again:
            self._scan_again = False
            self.rescan()

    def _on_thumb(self, media_id: int, _thumb: str) -> None:
        if self._stop.is_set():
            return  # queued before shutdown; the database is gone
        for model in (self.grid, self.lists, self.items, self.queue, *self.strips.values()):
            model.refresh_item(media_id, self.db.get)

    # ----- single media ------------------------------------------------------------
    def ensure_media(self, path: str) -> dict | None:
        """Index row for a file, creating it for files opened from outside."""
        if not is_text(path):
            return None
        row = self.db.get_by_path(path)
        if row:
            return row
        kind = kind_of(path)
        try:
            stat = os.stat(path)
        except OSError:
            return None
        if not kind:
            return None
        folder_id = None
        for folder in self.db.folders():
            if Path(folder["path"]) in Path(path).parents:
                folder_id = folder["id"]
        media_id = self.db.upsert_media(path, kind, stat.st_size, stat.st_mtime,
                                        stat.st_ctime, folder_id)
        return self.db.get(media_id)

    @Slot(str, result=bool)
    def isFavorite(self, path: str) -> bool:
        row = self.db.get_by_path(path)
        return bool(row and row["favorite"])

    @Slot("QStringList")
    def toggleFavorite(self, targets: list[str]) -> None:
        rows = [r for r in (self.ensure_media(p) for p in targets) if r]
        if not rows:
            return
        value = not all(r["favorite"] for r in rows)
        for row in rows:
            self.db.set_favorite(row["id"], value)
        self.refresh_all()

    # ----- file operations ------------------------------------------------------------
    @Slot(str, str, result=bool)
    def renameFile(self, path: str, name: str) -> bool:
        if path in self._rewriting:
            self.message.emit("Espera a que termine de guardarse la carátula.", True)
            return False
        self.filesChanging.emit([path])
        try:
            target = str(fileops.rename(path, name))
        except (fileops.FileOpError, OSError) as exc:
            self.message.emit(str(exc), True)
            self.filesSettled.emit()
            return False
        if target != path:
            self.db.rename_media(path, target)
            self.fileRenamed.emit(path, target)
            self.refresh_all()
        self.filesSettled.emit()
        return True

    def _batch(self, targets: list[str], action, verb: tuple[str, str], moved: bool,
               background: str = "", rewritten: bool = False) -> None:
        busy = self._rewriting.intersection(targets)
        if busy and (moved or rewritten):
            self.message.emit("Espera a que termine de guardarse la carátula.", True)
            return
        if rewritten:
            self._rewriting.update(targets)
        if moved or rewritten:
            self.filesChanging.emit(list(targets))

        def work() -> None:
            results = []
            for path in targets:
                try:
                    results.append((path, action(path), None))
                except (fileops.FileOpError, OSError) as exc:
                    results.append((path, None, str(exc)))
            self._finished.put((results, verb, moved, rewritten))

        if not background:
            work()
            self._finish_batches()
            return

        def run() -> None:
            work()
            self._batchDone.emit()

        self.message.emit(background, False)
        # Not a daemon: closing the app waits, so no file is left half copied.
        worker = threading.Thread(target=run, name="files")
        self._workers = [w for w in self._workers if w.is_alive()] + [worker]
        worker.start()

    def _finish_batches(self) -> None:
        while not self._finished.empty():
            results, verb, moved, rewritten = self._finished.get()
            done, errors, gone = 0, [], []
            for path, result, error in results:
                if error:
                    errors.append(error)
                    continue
                done += 1
                if rewritten:  # the file carries the picture itself now
                    self.db.set_cover("media", path, None)
                    self.file_changed(path)
                if moved and result and str(result) != path:
                    self.db.rename_media(path, str(result))
                    self.fileRenamed.emit(path, str(result))
                elif moved and result is None:
                    self.db.delete_media(path)
                    gone.append(path)
            if gone:
                self.filesRemoved.emit(gone)
            if errors:
                more = f" (y {len(errors) - 1} errores más)" if len(errors) > 1 else ""
                self.message.emit(errors[0] + more, True)
            elif done and rewritten:
                self.message.emit("Carátula guardada dentro del archivo: ya viaja con él.", False)
            elif done:
                noun = "archivo" if done == 1 else "archivos"
                self.message.emit(f"{done} {noun} {verb[done > 1]}.", False)
            if rewritten:
                self._rewriting.difference_update(path for path, _, _ in results)
            if moved or rewritten:
                self.filesSettled.emit()
            self.refresh_all()
            self.rescan()

    @Slot("QStringList", str)
    def copyFiles(self, targets: list[str], url: str) -> None:
        folder = local_path(url)
        self._batch(targets, lambda p: fileops.copy_to(p, folder),
                    ("copiado", "copiados"), moved=False, background="Copiando…")

    @Slot("QStringList", str)
    def moveFiles(self, targets: list[str], url: str) -> None:
        folder = local_path(url)
        self._batch(targets, lambda p: fileops.move_to(p, folder),
                    ("movido", "movidos"), moved=True, background="Moviendo…")

    @Slot("QStringList")
    def trashFiles(self, targets: list[str]) -> None:
        self._batch(targets, fileops.trash,
                    ("enviado a la papelera", "enviados a la papelera"), moved=True)

    @Slot(str)
    def reveal(self, path: str) -> None:
        try:
            fileops.reveal(path)
        except fileops.FileOpError as exc:
            self.message.emit(str(exc), True)

    @Slot("QStringList")
    def copyPaths(self, targets: list[str]) -> None:
        QGuiApplication.clipboard().setText("\n".join(targets))
        self.message.emit("Ruta copiada." if len(targets) == 1 else "Rutas copiadas.", False)

    @Slot()
    def clearHistory(self) -> None:
        self.db.clear_history()
        self.message.emit("Historial y posiciones de reproducción borrados.", False)
        self.refresh_all()

    @Slot(str, result=str)
    def coverUrl(self, path: str) -> str:
        """Picture for one file: the chosen cover, else its thumbnail."""
        row = self.db.get_by_path(path)
        if not row:
            return ""
        return self.grid.thumb_of(self._decorate([row])[0])

    def file_changed(self, path: str) -> None:
        """The contents were rewritten: note the new size and drop the old picture."""
        row = self.db.get_by_path(path)
        try:
            stat = os.stat(path)
        except OSError:
            return
        if row:
            self.db.upsert_media(path, row["kind"], stat.st_size, stat.st_mtime,
                                 stat.st_ctime, row["folder_id"])
            self.refresh_all()

    def file_added(self, path: str) -> None:
        """A file Lumbre made: it belongs in the library like its original."""
        row = self.ensure_media(path)
        if row and row["folder_id"] is None:
            self.db.set_imported(row["id"])
        self.refresh_all()

    # ----- single files the user brought in ----------------------------------
    @Slot("QStringList")
    def importFiles(self, urls: list[str]) -> None:
        added = 0
        for url in urls:
            row = self.ensure_media(os.path.abspath(local_path(url)))
            if row:
                self.db.set_imported(row["id"])
                added += 1
        if added:
            noun = "archivo añadido" if added == 1 else "archivos añadidos"
            self.message.emit(f"{added} {noun} a la biblioteca.", False)
            self.refresh_all()
        else:
            self.message.emit("No se ha podido añadir ningún archivo.", True)

    @Slot(str, result=bool)
    def isImported(self, path: str) -> bool:
        row = self.db.get_by_path(path)
        return bool(row and row["imported"] and row["folder_id"] is None)

    @Slot("QStringList")
    def removeFromLibrary(self, targets: list[str]) -> None:
        for path in targets:
            if self.isImported(path):
                self.db.set_imported(self.db.get_by_path(path)["id"], False)
        self.message.emit("Quitado de la biblioteca. El archivo sigue en tu disco.", False)
        self.refresh_all()

    # ----- covers --------------------------------------------------------------
    @Slot(str, str, result=bool)
    def hasCover(self, scope: str, key: str) -> bool:
        return self.db.cover(scope, key) is not None

    @Slot(str, str, str)
    def setCover(self, scope: str, key: str, url: str) -> None:
        """scope: "folder", "playlist" or "media"; url: the picture or video to use."""
        path = os.path.abspath(local_path(url))
        if kind_of(path) not in ("image", "video") or not self.ensure_media(path):
            self.message.emit("Elige una imagen o un vídeo como portada.", True)
            return
        self.db.set_cover(scope, key, path)
        hint = (" Para que viaje con el archivo, abre ⋯ y pulsa «Guardar carátula en el "
                "archivo»." if scope == "media" and coverart.can_embed(key) else "")
        self.message.emit("Portada cambiada." + hint, False)
        self.refresh_all()

    @Slot(str, str)
    def clearCover(self, scope: str, key: str) -> None:
        self.db.set_cover(scope, key, None)
        self.message.emit("Portada automática.", False)
        self.refresh_all()

    @Slot(str)
    def useAsFolderCover(self, path: str) -> None:
        self.setCover("folder", os.path.dirname(path), path)

    @Slot(str, result=str)
    def suggestedCoverUrl(self, path: str) -> str:
        source = Path(path)
        return QUrl.fromLocalFile(str(source.with_name(f"{source.stem} (carátula).jpg"))).toString()

    @Slot(str, str)
    def saveCoverImage(self, path: str, url: str) -> None:
        target = Path(local_path(url))
        if target.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            target = target.with_name(target.name + ".jpg")
            if os.path.lexists(target):
                self.message.emit(f"Ya existe {target.name}: elige otro nombre.", True)
                return
        try:
            if self.db.cover("media", path):
                picture = self._chosen_picture(path)
            else:
                picture = coverart.full_cover(path, kind_of(path) or "")
            if picture is None:
                self.message.emit("Este archivo no lleva carátula guardada dentro.", True)
                return
            picture.convert("RGB").save(target, quality=95)
        except Exception as exc:
            log.warning("could not save the cover of %s: %s", path, exc)
            self.message.emit("No se pudo guardar la carátula.", True)
            return
        self.message.emit(f"Carátula guardada en {target.name}.", False)

    def _chosen_picture(self, path: str):
        """The cover the user chose for a file, or None if it cannot be had."""
        chosen = self.db.cover("media", path)
        row = self._cover_row(chosen)
        if not row:
            return None
        if row["kind"] == "image":
            from lumbre.images import loader

            return loader.load(chosen, 8192)[0]
        thumb = self.thumbnailer.path_for(row)
        if not thumb.exists():
            return None
        from PIL import Image

        with Image.open(thumb) as img:
            return img.convert("RGB")

    @Slot(str, result=bool)
    def canEmbedCover(self, path: str) -> bool:
        return coverart.can_embed(path)

    @Slot(str)
    def embedCover(self, path: str) -> None:
        """Put the chosen cover inside the file, so that it travels with it."""
        try:
            picture = self._chosen_picture(path)
        except Exception as exc:
            log.warning("could not read the cover chosen for %s: %s", path, exc)
            picture = None
        if picture is None:
            self.message.emit("La carátula elegida no está disponible. Elígela otra vez.", True)
            return

        def write(target: str) -> str:
            coverart.embed(target, picture)
            return target

        self._batch([path], write, ("", ""), moved=False, rewritten=True,
                    background="Guardando la carátula…")

    # ----- properties of one file ----------------------------------------------
    @Slot(str, result="QVariantList")
    def describeFile(self, path: str) -> list:
        row = self.db.get_by_path(path) or {}
        rows = [("Nombre", Path(path).name), ("Carpeta", os.path.dirname(path))]
        if row.get("title"):
            rows.append(("Título", row["title"]))
        if row.get("artist"):
            rows.append(("Artista", row["artist"]))
        try:
            stat = os.stat(path)
            rows += [("Tamaño", human_size(stat.st_size)),
                     ("Modificado", self.formatDate(stat.st_mtime))]
        except OSError:
            rows.append(("Estado", "El archivo ya no está en esa carpeta"))
        if row.get("duration") and row.get("kind") != "image":
            rows.append(("Duración", human_duration(row["duration"])))
        if row.get("width") and row.get("height"):
            rows.append(("Resolución", f"{row['width']} × {row['height']}"))
        names = [p["name"] for p in self.listsFor([path]) if p["all"]]
        if names:
            rows.append(("En las listas", ", ".join(names)))
        return [{"label": k, "value": v} for k, v in rows]

    # ----- playlists --------------------------------------------------------------
    def _rows_for(self, paths: list[str]) -> list[dict]:
        """One row per path, in order; files that have gone keep their place."""
        rows = []
        for path in paths:
            there = os.path.isfile(path)
            row = self.ensure_media(path) if there else self.db.get_by_path(path)
            if row is None:
                row = {"id": 0, "path": path, "name": Path(path).name,
                       "kind": kind_of(path) or "video", "size": 0}
            rows.append({**row, "gone": not there})
        return self._decorate(rows)

    def show_queue(self, paths: list[str]) -> None:
        self.queue.set_rows(self._rows_for(paths), keep=False)

    @Slot()
    def refreshLists(self) -> None:
        chosen = self.db.covers("playlist")
        tiles = []
        for info in self.db.playlists():
            paths = self.db.playlist_paths(info["id"])
            cover = self._cover_row(chosen.get(str(info["id"])))
            if cover is None:
                for path in paths:
                    cover = self._cover_row(path)
                    if cover:
                        own = self.db.cover("media", path)
                        cover = self._cover_row(own) or cover
                        break
            tiles.append({"kind": "playlist", "path": f"playlist:{info['id']}", "id": 0,
                          "playlist": info["id"], "name": info["name"], "count": len(paths),
                          "color": list_colour(info["id"]), "cover_row": cover})
        self.lists.set_rows(tiles)
        self.playlistsChanged.emit()

    @Slot(int)
    def openPlaylist(self, playlist_id: int) -> None:
        self._playlist_id = playlist_id
        self.items.set_rows(self._rows_for(self.db.playlist_paths(playlist_id)), keep=False)
        self.playlistItemsChanged.emit()

    @Slot(str, result=str)
    def kindOf(self, path: str) -> str:
        return kind_of(path) or "video"

    @Slot("QStringList", result="QVariantList")
    def listsFor(self, targets: list[str]) -> list:
        """Every list, saying whether it already holds all or some of these files."""
        found = []
        for info in self.db.playlists():
            inside = set(self.db.playlist_paths(info["id"]))
            hits = sum(path in inside for path in targets)
            found.append({"id": info["id"], "name": info["name"], "count": info["count"],
                          "color": list_colour(info["id"]), "some": hits > 0,
                          "all": bool(targets) and hits == len(targets)})
        return found

    def _save_playlist(self, playlist_id: int, items: list[str]) -> None:
        self.db.set_playlist_paths(playlist_id, items)
        self.refreshLists()
        if playlist_id == self._playlist_id:
            self.openPlaylist(playlist_id)

    @Slot(str, "QStringList", result=int)
    def createPlaylist(self, name: str, targets: list[str]) -> int:
        try:
            playlist_id = self.db.create_playlist(name)
        except ValueError as exc:
            self.message.emit(str(exc), True)
            return 0
        for path in targets:
            self.ensure_media(path)
        self._save_playlist(playlist_id, list(targets))
        return playlist_id

    @Slot(int, str)
    def renamePlaylist(self, playlist_id: int, name: str) -> None:
        try:
            self.db.rename_playlist(playlist_id, name)
        except ValueError as exc:
            self.message.emit(str(exc), True)
        self.refreshLists()

    @Slot(int)
    def deletePlaylist(self, playlist_id: int) -> None:
        self.db.delete_playlist(playlist_id)
        if playlist_id == self._playlist_id:
            self._playlist_id = 0
            self.items.set_rows([], keep=False)
            self.playlistItemsChanged.emit()
        self.refreshLists()

    def _list_name(self, playlist_id: int) -> str:
        return next((p["name"] for p in self.db.playlists() if p["id"] == playlist_id), "")

    @Slot(int, "QStringList")
    def addToPlaylist(self, playlist_id: int, targets: list[str]) -> None:
        current = self.db.playlist_paths(playlist_id)
        name = self._list_name(playlist_id)
        new = [p for p in dict.fromkeys(targets) if p not in current]
        repeated = len(dict.fromkeys(targets)) - len(new)
        if not new:
            what = "Ya está" if repeated == 1 else "Ya están"
            self.message.emit(f"{what} en «{name}»: no se añade otra vez.", True)
            return
        for path in new:
            self.ensure_media(path)
        self._save_playlist(playlist_id, current + new)
        note = f" {repeated} ya estaban y no se han repetido." if repeated else ""
        self.message.emit(f"Añadido a «{name}».{note}", False)

    @Slot(int, int)
    def removeFromPlaylist(self, playlist_id: int, index: int) -> None:
        items = self.db.playlist_paths(playlist_id)
        if 0 <= index < len(items):
            self._take_out(playlist_id, items, [index])

    @Slot(int, "QStringList")
    def removePathsFromPlaylist(self, playlist_id: int, targets: list[str]) -> None:
        items = self.db.playlist_paths(playlist_id)
        indexes = [i for i, path in enumerate(items) if path in targets]
        if indexes:
            self._take_out(playlist_id, items, indexes)

    def _take_out(self, playlist_id: int, items: list[str], indexes: list[int]) -> None:
        self._removed = (playlist_id, [(i, items[i]) for i in indexes])
        self._save_playlist(playlist_id, [p for i, p in enumerate(items) if i not in indexes])
        what = "Quitado" if len(indexes) == 1 else f"{len(indexes)} quitados"
        self.removedFromList.emit(f"{what} de «{self._list_name(playlist_id)}».")

    @Slot()
    def undoRemove(self) -> None:
        """Put back what the last removal from a list took out, each where it was."""
        if not self._removed:
            return
        (playlist_id, taken), self._removed = self._removed, None
        if not any(p["id"] == playlist_id for p in self.db.playlists()):
            return
        items = self.db.playlist_paths(playlist_id)
        for index, path in taken:  # in ascending order, so every place is right again
            if path not in items:
                items.insert(index, path)
        self._save_playlist(playlist_id, items)

    @Slot(int, int, int)
    def moveInPlaylist(self, playlist_id: int, source: int, target: int) -> None:
        items = self.db.playlist_paths(playlist_id)
        if 0 <= source < len(items) and 0 <= target < len(items) and source != target:
            items.insert(target, items.pop(source))
            self._save_playlist(playlist_id, items)

    @Slot(str)
    def importPlaylist(self, url: str) -> None:
        source = local_path(url)
        try:
            if Path(source).suffix.lower() in (".m3u", ".m3u8"):
                name = Path(source).stem
                found, skipped = m3u.read(source)
            else:
                name, found, skipped = listfile.read(source, self.db.find_by_name)
        except (OSError, ValueError) as exc:
            self.message.emit(f"No se pudo leer la lista: {exc}", True)
            return
        if not found:
            self.message.emit("No se encontró en este equipo ningún archivo de la lista. "
                              "Añade primero la carpeta que los tiene.", True)
            return
        self.createPlaylist(name, found)
        note = f" {skipped} no se encontraron." if skipped else ""
        self.message.emit(f"Lista importada con {len(found)} archivos.{note}", bool(skipped))

    @Slot(int, result=str)
    def suggestedListName(self, playlist_id: int) -> str:
        safe = "".join(c for c in self._list_name(playlist_id) if c not in '<>:"/\\|?*').strip(" .")
        return QUrl.fromLocalFile(str(Path.home() / f"{safe or 'lista'}.lumbre")).toString()

    @Slot(int, str)
    def exportPlaylist(self, playlist_id: int, url: str) -> None:
        target = local_path(url)
        paths_ = self.db.playlist_paths(playlist_id)
        try:
            if Path(target).suffix.lower() in (".m3u", ".m3u8"):
                saved = m3u.write(target, paths_)
            else:
                saved = listfile.write(target, self._list_name(playlist_id), paths_)
        except OSError as exc:
            self.message.emit(f"No se pudo guardar la lista: {exc.strerror}", True)
            return
        self.message.emit(f"Lista guardada en {saved.name}.", False)

    @Slot(float, result=str)
    def formatDate(self, stamp: float) -> str:
        return dt.datetime.fromtimestamp(stamp).strftime("%d/%m/%Y")

    def shutdown(self) -> None:
        for worker in self._workers:
            worker.join()  # let a copy or move finish, then record it
        self._finish_batches()
        self._stop.set()
        self._debounce.stop()
        if self._scanner is not None:
            self._scanner.join(timeout=10)
        self.thumbnailer.stop()
