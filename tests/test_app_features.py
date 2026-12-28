"""Features exercised end to end in the real application."""
import shutil
import subprocess

import pytest

from conftest import HAS_DISPLAY
from test_app import COLOURS, Driver, card, folder, originals, ui  # noqa: F401 (fixtures)

pytestmark = pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display (xvfb-run)")


def seek_to_end(ui):
    ui.app.player.seek(ui.player.value("duration") - 0.6)


def test_autoplay_repeat_and_shuffle(ui):
    player = ui.app.player
    ui.open_video("azul.mp4")
    seek_to_end(ui)
    assert ui.until(lambda: ui.player.value("path").endswith("rojo.mkv")), "did not advance"
    assert ui.until(lambda: not ui.player.value("paused"))

    ui.app.settings_ui.set("end_action", "stop")
    assert ui.until(lambda: ui.player.value("duration") > 0)
    seek_to_end(ui)
    assert ui.until(lambda: ui.player.value("paused"))
    ui.wait(400)
    assert ui.player.value("path").endswith("rojo.mkv")
    player.playPause()  # at the end, play starts over
    assert ui.until(lambda: not ui.player.value("paused") and ui.app.engine.get("time-pos") < 3)

    player.cycleRepeat()  # all
    player.cycleRepeat()  # one
    assert ui.player.value("repeat") == "one"
    seek_to_end(ui)
    assert ui.until(lambda: ui.app.engine.get("time-pos") < 3)
    assert ui.player.value("path").endswith("rojo.mkv")

    player.toggleShuffle()
    seen = {ui.player.value("path")}
    for _ in range(2):
        player.next()
        assert ui.until(lambda: ui.player.value("path") not in seen)
        seen.add(ui.player.value("path"))
    assert len(seen) == 3, "shuffle visits every file once"


def test_tracks_subtitles_sound_and_picture_controls(ui, media):
    multi = ui.folder / "multi.mkv"
    shutil.copy(media / "multi.mkv", multi)
    player, engine = ui.app.player, ui.app.engine
    ui.open_video("multi.mkv")
    assert ui.until(lambda: len(ui.player.value("audioTracks")) == 2)
    labels = [t["label"] for t in ui.player.value("audioTracks")]
    assert labels == ["Español", "Inglés"]
    player.setAudioTrack(2)
    assert ui.until(lambda: engine.get("aid") == 2)

    player.setSubtitleTrack(1)
    assert ui.until(lambda: engine.get("sid") == 1)
    srt = ui.folder / "extra.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:09,000\nExterno\n", encoding="utf-8")
    player.loadSubtitle(srt.as_uri())
    assert ui.until(lambda: engine.get("sub-text") == "Externo")
    player.toggleSubtitles()
    assert ui.until(lambda: engine.get("sub-visibility") is False)
    player.toggleSubtitles()

    player.shiftSubtitles(0.1)
    player.shiftAudio(-0.1)
    assert ui.until(lambda: ui.player.value("subDelay") == pytest.approx(0.1)
                    and ui.player.value("audioDelay") == pytest.approx(-0.1))
    player.equalizerPreset("Más graves")
    assert "equalizer" in str(engine.get("af"))
    ui.app.settings_ui.set("normalize_all", True)
    assert "dynaudnorm" in str(engine.get("af"))
    player.stepSpeed(1)
    assert ui.until(lambda: engine.get("speed") == 1.25)
    player.setSpeed(9)
    assert ui.until(lambda: engine.get("speed") == 4.0)

    player.toggleFlip("h")
    player.rotate()
    player.setZoom(1.0)
    player.setAspect("crop")
    player.setAdjustment("brightness", 20)
    assert engine.is_flipped("h") and engine.get("video-rotate") == 90
    assert engine.get("video-zoom") == 1.0 and engine.get("panscan") == 1.0
    player.resetPicture()
    assert not engine.is_flipped("h") and engine.get("video-rotate") == 0
    assert engine.get("video-zoom") == 0 and engine.get("brightness") == 0
    assert ui.app.warnings == []


def test_timeline_preview_appears_on_hover(ui):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtTest import QTest

    ui.open_video("verde.webm")
    ui.app.player.pause()
    bar = ui.with_property("previewSource")
    point = bar.mapToScene(QPointF(bar.width() * 0.5, bar.height() / 2))
    QTest.mouseMove(ui.window, QPoint(int(point.x()) - 30, int(point.y())))
    ui.wait(100)
    QTest.mouseMove(ui.window, QPoint(int(point.x()), int(point.y())))
    assert ui.until(lambda: ui.player.value("previewSource").startswith("image://preview/"))


class Touch:
    def __init__(self, ui):
        from PySide6.QtTest import QTest

        self.ui = ui
        self.device = QTest.createTouchDevice()

    def _send(self, step, point):
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest

        sequence = QTest.touchEvent(self.ui.window, self.device)
        getattr(sequence, step)(0, QPoint(*point), self.ui.window)
        sequence.commit()
        self.ui.wait(30)

    def tap(self, x, y):
        self._send("press", (x, y))
        self._send("release", (x, y))

    def swipe(self, start, end, steps=8):
        self._send("press", start)
        for i in range(1, steps + 1):
            self._send("move", tuple(int(a + (b - a) * i / steps) for a, b in zip(start, end)))
        self._send("release", end)


def test_touch_gestures_over_the_video(ui):
    ui.open_video("azul.mp4")
    ui.app.player.pause()
    ui.app.player.seek(10)
    engine = ui.app.engine
    assert ui.until(lambda: abs(engine.get("time-pos") - 10) < 0.5)
    touch = Touch(ui)
    w, h = ui.window.width(), ui.window.height()

    touch.tap(int(w * 0.8), h // 3)
    touch.tap(int(w * 0.8), h // 3)
    assert ui.until(lambda: abs(engine.get("time-pos") - 20) < 1), engine.get("time-pos")
    ui.wait(700)

    touch.swipe((int(w * 0.6), h // 3), (int(w * 0.3), h // 3))  # backwards
    assert ui.until(lambda: engine.get("time-pos") < 10), engine.get("time-pos")

    volume = engine.get("volume")
    touch.swipe((int(w * 0.75), int(h * 0.3)), (int(w * 0.75), int(h * 0.6)))  # right side, down
    assert ui.until(lambda: engine.get("volume") < volume - 15), engine.get("volume")
    touch.swipe((int(w * 0.25), int(h * 0.6)), (int(w * 0.25), int(h * 0.3)))  # left side, up
    assert ui.until(lambda: engine.get("brightness") > 15), engine.get("brightness")


def test_viewer_wheel_pan_crop_and_slideshow(ui):
    from PySide6.QtCore import QMetaObject, QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest

    ui.app.controller.openFiles([str(ui.folder / "foto1.jpg")])
    state = ui.app.viewer.state
    assert ui.until(lambda: not state.value("loading"))
    page = ui.with_property("cropping")
    centre = QPointF(ui.window.width() / 2, ui.window.height() / 2)
    fitted = page.property("scaleNow")
    for _ in range(6):
        ui.qt.sendEvent(ui.window, QWheelEvent(
            centre, ui.window.mapToGlobal(centre.toPoint()).toPointF(), QPoint(0, 0),
            QPoint(0, 120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase, False))
    ui.wait(100)
    assert page.property("scaleNow") > fitted * 2

    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    start = centre.toPoint()
    QTest.mousePress(ui.window, left, none, start)
    for step in (20, 60, 100):
        QTest.mouseMove(ui.window, start + QPoint(step, step // 2))
        ui.wait(30)
    QTest.mouseRelease(ui.window, left, none, start + QPoint(100, 50))
    assert page.property("panX") > 40
    QMetaObject.invokeMethod(page, "fit")

    ui.app.viewer.setEditing(True)
    ui.click_text("Recortar")
    ui.wait(200)
    ui.click_text("Aplicar recorte")
    assert ui.until(lambda: state.value("imageWidth") == pytest.approx(720, abs=3)), \
        state.value("imageWidth")
    ui.app.viewer.setEditing(False)
    ui.wait(200)
    assert state.value("editing")  # unsaved crop: the app asks first
    ui.click_text("Descartar cambios")
    assert ui.until(lambda: not state.value("editing"))

    ui.app.settings_ui.set("slideshow_interval", 1)
    ui.app.viewer.setSlideshow(True)
    first = state.value("name")
    assert ui.until(lambda: state.value("name") != first, 5)
    ui.app.viewer.setSlideshow(False)


def test_playlist_reorder_by_dragging_export_and_import(ui):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtTest import QTest

    files = [str(ui.folder / n) for n in ("azul.mp4", "rojo.mkv", "verde.webm")]
    library = ui.app.library
    playlist = library.createPlaylist("Colores", files)
    ui.app.controller.navigate("playlists", str(playlist))
    assert ui.until(lambda: ui.find(name="grip-vertical") is not None)
    grips = sorted((i for i in ui.items() if i.metaObject().indexOfProperty("name") >= 0
                    and i.property("name") == "grip-vertical"),
                   key=lambda i: i.mapToScene(QPointF(0, 0)).y())
    start = grips[0].mapToScene(QPointF(7, 7)).toPoint()
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(ui.window, left, none, start)
    for dy in (20, 60, 100, 124):
        QTest.mouseMove(ui.window, start + QPoint(0, dy))
        ui.wait(50)
    QTest.mouseRelease(ui.window, left, none, start + QPoint(0, 124))
    assert ui.until(lambda: ui.app.db.playlist_paths(playlist) == [files[1], files[2], files[0]]), \
        ui.app.db.playlist_paths(playlist)

    target = ui.folder / "colores.m3u8"
    library.exportPlaylist(playlist, target.as_uri())
    library.importPlaylist(target.as_uri())
    imported = [p for p in ui.app.db.playlists() if p["name"] == "colores"]
    assert ui.app.db.playlist_paths(imported[0]["id"]) == [files[1], files[2], files[0]]

    ui.app.controller.openPlaylist(playlist, 0)
    assert ui.until(lambda: ui.player.value("path") == files[1])
    assert ui.player.value("count") == 3


def test_selection_search_and_folder_changes(ui):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    c, library = ui.app.controller, ui.app.library
    c.navigate("videos", "")
    assert ui.until(lambda: card(ui, "verde.webm") is not None)
    ctrl, shift = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier

    def click_with(name, modifiers):
        from PySide6.QtCore import QPointF

        item = card(ui, name)
        point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(ui.window, Qt.MouseButton.LeftButton, modifiers, point)
        ui.wait(150)

    click_with("azul.mp4", ctrl)
    click_with("verde.webm", shift)
    assert library.grid.selectedCount == 3
    ui.key(Qt.Key.Key_Escape)
    assert library.grid.selectedCount == 0

    ui.key(Qt.Key.Key_F, ctrl)
    for key in (Qt.Key.Key_R, Qt.Key.Key_O, Qt.Key.Key_J):
        ui.key(key)
    assert c.page == "search"
    assert ui.until(lambda: [r["name"] for r in library.grid.rows()] == ["rojo.mkv"]), \
        library.grid.rows()

    # the folder is watched: copies and deletions made elsewhere show up
    c.navigate("videos", "")
    shutil.copy(ui.folder / "azul.mp4", ui.folder / "nuevo.mp4")
    assert ui.until(lambda: card(ui, "nuevo.mp4") is not None, 12), "new file not detected"
    (ui.folder / "nuevo.mp4").unlink()
    assert ui.until(lambda: card(ui, "nuevo.mp4") is None, 12), "deletion not detected"

    library.removeFolder(ui.app.db.folders()[0]["id"])
    ui.wait(300)
    assert library.grid.count == 0
    assert sorted(p.name for p in ui.folder.iterdir() if p.suffix in (".mp4", ".mkv", ".webm")) \
        == sorted(COLOURS)


def test_damaged_database_values_do_not_stop_startup(qapp, folder):
    from lumbre.core import paths
    from lumbre.db.database import Database

    db = Database(paths.data_dir() / "lumbre.db")
    for key, value in (("volume", '"loud"'), ("window", "{"), ("theme", "3"), ("equalizer", "[1]"),
                       ("shortcuts", "null")):
        db.conn.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, value))
    db.close()
    driver = Driver(qapp, folder)
    assert driver.window.isVisible()
    assert driver.close() == []
