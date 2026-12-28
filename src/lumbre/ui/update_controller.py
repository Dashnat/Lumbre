"""The update notice: look for a newer version, download it, and install it on closing."""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from lumbre.services import updater

log = logging.getLogger(__name__)


class UpdateController(QObject):
    changed = Signal()
    offered = Signal()  # show the notice
    closeRequested = Signal()  # downloaded: close the window so it can be put in place
    message = Signal(str, bool)

    _checked = Signal(object, str, bool)  # release, problem, asked for by hand
    _progressed = Signal(float)
    _downloaded = Signal(object, str)  # unpacked program, problem

    def __init__(self, settings, parent: QObject | None = None, *, build: int | None = None,
                 folder: Path | None = None, base: str | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        # the build only says that this is a packaged program; versions say which is newer
        self._build = updater.current_build() if build is None else build
        self._version = updater.current_version()
        self._folder = updater.installed_folder() if folder is None else folder
        self._base = updater.releases_url() if base is None else base
        # idle | checking | current | available | downloading | ready | error
        self._status, self._problem = "idle", ""
        self._release: updater.Release | None = None
        self._program: Path | None = None
        self._progress = 0.0
        self._cancel = threading.Event()
        self._closed = False
        self._checked.connect(self._on_checked)
        self._progressed.connect(self._on_progress)
        self._downloaded.connect(self._on_downloaded)

    supported = Property(bool, lambda self: self._build > 0 and self._folder is not None,
                         constant=True)
    build = Property(int, lambda self: self._build, constant=True)
    version = Property(str, lambda self: self._version, constant=True)
    status = Property(str, lambda self: self._status, notify=changed)
    problem = Property(str, lambda self: self._problem, notify=changed)
    progress = Property(float, lambda self: self._progress, notify=changed)
    newVersion = Property(str, lambda self: self._release.version if self._release else "",
                          notify=changed)
    sizeMb = Property(int, lambda self: round(self._release.size / 1e6) if self._release else 0,
                      notify=changed)

    def _set(self, status: str, problem: str = "") -> None:
        self._status, self._problem = status, problem
        self.changed.emit()

    def start(self) -> None:
        """Once, when the program opens."""
        if not self.supported:
            return
        updater.clean_up(self._folder)
        if self.settings.get("check_updates"):
            self._look(False)

    @Slot()
    def check(self) -> None:
        self._look(True)

    def _look(self, by_hand: bool) -> None:
        if not self.supported or self._status in ("checking", "downloading", "ready"):
            return
        self._set("checking")
        threading.Thread(target=self._ask, args=(by_hand,), daemon=True, name="update").start()

    def _ask(self, by_hand: bool) -> None:
        release, problem = None, ""
        try:
            release = updater.latest(self._base)
        except updater.UpdateError as exc:
            problem = str(exc)
        except Exception:  # a failed check must never take anything else down
            log.exception("update check failed")
            problem = "No se pudo comprobar."
        if not self._closed:
            self._checked.emit(release, problem, by_hand)

    def _on_checked(self, release, problem: str, by_hand: bool) -> None:
        if problem:
            log.info("update check: %s", problem)
            # nobody asked: stay quiet and try again the next time
            self._set("error", problem) if by_hand else self._set("idle")
        elif release is None:
            self._set("current", "Todavía no hay ninguna descarga publicada.")
        elif not updater.newer(release.version, self._version):
            self._set("current")
        else:
            self._release = release
            self._set("available")
            self.offered.emit()

    @Slot()
    def offer(self) -> None:
        if self._status == "available":
            self.offered.emit()

    @Slot()
    def install(self) -> None:
        if self._status != "available":
            return
        if not updater.writable(self._folder):
            self._set("available", "Lumbre no puede escribir en su carpeta. Muévela a otra (por "
                                   "ejemplo, Documentos) y vuelve a intentarlo.")
            return
        self._cancel.clear()
        self._progress = 0.0
        self._set("downloading")
        threading.Thread(target=self._fetch, args=(self._release,), daemon=True,
                         name="update").start()

    def _fetch(self, release) -> None:
        shown = [0]

        def progress(fraction: float) -> None:
            if int(fraction * 100) > shown[0]:
                shown[0] = int(fraction * 100)
                self._progressed.emit(fraction)

        program, problem = None, ""
        try:
            archive = updater.download(release, self._base, updater.staging_folder(), progress,
                                       self._cancel.is_set)
            program = updater.unpack(archive)
        except updater.Cancelled:
            pass
        except updater.UpdateError as exc:
            problem = str(exc)
        except Exception:
            log.exception("update download failed")
            problem = "No se pudo descargar la versión nueva."
        if not self._closed:
            self._downloaded.emit(program, problem)

    def _on_progress(self, fraction: float) -> None:
        self._progress = fraction
        self.changed.emit()

    def _on_downloaded(self, program, problem: str) -> None:
        if problem:
            self._set("available", problem)  # still there to be tried again
        elif program is None or self._cancel.is_set():
            self._set("available")
        else:
            self._program = program
            self._set("ready")
            self.closeRequested.emit()

    @Slot()
    def cancel(self) -> None:
        self._cancel.set()

    @Slot()
    def postpone(self) -> None:
        """The window refused to close: nothing is installed behind the person's back."""
        if self._status == "ready":
            self._program = None
            self._set("available")
            self.message.emit("La actualización no se ha instalado. Puedes hacerlo desde "
                              "Configuración.", False)

    def launch(self) -> None:
        """The very last thing before the program ends."""
        self._closed = True
        self._cancel.set()
        if self._program is None or self._status != "ready":
            return
        try:
            updater.start_install(self._program, self._folder, os.getpid())
        except OSError:
            log.exception("could not start the update")
