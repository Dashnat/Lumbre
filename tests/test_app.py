"""The real application, driven with real key and mouse events.

Needs a display: run ``xvfb-run -a python -m pytest`` on a headless machine.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import HAS_DISPLAY

pytestmark = pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display (xvfb-run)")

COLOURS = {"azul.mp4": (32, 96, 192), "rojo.mkv": (192, 48, 48), "verde.webm": (40, 144, 72)}
SECTIONS = ("videos", "images", "music", "folders", "favorites", "recent", "history", "settings",
            "playlists", "search", "themes", "home")


@pytest.fixture(scope="module")
def originals(tmp_path_factory):
    """A small library: three videos of one flat colour each, and three photos."""
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is needed to generate test videos")
    from PIL import Image

    root = tmp_path_factory.mktemp("originals")
    codecs = {"azul.mp4": ["-c:v", "libx264"], "rojo.mkv": ["-c:v", "libx264"],
              "verde.webm": ["-c:v", "libvpx-vp9", "-b:v", "200k"]}
    for name, rgb in COLOURS.items():
        colour = "0x%02X%02X%02X" % rgb
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-f", "lavfi", "-i", f"color=c={colour}:size=640x360:rate=25:duration=30",
             "-f", "lavfi", "-i", "sine=frequency=330:duration=30",
             *codecs[name], "-pix_fmt", "yuv420p", "-shortest", str(root / name)], check=True)
    for i, rgb in enumerate(((200, 40, 40), (40, 160, 60), (40, 60, 200)), 1):
        Image.new("RGB", (900, 600), rgb).save(root / f"foto{i}.jpg", quality=95)
    return root


class Driver:
    def __init__(self, qt_app, folder: Path):
        from lumbre.app import Application

        self.qt, self.folder = qt_app, folder
        self.app = Application(qt_app)
        self.window = self.app.window
        self.window.setProperty("width", 1200)
        self.window.setProperty("height", 760)
        self.window.requestActivate()
        self.wait(200)

    # ----- time ------------------------------------------------------------
    @staticmethod
    def wait(ms: int) -> None:
        """A real event loop: processEvents() alone never runs deferred deletions."""
        from PySide6.QtCore import QEventLoop, QTimer

        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def until(self, predicate, timeout: float = 10.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.wait(15)
            if predicate():
                return True
        return False

    # ----- looking ---------------------------------------------------------
    def items(self):
        stack = [self.window.contentItem()]
        while stack:
            item = stack.pop()
            yield item
            stack.extend(item.childItems())

    def find(self, **wanted):
        """First visible item whose properties match."""
        for item in self.items():
            meta = item.metaObject()
            if (item.isVisible() and all(meta.indexOfProperty(k) >= 0 and item.property(k) == v
                                         for k, v in wanted.items())):
                return item
        return None

    def with_property(self, name: str):
        for item in self.items():
            if item.metaObject().indexOfProperty(name) >= 0:
                return item
        return None

    def pixel(self, x: float, y: float) -> tuple[int, int, int]:
        image = self.window.grabWindow()
        ratio = image.width() / self.window.width()
        c = image.pixelColor(int(x * ratio), int(y * ratio))
        return c.red(), c.green(), c.blue()

    def shows(self, rgb, x=None, y=None, tolerance: int = 14) -> bool:
        seen = self.pixel(x if x is not None else self.window.width() * 0.4,
                          y if y is not None else self.window.height() * 0.45)
        return all(abs(a - b) <= tolerance for a, b in zip(seen, rgb))

    # ----- acting ----------------------------------------------------------
    def key(self, key, modifiers=None):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        QTest.keyClick(self.window, key, modifiers or Qt.KeyboardModifier.NoModifier)
        self.wait(120)

    def click_at(self, x: float, y: float, right: bool = False):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        button = Qt.MouseButton.RightButton if right else Qt.MouseButton.LeftButton
        QTest.mouseMove(self.window, QPoint(int(x), int(y)))
        QTest.mouseClick(self.window, button, Qt.KeyboardModifier.NoModifier,
                         QPoint(int(x), int(y)))
        self.wait(150)

    def click(self, item, right: bool = False):
        from PySide6.QtCore import QPointF

        centre = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        assert item.width() > 8 and item.height() > 8, "target has no size"
        assert 0 < centre.x() < self.window.width(), "target is off screen"
        assert 0 < centre.y() < self.window.height(), "target is off screen"
        self.click_at(centre.x(), centre.y(), right)

    def click_text(self, text: str):
        assert self.until(lambda: self.find(text=text) is not None, 5), f"no '{text}' on screen"
        self.wait(200)  # let popups finish opening
        item = self.find(text=text)
        self.scroll_to(item)
        self.click(item)

    def scroll_to(self, item):
        """Scroll any enclosing panel until the item is inside it, as a user would."""
        from PySide6.QtCore import QPointF

        view = item.parentItem()
        while view is not None and view.metaObject().indexOfProperty("contentY") < 0:
            view = view.parentItem()
        if view is None:
            return
        top = item.mapToItem(view, QPointF(0, 0)).y()
        if top < 0 or top + item.height() > view.height():
            wanted = view.property("contentY") + top - view.height() / 2
            limit = max(view.property("contentHeight") - view.height(), 0)
            view.setProperty("contentY", min(max(wanted, 0), limit))
            self.wait(150)

    # ----- shortcuts ---------------------------------------------------------
    @property
    def player(self):
        return self.app.player.state

    def open_video(self, name: str):
        self.app.controller.openFiles([str(self.folder / name)])
        assert self.until(lambda: self.player.value("duration") > 0
                          and self.player.value("path").endswith(name)), name
        assert self.until(lambda: not self.player.value("paused")
                          and self.app.engine.get("time-pos") is not None), name

    def close(self) -> list[str]:
        warnings = list(self.app.warnings)
        self.app.shutdown()
        self.wait(100)
        return warnings


@pytest.fixture
def folder(originals, tmp_path, monkeypatch):
    monkeypatch.setenv("LUMBRE_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    (tmp_path / "xdg").mkdir()
    library = tmp_path / "library"
    shutil.copytree(originals, library)
    return library


# Qt notes these when a section is left while its thumbnails are still being created
# (see "Limitaciones conocidas"); whether it happens depends on the speed of the machine.
HARMLESS = ("Cannot create delegate", "destroyed during incubation", "durante la incubaci")


@pytest.fixture
def ui(qapp, folder):
    driver = Driver(qapp, folder)
    # these tests work with the files themselves; folder tiles have their own tests
    for key in ("group_videos", "group_images"):
        driver.app.settings_ui.set(key, False)
    driver.app.library.addFolder(str(folder))
    assert driver.until(lambda: not driver.app.library.scanning)
    yield driver
    if not driver.app._closed:
        assert [w for w in driver.close() if not any(h in w for h in HARMLESS)] == []


def test_every_screen_loads_without_qml_warnings(ui):
    c = ui.app.controller
    for theme in ("light", "dark"):
        ui.app.settings_ui.set("theme", theme)
        for section in SECTIONS:
            c.navigate(section, "")
            ui.wait(150)
    ui.window.setProperty("width", 780)
    ui.window.setProperty("height", 540)
    for section in SECTIONS:
        c.navigate(section, "")
        ui.wait(120)
    c.navigate("videos", "")
    ui.open_video("azul.mp4")
    panel = ui.with_property("panelTab")
    for tab in ("audio", "subtitles", "picture", "info", "queue"):
        panel.setProperty("panelTab", tab)
        panel.setProperty("panelOpen", True)
        ui.wait(150)
    c.navigate("images", "")
    c.openFiles([str(ui.folder / "foto1.jpg")])
    assert ui.until(lambda: not ui.app.viewer.state.value("loading"))
    ui.app.viewer.setEditing(True)
    ui.wait(300)
    assert ui.app.warnings == []


def test_video_is_painted_with_true_colours_through_resizes_and_reloads(ui):
    names = list(COLOURS)
    sizes = [(1200, 760), (800, 540), (1400, 900), (1000, 620)]
    ui.open_video(names[0])
    for turn in range(12):
        name = names[turn % 3]
        width, height = sizes[turn % 4]
        ui.window.setProperty("width", width)
        ui.window.setProperty("height", height)
        ui.open_video(name)
        assert ui.until(lambda: ui.shows(COLOURS[name]), 6), (
            f"turn {turn}: {name} expected {COLOURS[name]}, saw "
            f"{ui.pixel(ui.window.width() * 0.4, ui.window.height() * 0.45)}")
    for _ in range(3):  # leaving and coming back recreates the player page
        ui.app.controller.back()
        ui.wait(250)
        ui.open_video("rojo.mkv")
        assert ui.until(lambda: ui.shows(COLOURS["rojo.mkv"]), 6)


def test_mini_player_keeps_showing_video(ui):
    from PySide6.QtCore import QMetaObject

    ui.open_video("verde.webm")
    for _ in range(2):
        QMetaObject.invokeMethod(ui.window, "toggleMini")
        assert ui.until(lambda: ui.window.width() == 420)
        assert ui.until(lambda: ui.shows(COLOURS["verde.webm"], 210, 90), 6), ui.pixel(210, 90)
        QMetaObject.invokeMethod(ui.window, "toggleMini")
        assert ui.until(lambda: ui.window.width() > 420)
        assert ui.until(lambda: ui.shows(COLOURS["verde.webm"]), 6)


def test_keyboard_controls_playback(ui):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QWindow

    ui.open_video("azul.mp4")
    engine = ui.app.engine
    ui.key(Qt.Key.Key_Space)
    assert ui.until(lambda: ui.player.value("paused"))

    before = engine.get("time-pos")
    ui.key(Qt.Key.Key_Right)
    assert ui.until(lambda: abs(engine.get("time-pos") - before - 10) < 1)
    ui.key(Qt.Key.Key_Left)
    assert ui.until(lambda: abs(engine.get("time-pos") - before) < 1)

    volume = engine.get("volume")
    ui.key(Qt.Key.Key_Down)
    assert ui.until(lambda: engine.get("volume") == volume - 5)
    ui.key(Qt.Key.Key_Up)
    ui.key(Qt.Key.Key_M)
    assert ui.until(lambda: ui.player.value("muted"))
    ui.key(Qt.Key.Key_M)

    ui.key(Qt.Key.Key_N)
    assert ui.until(lambda: ui.player.value("path").endswith("rojo.mkv"))
    assert ui.until(lambda: ui.player.value("duration") > 0)
    ui.key(Qt.Key.Key_P)
    assert ui.until(lambda: ui.player.value("path").endswith("azul.mp4"))

    ui.key(Qt.Key.Key_F)
    assert ui.until(lambda: ui.window.visibility() == QWindow.Visibility.FullScreen)
    ui.key(Qt.Key.Key_Escape)
    assert ui.until(lambda: ui.window.visibility() != QWindow.Visibility.FullScreen)
    ui.key(Qt.Key.Key_Escape)
    assert ui.until(lambda: ui.app.controller.page == "home")
    # leaving keeps the video loaded, paused, in the bar at the bottom
    assert ui.player.value("active") and ui.until(lambda: ui.player.value("paused"))


def test_shortcuts_can_be_changed(ui):
    from PySide6.QtCore import Qt

    assert ui.app.settings_ui.setShortcut("play_pause", "K") == ""
    assert "ya se usa" in ui.app.settings_ui.setShortcut("mute", "K")
    ui.open_video("azul.mp4")
    ui.key(Qt.Key.Key_Space)
    ui.wait(200)
    assert not ui.player.value("paused")
    ui.key(Qt.Key.Key_K)
    assert ui.until(lambda: ui.player.value("paused"))


def test_clicking_and_dragging_the_timeline_seeks(ui):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtTest import QTest

    ui.open_video("azul.mp4")
    ui.app.player.pause()
    bar = ui.with_property("previewSource")
    start = bar.mapToScene(QPointF(0, bar.height() / 2))
    at = lambda share: QPoint(int(start.x() + bar.width() * share), int(start.y()))
    ui.click_at(at(0.5).x(), at(0.5).y())
    assert ui.until(lambda: abs(ui.app.engine.get("time-pos") - 15) < 1.5), ui.app.engine.get("time-pos")

    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(ui.window, left, none, at(0.5))
    for share in (0.6, 0.7, 0.8):
        QTest.mouseMove(ui.window, at(share))
        ui.wait(80)
    QTest.mouseRelease(ui.window, left, none, at(0.8))
    assert ui.until(lambda: abs(ui.app.engine.get("time-pos") - 24) < 1.5), ui.app.engine.get("time-pos")


def test_broken_and_missing_files_are_reported_not_fatal(ui):
    broken = ui.folder / "roto.mp4"
    broken.write_bytes(os.urandom(4096))
    ui.app.controller.openFiles([str(broken)])
    assert ui.until(lambda: ui.player.value("error") != "")
    ui.open_video("azul.mp4")
    assert ui.player.value("error") == ""

    (ui.folder / "foto2.jpg").write_bytes(b"\xff\xd8\xffnot a picture")
    ui.app.controller.openFiles([str(ui.folder / "foto2.jpg")])
    assert ui.until(lambda: ui.app.viewer.state.value("error") != "")
    ui.app.viewer.next()
    assert ui.until(lambda: not ui.app.viewer.state.value("loading"))
    assert ui.app.viewer.state.value("error") == ""


def test_viewer_zoom_edit_and_save_copy_leave_the_original_alone(ui):
    from PySide6.QtCore import Qt

    original = ui.folder / "foto1.jpg"
    before = original.read_bytes()
    ui.app.controller.openFiles([str(original)])
    state = ui.app.viewer.state
    assert ui.until(lambda: not state.value("loading"))
    assert state.value("count") == 3
    page = ui.with_property("cropping")
    assert ui.until(lambda: ui.shows((200, 40, 40)))

    fitted = page.property("scaleNow")
    ui.key(Qt.Key.Key_Plus)
    assert page.property("scaleNow") > fitted * 1.2
    ui.key(Qt.Key.Key_0)
    assert page.property("scaleNow") == pytest.approx(fitted)
    ui.key(Qt.Key.Key_Right)
    assert ui.until(lambda: state.value("name") == "foto2.jpg")
    ui.key(Qt.Key.Key_Left)
    assert ui.until(lambda: state.value("name") == "foto1.jpg" and not state.value("loading"))

    ui.app.viewer.setEditing(True)
    ui.click_text("Girar")
    assert ui.until(lambda: state.value("imageHeight") > state.value("imageWidth"))
    ui.key(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert ui.until(lambda: state.value("imageWidth") > state.value("imageHeight"))
    ui.click_text("Escala de grises")
    assert ui.until(lambda: state.value("dirty"))
    ui.click_text("Guardar copia")
    copy = ui.folder / "foto1_editada.jpg"
    assert ui.until(copy.exists)
    assert original.read_bytes() == before
    from PIL import Image

    assert ui.until(lambda: copy.stat().st_size > 0)
    ui.wait(500)
    r, g, b = Image.open(copy).convert("RGB").getpixel((10, 10))
    assert abs(r - g) < 4 and abs(g - b) < 4


def card(ui, name):
    return ui.find(name=name, selecting=False) or ui.find(name=name, selecting=True)


def dialog_is_drawn(ui) -> bool:
    """The panel colour is on screen at the centre of the window, above the dimmer."""
    r, g, b = ui.pixel(ui.window.width() / 2 - 190, ui.window.height() / 2)
    return b >= 34 and r >= 20  # Theme.surface, far lighter than the dimmed page


def test_rename_and_new_playlist_through_dialogs(ui):
    from PySide6.QtCore import Qt

    ui.app.controller.navigate("videos", "")
    assert ui.until(lambda: card(ui, "rojo.mkv") is not None)
    ui.click(card(ui, "rojo.mkv"), right=True)
    ui.click_text("Cambiar nombre…")
    ui.wait(400)
    assert dialog_is_drawn(ui)
    for key in (Qt.Key.Key_A, Qt.Key.Key_M, Qt.Key.Key_A, Qt.Key.Key_P):
        ui.key(key)  # replaces the selected stem; the extension stays
    ui.key(Qt.Key.Key_Return)
    assert ui.until(lambda: (ui.folder / "amap.mkv").exists())
    assert not (ui.folder / "rojo.mkv").exists()

    assert ui.until(lambda: card(ui, "amap.mkv") is not None)
    ui.click(card(ui, "amap.mkv"), right=True)
    ui.click_text("Añadir a una lista…")
    ui.click_text("Lista nueva…")
    ui.wait(400)
    ui.click_text("Crear")
    assert ui.until(lambda: [p["name"] for p in ui.app.db.playlists()] == ["Mi lista"])
    assert ui.app.db.playlists()[0]["count"] == 1


def test_trash_asks_first_and_context_menu_adds_to_playlist(ui):
    playlist = ui.app.library.createPlaylist("Mía", [])
    ui.app.controller.navigate("videos", "")
    target = ui.folder / "rojo.mkv"
    assert ui.until(lambda: card(ui, "rojo.mkv") is not None)

    ui.click(card(ui, "rojo.mkv"), right=True)
    ui.click_text("Añadir a una lista…")
    ui.click_text("Mía")
    assert ui.until(lambda: ui.app.db.playlist_paths(playlist) == [str(target)])

    ui.click(card(ui, "rojo.mkv"), right=True)
    ui.click_text("Enviar a la papelera…")
    ui.wait(400)
    assert dialog_is_drawn(ui), "the confirmation is not visible"
    ui.click_text("Cancelar")
    ui.wait(300)
    assert target.exists()

    ui.click(card(ui, "rojo.mkv"), right=True)
    ui.click_text("Enviar a la papelera…")
    ui.click_text("Enviar a la papelera")
    assert ui.until(lambda: not target.exists())
    assert ui.until(lambda: card(ui, "rojo.mkv") is None)
    trashed = list(Path(os.environ["XDG_DATA_HOME"]).rglob("rojo*.mkv"))
    trashed += list(ui.folder.parent.rglob(".Trash*/**/rojo*.mkv"))
    if sys.platform.startswith("linux"):  # elsewhere it goes to the system's own bin
        assert trashed, "the file is in a trash folder, not gone"


def test_rename_and_delete_of_the_playing_file(ui):
    ui.open_video("azul.mp4")
    path = str(ui.folder / "azul.mp4")
    assert ui.app.library.renameFile(path, "cielo")
    assert ui.app.player.queue.current == str(ui.folder / "cielo.mp4")
    ui.app.library.trashFiles([str(ui.folder / "cielo.mp4")])
    assert ui.until(lambda: not ui.player.value("active"))
    assert ui.app.controller.page == "home"


def test_everything_the_user_set_survives_a_restart(qapp, folder):
    first = Driver(qapp, folder)
    first.app.library.addFolder(str(folder))
    assert first.until(lambda: not first.app.library.scanning)
    first.app.settings_ui.set("theme", "light")
    first.app.settings_ui.set("thumbnail_size", 260)
    first.app.settings_ui.setShortcut("play_pause", "K")
    first.app.library.toggleFavorite([str(folder / "foto1.jpg")])
    playlist = first.app.library.createPlaylist("Guardada", [str(folder / "azul.mp4")])
    first.open_video("azul.mp4")
    first.app.player.setVolume(55)
    first.app.player.setSpeed(1.5)
    first.app.player.seek(12)
    assert first.until(lambda: abs(first.app.engine.get("time-pos") - 12) < 1.5)
    first.wait(300)
    assert first.close() == []

    second = Driver(qapp, folder)
    try:
        values = second.app.settings
        assert (values.get("theme"), values.get("thumbnail_size")) == ("light", 260)
        assert values.get("volume") == 55
        assert values.get("shortcuts")["play_pause"] == "K"
        assert [p["name"] for p in second.app.db.playlists()] == ["Guardada"]
        assert second.app.db.playlist_paths(playlist) == [str(folder / "azul.mp4")]
        assert second.app.library.isFavorite(str(folder / "foto1.jpg"))
        assert len(second.app.db.folders()) == 1
        second.open_video("azul.mp4")
        assert second.until(lambda: second.app.engine.get("speed") == 1.5)  # kept with the file
        assert second.player.value("resumedFrom") == pytest.approx(12, abs=2)
        assert second.until(lambda: (second.app.engine.get("time-pos") or 0) >= 10)
    finally:
        assert second.close() == []
