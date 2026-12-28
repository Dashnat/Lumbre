"""Navigation and the glue between library, player and viewer."""
from __future__ import annotations

import os
import random
from pathlib import Path

from PySide6.QtCore import Property, QObject, Qt, QUrl, Signal, Slot

from lumbre.core.formats import (AUDIO_EXTENSIONS, IMAGE_EXTENSIONS, PLAYABLE,
                                 VIDEO_EXTENSIONS, kind_of)
from lumbre.core.text import fold, is_text
from lumbre.ui.library_controller import local_path

SECTIONS = ("home", "videos", "images", "music", "folders", "favorites", "recent",
            "playlists", "history", "themes", "settings", "search")


class AppController(QObject):
    toast = Signal(str, bool)
    pageChanged = Signal()
    leaving = Signal()  # the page on screen is about to change: note where it was

    def __init__(self, library, player, viewer, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.library, self.player, self.viewer = library, player, viewer
        self._page, self._argument = "home", ""
        self._stack: list[tuple[str, str]] = []
        self._returning = False  # the page was reached with "back"
        for source in (library, player, viewer):
            source.message.connect(self.toast)
        library.filesChanging.connect(player.release_files)
        library.filesSettled.connect(player.files_settled)
        library.filesRemoved.connect(player.files_removed)
        library.filesRemoved.connect(viewer.files_removed)
        library.fileRenamed.connect(player.file_renamed)
        library.fileRenamed.connect(viewer.file_renamed)
        viewer.saved.connect(viewer.on_saved, Qt.ConnectionType.QueuedConnection)
        player.opened.connect(lambda: self._enter("player"))
        viewer.opened.connect(lambda: self._enter("viewer"))
        player.closed.connect(lambda: self._leave("player"))
        viewer.closed.connect(lambda: self._leave("viewer"))

    page = Property(str, lambda self: self._page, notify=pageChanged)
    argument = Property(str, lambda self: self._argument, notify=pageChanged)
    canGoBack = Property(bool, lambda self: bool(self._stack), notify=pageChanged)
    returning = Property(bool, lambda self: self._returning, notify=pageChanged)

    def _set(self, page: str, argument: str) -> None:
        self._page, self._argument = page, argument
        if page == "home":
            self.library.refreshHome()
        elif page == "folders":
            self.library.show("folder", argument)
        elif page == "playlists":
            self.library.refreshLists()
            if argument:
                self.library.openPlaylist(int(argument))
        elif page in SECTIONS and page not in ("settings", "themes"):
            self.library.show(page, argument)
        self.pageChanged.emit()

    def _enter(self, page: str) -> None:
        if self._page in ("player", "viewer"):
            if self._page != page:
                leaving = self._page
                self._page = page  # keep the history entry we came from
                if leaving == "viewer":
                    self.viewer.close()
                else:
                    self.player.leave()
        else:
            self._stack.append((self._page, self._argument))
        if page == "viewer" and self.player.state.value("kind") == "video":
            self.player.pause()  # a video must not sound behind a photo; music goes on
        self._page, self._argument = page, ""
        self._returning = False
        self.pageChanged.emit()

    def _leave(self, page: str) -> None:
        if self._page == page:
            self._pop()

    def _pop(self) -> None:
        page, argument = self._stack.pop() if self._stack else ("home", "")
        self.leaving.emit()
        self._returning = True
        self._set(page, argument)

    @Slot(str)
    @Slot(str, str)
    def navigate(self, page: str, argument: str = "") -> None:
        if page not in SECTIONS or (page, argument) == (self._page, self._argument):
            return
        previous = self._page
        again = lambda: self.navigate(page, argument)
        if previous == "viewer" and self.viewer.hold(again):
            return
        if previous == "player" and self.player.hold(again):
            return
        if previous == "viewer":
            # leave the viewer's own history entry behind, not the viewer itself
            self._page = "home"
            self.viewer.close()
        elif previous == "player":
            # on the way to Settings, the notice that offers to go there makes no sense
            self.player.leave(quiet=page == "settings")
        else:
            self._stack.append((self._page, self._argument))
        del self._stack[:-50]
        self.leaving.emit()
        self._returning = False
        self._set(page, argument)

    @Slot()
    def back(self) -> None:
        if self._page == "player":
            if self.player.hold(self.back):
                return
            self.player.leave()
        elif self._page == "viewer" and self.viewer.state.value("active"):
            self.viewer.close()
            return
        self._pop()

    @Slot()
    def showPlayer(self) -> None:
        """Back to what is loaded in the bar at the bottom."""
        if self._page == "player" or not self.player.state.value("active"):
            return
        if self.viewer.hold(self.showPlayer):
            return
        self.player.enter()
        self._enter("player")

    # ----- opening ------------------------------------------------------------------
    @staticmethod
    def _siblings(path: str) -> list[str]:
        kind = kind_of(path)
        try:
            with os.scandir(Path(path).parent) as entries:
                found = [e.path for e in entries
                         if not e.name.startswith(".") and kind_of(e.name) == kind
                         and is_text(e.path) and e.is_file()]
        except OSError:
            return [path]
        found.sort(key=lambda p: fold(Path(p).name))
        return found if path in found else [path]

    def _open(self, files: list[str], index: int) -> None:
        if self.viewer.hold(lambda: self._open(files, index)):
            return
        target = files[index]
        kind = kind_of(target)
        if kind is None:
            self.toast.emit(f"Formato no compatible: {Path(target).name}", True)
            return
        # videos and songs share one queue; pictures are browsed on their own
        if kind in PLAYABLE:
            same = [f for f in files if kind_of(f) in PLAYABLE]
            self.player.open(same, same.index(target))
        else:
            if self.player.hold(lambda: self._open(files, index)):
                return  # picture changes of the video being left: ask first
            same = [f for f in files if kind_of(f) == kind]
            self.viewer.open(same, same.index(target))

    @Slot("QStringList")
    def openFiles(self, urls: list[str]) -> None:
        """From the file dialog, drag and drop or the command line."""
        files = [os.path.abspath(local_path(u)) for u in urls]
        folders = [f for f in files if os.path.isdir(f)]
        for folder in folders:
            self.openFolder(folder)
        files = [f for f in files if f not in folders]
        unreadable = [f for f in files if not is_text(f)]
        files = [f for f in files if is_text(f)]
        if unreadable:
            self.toast.emit("Un nombre de archivo no es texto válido. Cámbiale el nombre para abrirlo.",
                            True)
        missing = [f for f in files if not os.path.isfile(f)]
        files = [f for f in files if f not in missing]
        if missing:
            self.toast.emit(f"No se encuentra: {Path(missing[0]).name}", True)
        supported = [f for f in files if kind_of(f)]
        if files and not supported:
            self.toast.emit(f"Formato no compatible: {Path(files[0]).name}", True)
        if not supported:
            return
        songs = [f for f in supported if kind_of(f) == "audio" and not self.library.covers(f)]
        if songs:  # music brought in goes straight to the Music section
            self.library.importFiles(songs)
        if len(supported) == 1:
            only = supported[0]
            supported = self._siblings(only) if supported == files[:1] else supported
            self._open(supported, supported.index(only) if only in supported else 0)
        else:
            self._open(supported, 0)

    @Slot(str)
    def openFolder(self, url: str) -> None:
        """Add a folder to the library (if it is not there yet) and show what it holds."""
        path = local_path(url)
        if not os.path.isdir(path):
            self.toast.emit("Esa carpeta no existe.", True)
            return
        resolved = str(Path(path).resolve())
        if not self.library.covers(resolved):
            self.library.addFolder(resolved)
        self.navigate("folders", resolved)

    @Slot(QObject, int)
    def openFrom(self, model, index: int) -> None:
        """Open an item of a grid; its neighbours become the playlist."""
        rows = model.rows()
        if not 0 <= index < len(rows):
            return
        row = rows[index]
        if row["kind"] == "folder":
            section = self._page if self._page in ("videos", "images", "music") else "folders"
            self.navigate(section, row["path"])
        elif row["kind"] == "playlist":
            self.navigate("playlists", str(row["playlist"]))
        elif not os.path.isfile(row["path"]):
            self.toast.emit("El archivo ya no existe. Actualiza la biblioteca.", True)
        else:
            files = [r["path"] for r in rows if r["kind"] not in ("folder", "playlist")]
            self._open(files, files.index(row["path"]))

    @Slot(int, int)
    def openPlaylist(self, playlist_id: int, index: int) -> None:
        files = self.library.db.playlist_paths(playlist_id)
        if 0 <= index < len(files):
            self._open(files, index)

    @Slot(int, bool)
    def playPlaylist(self, playlist_id: int, shuffled: bool = False) -> None:
        """Play a list from its start (or at random); a list of photos is shown instead."""
        files = [f for f in self.library.db.playlist_paths(playlist_id) if os.path.isfile(f)]
        playable = [f for f in files if kind_of(f) in PLAYABLE]
        if not files:
            self.toast.emit("La lista no tiene archivos que abrir.", True)
            return
        if bool(self.player.state.value("shuffle")) != shuffled:
            self.player.toggleShuffle()
        pool = playable or files
        self._open(pool, random.randrange(len(pool)) if shuffled else 0)

    @Slot(int, bool)
    def playRows(self, start: int, shuffled: bool = False) -> None:
        """"Play all" on the current grid."""
        files = [r["path"] for r in self.library.grid.rows()
                 if r["kind"] in PLAYABLE and os.path.isfile(r["path"])]
        if not files:
            self.toast.emit("Aquí no hay nada que reproducir.", True)
            return
        if bool(self.player.state.value("shuffle")) != shuffled:
            self.player.toggleShuffle()
        self._open(files, random.randrange(len(files)) if shuffled else start % len(files))

    nameFilters = Property("QStringList", lambda self: [
        "Vídeos, música e imágenes (" + " ".join(
            f"*{e}" for e in sorted(VIDEO_EXTENSIONS | AUDIO_EXTENSIONS | IMAGE_EXTENSIONS)) + ")",
        "Todos los archivos (*)"], constant=True)
    musicFilters = Property("QStringList", lambda self: [
        "Música (" + " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS)) + ")",
        "Todos los archivos (*)"], constant=True)

    @Slot(str, result=str)
    def toUrl(self, path: str) -> str:
        return QUrl.fromLocalFile(path).toString()
