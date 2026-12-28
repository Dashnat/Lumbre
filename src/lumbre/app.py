"""Start-up and shutdown."""
from __future__ import annotations

import argparse
import locale
import logging
import os
import sys
from pathlib import Path

from lumbre import __version__

QML_DIR = Path(__file__).parent / "ui" / "qml"
FONT_DIR = Path(__file__).parent / "ui" / "assets" / "fonts"
ICON = Path(__file__).parent / "ui" / "assets" / "lumbre.png"


class Application:
    """Everything that lives as long as the window. Tests build one directly."""

    def __init__(self, qt_app, *, video_output: str = "libmpv") -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QFont, QFontDatabase
        from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType

        from lumbre.core import paths
        from lumbre.core.settings import Settings
        from lumbre.db.database import open_or_recover
        from lumbre.player.engine import Engine
        from lumbre.player.surface import VideoSurface
        from lumbre.ui.app_controller import AppController
        from lumbre.ui.library_controller import LibraryController
        from lumbre.ui.player_controller import PlayerController
        from lumbre.ui.providers import IconProvider, MemoryProvider
        from lumbre.ui.settings_controller import SettingsController
        from lumbre.ui.update_controller import UpdateController
        from lumbre.ui.viewer_controller import ViewerController

        self.qt = qt_app
        self._closed = False
        for font in FONT_DIR.glob("*.ttf"):
            QFontDatabase.addApplicationFont(str(font))
        qt_app.setFont(QFont("Figtree", 10))

        self.db, damaged = open_or_recover(paths.data_dir() / "lumbre.db")
        self.settings = Settings(self.db)
        hw = {"hwdec": self.settings.get("hwdec")}
        self.engine = Engine(video_output=video_output, settings=hw)
        VideoSurface.engine = self.engine
        qmlRegisterType(VideoSurface, "Lumbre", 1, 0, "VideoSurface")

        previews, view = MemoryProvider(), MemoryProvider()
        self.settings_ui = SettingsController(self.settings)
        self.library = LibraryController(self.db, self.settings)
        self.player = PlayerController(self.engine, self.library, self.settings, previews)
        self.viewer = ViewerController(self.library, self.settings, view)
        self.controller = AppController(self.library, self.player, self.viewer)
        self.updates = UpdateController(self.settings)
        self.updates.message.connect(self.controller.toast)
        self.settings_ui.changed.connect(self.player.applySetting)
        self.settings_ui.changed.connect(self._on_setting)

        self.qml = QQmlApplicationEngine()
        self.warnings: list[str] = []
        self.qml.warnings.connect(lambda errors: self.warnings.extend(e.toString() for e in errors))
        self.qml.addImageProvider("icon", IconProvider())
        self.qml.addImageProvider("preview", previews)
        self.qml.addImageProvider("view", view)
        context = self.qml.rootContext()
        for name, obj in (("app", self.controller), ("library", self.library),
                          ("player", self.player), ("viewer", self.viewer),
                          ("prefs", self.settings_ui), ("updates", self.updates)):
            context.setContextProperty(name, obj)
        self.library.refreshHome()
        self.qml.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
        if not self.qml.rootObjects():
            raise RuntimeError("No se pudo cargar la interfaz:\n" + "\n".join(self.warnings))
        self.window = self.qml.rootObjects()[0]
        qt_app.aboutToQuit.connect(self.shutdown)
        if damaged:
            self.controller.toast.emit(
                f"La biblioteca estaba dañada y se ha creado una nueva. La anterior: {damaged}", True)

    def _on_setting(self, key: str) -> None:
        if key == "watch_folders":
            self.library.rescan()

    def start(self, files: list[str]) -> None:
        self.library.rescan()
        if files:
            self.controller.openFiles(files)
        self.updates.start()

    def report_update(self, succeeded: bool) -> None:
        """Said once by the program that an update has just reopened."""
        self.controller.toast.emit(
            f"Lumbre se ha actualizado a la versión {__version__}." if succeeded else
            "No se pudo actualizar. Sigues con la versión anterior.", not succeeded)

    def shutdown(self) -> None:
        """Stop workers, then free video objects, then the engine. Order matters."""
        if self._closed:
            return
        self._closed = True
        import shiboken6

        from lumbre.player.surface import VideoSurface

        self.player.shutdown()
        self.viewer.shutdown()
        self.library.shutdown()
        if self.window is not None:
            self.settings.set("window", [self.window.property("normalWidth"),
                                         self.window.property("normalHeight")])
            for surface in self.window.findChildren(VideoSurface):
                surface.release()
        # The interface must be gone before the objects its bindings read.
        self.window = None
        shiboken6.delete(self.qml)
        self.engine.terminate()
        self.db.close()
        self.updates.launch()  # last: by now nothing of this program is left to save


def create_qt_app(argv: list[str]):
    """QGuiApplication configured as the video surface requires."""
    os.environ.setdefault("QSG_RENDER_LOOP", "basic")
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
    from PySide6.QtQuickControls2 import QQuickStyle

    if sys.platform == "win32":
        # without its own identity the taskbar groups the window under Python's icon
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Lumbre.Lumbre")
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication.instance() or QGuiApplication(argv)
    app.setApplicationName("Lumbre")
    app.setOrganizationName("Lumbre")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(str(ICON)))
    locale.setlocale(locale.LC_NUMERIC, "C")  # libmpv requires it
    _translate_qt(app)
    return app


def _translate_qt(app) -> None:
    """Qt's own texts (fallback file dialogs, edit menus) in the interface language."""
    from PySide6.QtCore import QLibraryInfo, QTranslator

    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    for name in ("qtbase_es", "qtdeclarative_es"):
        translator = QTranslator(app)
        if translator.load(name, folder):
            app.installTranslator(translator)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lumbre", description="Reproductor y visor multimedia")
    parser.add_argument("files", nargs="*", help="vídeos, imágenes o carpetas")
    parser.add_argument("--debug", action="store_true", help="registro detallado")
    parser.add_argument("--version", action="version", version=f"Lumbre {__version__}")
    # how an update says how it went when it opens the program again
    parser.add_argument("--updated", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--update-failed", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    try:
        import mpv  # noqa: F401
    except OSError as exc:
        print("No se encontró la biblioteca libmpv. Consulta el apartado de instalación del "
              f"README.\n({exc})", file=sys.stderr)
        return 2
    app = create_qt_app(sys.argv[:1])
    application = Application(app)
    application.start([os.path.abspath(f) for f in args.files])
    if args.updated or args.update_failed:
        application.report_update(args.updated)
    return app.exec()
