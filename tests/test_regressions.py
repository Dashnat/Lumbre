"""One test per problem found by the independent review."""
import http.server
import os
import shutil
import subprocess
import sys
import threading

import numpy as np
import pytest
from PIL import Image

from conftest import HAS_DISPLAY, posix_only
from lumbre.db.database import Database, open_or_recover
from lumbre.images import editing, loader
from lumbre.services import fileops, m3u
from test_app import Driver, folder, originals, ui  # noqa: F401 (fixtures)
from test_app_features import Touch

gui = pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display (xvfb-run)")


# ----- files --------------------------------------------------------------------
@posix_only
def test_renaming_a_link_never_destroys_its_target(tmp_path):
    video = tmp_path / "pelicula.mp4"
    video.write_bytes(b"data")
    link = tmp_path / "ultima.mp4"
    link.symlink_to("pelicula.mp4")
    with pytest.raises(fileops.FileOpError):
        fileops.rename(link, "pelicula")
    assert video.read_bytes() == b"data" and not video.is_symlink()

    dangling = tmp_path / "roto.mp4"
    dangling.symlink_to("no-existe")
    with pytest.raises(fileops.FileOpError):
        fileops.rename(video, "roto")
    assert dangling.is_symlink() and video.exists()


def test_failed_copy_or_move_leaves_nothing_behind(tmp_path, monkeypatch):
    source = tmp_path / "a.mp4"
    source.write_bytes(b"x" * 1000)
    target = tmp_path / "out"
    target.mkdir()

    def full_disk(src, dst, *args):
        dst.write(b"half")
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(shutil, "copyfileobj", full_disk)
    with pytest.raises(fileops.FileOpError):
        fileops.copy_to(source, target)

    def other_disk(*args):
        raise OSError(18, "Cross-device link")

    monkeypatch.setattr(os, "link", other_disk)
    monkeypatch.setattr(os, "rename", other_disk)
    with pytest.raises(fileops.FileOpError):
        fileops.move_to(source, target)
    assert list(target.iterdir()) == [] and source.stat().st_size == 1000


@posix_only
def test_moving_a_relative_link_keeps_it_working(tmp_path):
    (tmp_path / "real.mp4").write_bytes(b"data")
    (tmp_path / "link.mp4").symlink_to("real.mp4")
    (tmp_path / "sub").mkdir()
    moved = fileops.move_to(tmp_path / "link.mp4", tmp_path / "sub")
    assert moved.read_bytes() == b"data"


@posix_only
def test_playlist_export_and_import_edge_cases(tmp_path):
    names = [" espacio.mp4", "barra\\invertida.mp4"]
    for name in names:
        (tmp_path / name).write_bytes(b"x")
    paths = [str(tmp_path / n) for n in names]
    saved = m3u.write(tmp_path / "fav", paths)
    assert m3u.read(saved) == (paths, 0)
    with pytest.raises(OSError):
        m3u.write(tmp_path / "fav", [])  # the extension was added: nobody confirmed this
    assert m3u.read(saved) == (paths, 0)


def test_read_only_files_can_be_copied_and_moved(tmp_path):
    """Windows refuses to delete read-only files: pictures copied from a CD."""
    source = tmp_path / "a.jpg"
    source.write_bytes(b"data")
    source.chmod(0o444)
    for name in ("copias", "movidas"):
        (tmp_path / name).mkdir()
    copy = fileops.copy_to(source, tmp_path / "copias")
    moved = fileops.move_to(source, tmp_path / "movidas")
    assert copy.read_bytes() == moved.read_bytes() == b"data" and not source.exists()
    assert os.listdir(tmp_path / "copias") == ["a.jpg"]


def test_move_recorded_after_a_rescan_keeps_the_favourite(tmp_path):
    database = Database(tmp_path / "t.db")
    folder_id = database.add_folder(str(tmp_path))
    old, new = str(tmp_path / "a.mp4"), str(tmp_path / "sub" / "a.mp4")
    first = database.upsert_media(old, "video", 1, 1.0, 1.0, folder_id=folder_id)
    database.set_favorite(first, True)
    database.set_missing([first])  # a rescan ran while the batch was still moving
    database.upsert_media(new, "video", 1, 1.0, 1.0, folder_id=folder_id)
    database.rename_media(old, new)
    assert [(r["id"], r["favorite"]) for r in database.query()] == [(first, 1)]
    database.close()


@posix_only
def test_move_that_cannot_remove_the_original_leaves_one_file(tmp_path, monkeypatch):
    source = tmp_path / "a.mp4"
    source.write_bytes(b"data")
    (tmp_path / "out").mkdir()
    real = type(source).unlink

    def locked(path, *args, **kwargs):
        if path == source:
            raise PermissionError(13, "Permission denied")
        real(path, *args, **kwargs)

    monkeypatch.setattr(type(source), "unlink", locked)
    with pytest.raises(fileops.FileOpError):
        fileops.move_to(source, tmp_path / "out")
    assert source.read_bytes() == b"data" and list((tmp_path / "out").iterdir()) == []


# ----- pictures -----------------------------------------------------------------
@pytest.mark.parametrize("target", ["copy.tiff", "copy.jpg", "copy.png"])
def test_saving_a_copy_of_a_tiff(tmp_path, target):
    source = tmp_path / "scan.tiff"
    picture = Image.new("RGB", (800, 600), (10, 200, 30))
    picture.save(source, tiffinfo={271: "Marca", 34377: b"\0" * 90_000})
    for params in (editing.EditParams(rotation=1), editing.EditParams(crop=(0, 0, .5, .5))):
        out = editing.save_copy(source, params, tmp_path / f"{params.rotation}{target}")
        with Image.open(out) as copy:
            copy.load()
            assert copy.size == ((600, 800) if params.rotation else (400, 300))
            assert copy.getexif().get(271) == "Marca"


def test_sixteen_bit_pictures_keep_their_tones(tmp_path):
    grey = np.full((20, 30), 32768, np.uint16)
    Image.fromarray(grey).save(tmp_path / "grey.png")
    Image.frombytes("I;16B", (30, 20), grey.astype(">u2").tobytes()).save(tmp_path / "big.tiff")
    for name in ("grey.png", "big.tiff"):
        img, _ = loader.load(tmp_path / name)
        assert abs(img.getpixel((5, 5))[0] - 128) <= 1, name


def test_large_svg_copy_keeps_its_size(tmp_path, qapp):
    (tmp_path / "big.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="3000" height="2000">'
        '<rect width="3000" height="2000" fill="red"/></svg>')
    img, size = loader.load(tmp_path / "big.svg")
    assert img.size == size == (3000, 2000)


def test_turning_and_mirroring_act_on_what_is_shown():
    pixels = np.random.default_rng(1).integers(0, 255, (60, 80, 3), np.uint8)
    img = Image.fromarray(pixels)
    mirror = {"h": Image.Transpose.FLIP_LEFT_RIGHT, "v": Image.Transpose.FLIP_TOP_BOTTOM}
    for rotation in range(4):
        for flip_h in (False, True):
            p = editing.EditParams(rotation=rotation, flip_h=flip_h, crop=(.25, .1, .5, .4))
            shown = editing.apply(img, p)
            turned = editing.apply(img, editing.replace(p, **editing.rotated(p, 1)))
            assert np.array_equal(turned, shown.transpose(Image.Transpose.ROTATE_270))
            for axis, way in mirror.items():
                result = editing.apply(img, editing.replace(p, **editing.flipped(p, axis)))
                assert np.array_equal(result, shown.transpose(way)), (rotation, flip_h, axis)


# ----- database and network ------------------------------------------------------
def test_damaged_database_is_set_aside_not_deleted(tmp_path):
    path = tmp_path / "lumbre.db"
    path.write_bytes(b"this is not a database" * 100)
    database, backup = open_or_recover(path)
    assert database.folders() == []
    assert backup.read_bytes().startswith(b"this is not")
    database.close()
    again, backup = open_or_recover(path)
    assert backup is None
    again.close()


def test_several_copies_can_start_at_once(tmp_path):
    code = "import sys; from lumbre.db.database import Database; Database(sys.argv[1]).close()"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    for round_ in range(10):
        path = str(tmp_path / f"{round_}.db")
        runs = [subprocess.Popen([sys.executable, "-c", code, path], env=env,
                                 stderr=subprocess.PIPE) for _ in range(3)]
        for run in runs:
            _, errors = run.communicate(timeout=60)
            assert run.returncode == 0, errors.decode()


@posix_only
def test_folder_with_a_backslash_in_its_name(tmp_path):
    database = Database(tmp_path / "t.db")
    directory = tmp_path / "a\\b"
    folder_id = database.add_folder(str(tmp_path))
    database.upsert_media(str(directory / "x.jpg"), "image", 1, 1.0, 1.0, folder_id=folder_id)
    assert len(database.query(directory=str(directory))) == 1
    database.close()


def test_media_files_cannot_make_the_app_fetch_addresses(tmp_path):
    from lumbre.library.thumbnails import open_grabber

    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_error(404)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        for name, body in (("a.mp4", f"#EXTM3U\n{url}/a.ts\n"),
                           ("b.mkv", f"#EXTM3U\n#EXT-X-TARGETDURATION:5\n#EXTINF:5,\n{url}/b.ts\n"),
                           ("c.avi", f"# mpv EDL v0\n{url}/c.mp4\n")):
            (tmp_path / name).write_text(body)
            player = open_grabber(str(tmp_path / name), "0")
            if player is not None:
                player.terminate()
        assert hits == []
    finally:
        server.shutdown()


# ----- the application ------------------------------------------------------------
def edit_first_photo(ui):
    from PIL import Image as Pil

    Pil.new("RGB", (4000, 3000), (90, 60, 30)).save(ui.folder / "foto1.jpg")
    ui.app.controller.openFiles([str(ui.folder / "foto1.jpg")])
    state = ui.app.viewer.state
    assert ui.until(lambda: state.value("imageWidth") == 4000)
    ui.app.viewer.setEditing(True)
    ui.app.viewer.commit("brightness", 0.4)
    assert ui.until(lambda: state.value("imageWidth") == 1600)  # the working copy
    return state


@gui
def test_unsaved_edits_are_never_dropped_silently(ui):
    from PySide6.QtCore import Qt

    state = edit_first_photo(ui)
    viewer = ui.app.viewer
    for attempt in (lambda: ui.key(Qt.Key.Key_Right), lambda: ui.key(Qt.Key.Key_Space),
                    lambda: ui.key(Qt.Key.Key_Escape),
                    lambda: ui.app.controller.navigate("videos"),
                    lambda: ui.app.controller.openFiles([str(ui.folder / "azul.mp4")]),
                    lambda: ui.window.close()):
        attempt()
        ui.wait(300)
        assert state.value("name") == "foto1.jpg" and state.value("canUndo")
        assert ui.app.controller.property("page") == "viewer" and ui.window.isVisible()
        ui.click_text("Cancelar")
        ui.wait(300)

    ui.key(Qt.Key.Key_Right)
    ui.click_text("Descartar cambios")
    assert ui.until(lambda: state.value("name") == "foto2.jpg")
    assert not viewer.unsaved()


@gui
def test_leaving_the_editor_restores_the_full_picture(ui):
    state = edit_first_photo(ui)
    ui.app.viewer.saveCopy("")
    assert ui.until(lambda: (ui.folder / "foto1_editada.jpg").exists()
                    and not ui.app.viewer.unsaved())
    ui.app.viewer.setEditing(False)  # saved, so no question
    assert not state.value("editing")
    assert ui.until(lambda: state.value("imageWidth") == 4000)


@gui
def test_touch_does_not_also_click(ui):
    ui.open_video("azul.mp4")
    touch = Touch(ui)
    w, h = ui.window.width(), ui.window.height()
    visibility = ui.window.visibility()
    touch.tap(w // 2, h // 3)
    ui.wait(900)
    assert not ui.player.value("paused")

    before = ui.app.engine.get("time-pos")
    touch.tap(int(w * 0.8), h // 3)
    touch.tap(int(w * 0.8), h // 3)
    assert ui.until(lambda: ui.app.engine.get("time-pos") > before + 8)
    ui.wait(900)
    assert ui.window.visibility() == visibility and not ui.player.value("paused")


@gui
def test_enlarged_video_can_be_dragged_and_bars_swallow_clicks(ui):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    ui.open_video("azul.mp4")
    ui.app.player.setZoom(1.0)
    w, h = ui.window.width(), ui.window.height()
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(ui.window, left, none, QPoint(w // 2, h // 3))
    for step in range(1, 8):
        QTest.mouseMove(ui.window, QPoint(w // 2 + step * 25, h // 3))
        ui.wait(30)
    QTest.mouseRelease(ui.window, left, none, QPoint(w // 2 + 175, h // 3))
    assert ui.until(lambda: ui.app.engine.get("video-pan-x") > 0.03)
    ui.app.player.setZoom(0)

    ui.click_at(w - 6, h - 6)  # empty corner of the control bar
    ui.wait(900)
    assert not ui.player.value("paused")
    ui.click_at(w // 2, h // 3)  # the picture itself still pauses
    assert ui.until(lambda: ui.player.value("paused"), 3)


@gui
def test_new_shortcut_is_shown_at_once(ui):
    from PySide6.QtCore import Qt

    ui.app.controller.navigate("settings")
    ui.wait(300)
    ui.click_text("Espacio")
    assert ui.find(text="Pulsa teclas…") is not None
    ui.key(Qt.Key.Key_K)
    ui.wait(200)
    assert ui.find(text="Pulsa teclas…") is None
    assert ui.find(text="K") is not None


@gui
def test_equalizer_sliders_follow_presets(ui):
    ui.open_video("azul.mp4")
    ui.app.player.equalizerPreset("Más graves")
    stored = ui.player.value("equalizer")
    assert list(stored)[0] > 0
    page = ui.with_property("panelTab")
    page.setProperty("panelTab", "audio")
    page.setProperty("panelOpen", True)
    ui.wait(300)
    sliders = [i for i in ui.items() if i.metaObject().indexOfProperty("stepSize") >= 0
               and i.property("from") == -12]
    assert sorted(s.property("value") for s in sliders) == sorted(float(v) for v in stored)


@gui
def test_lists_keep_their_place(ui):
    for i in range(80):
        Image.new("RGB", (60, 40), (i * 3, 80, 90)).save(ui.folder / f"n{i:02}.jpg")
    ui.app.library.rescan()
    assert ui.until(lambda: not ui.app.library.scanning)
    ui.app.controller.navigate("images")
    ui.wait(500)
    grid = ui.with_property("cellWidth")
    grid.setProperty("contentY", 600)
    ui.wait(200)
    model = ui.app.library.grid
    ui.app.library.toggleFavorite([model.rows()[20]["path"]])
    ui.wait(300)
    assert grid.property("contentY") == 600

    ui.app.controller.openFrom(model, 20)
    ui.wait(400)
    ui.app.controller.back()
    ui.wait(400)
    assert ui.with_property("cellWidth").property("contentY") == 600

    playlist = ui.app.library.createPlaylist("Larga", [r["path"] for r in model.rows()[:40]])
    ui.app.controller.navigate("playlists", str(playlist))
    ui.wait(400)
    view = ui.find(spacing=4, keptY=0)
    view.setProperty("contentY", 900)
    ui.wait(200)
    ui.app.library.moveInPlaylist(playlist, 20, 21)
    ui.wait(400)
    assert abs(view.property("contentY") - 900) < 2


@gui
def test_history_actions_run_once_per_file(ui, tmp_path):
    for _ in range(3):
        ui.app.controller.openFiles([str(ui.folder / "foto2.jpg")])
        ui.wait(100)
        ui.app.viewer.close()
    ui.app.controller.navigate("history")
    ui.app.library.grid.selectAll()
    selection = ui.app.library.grid.selection()
    assert selection == [str(ui.folder / "foto2.jpg")]
    target = tmp_path / "copias"
    target.mkdir()
    ui.app.library.copyFiles(selection, str(target))
    assert ui.until(lambda: os.listdir(target) == ["foto2.jpg"])


@gui
def test_missing_entry_does_not_stop_autoplay(ui):
    ui.open_video("azul.mp4")
    files = [str(ui.folder / n) for n in ("azul.mp4", "no-esta.mp4", "rojo.mkv")]
    ui.app.player.open(files, 0)
    assert ui.until(lambda: ui.player.value("duration") > 0)
    ui.app.player.seek(ui.player.value("duration") - 0.6)
    assert ui.until(lambda: ui.player.value("path").endswith("rojo.mkv"))
    assert ui.player.value("error") == ""


@gui
def test_opening_a_known_folder_shows_it(ui):
    ui.app.controller.openFiles([str(ui.folder)])
    assert ui.app.controller.property("page") == "folders"
    assert ui.app.controller.property("argument") == str(ui.folder.resolve())
    assert ui.app.library.grid.property("count") > 0


@gui
@posix_only
def test_names_that_are_not_text_are_reported_not_fatal(ui):
    bad = os.fsencode(str(ui.folder)) + b"/foto1\xff.jpg"
    shutil.copy(ui.folder / "foto1.jpg", bad)
    messages = []
    ui.app.library.message.connect(lambda text, error: messages.append(text))
    Image.new("RGB", (10, 10)).save(ui.folder / "nueva.jpg")
    ui.app.library.rescan()
    assert ui.until(lambda: any("texto válido" in m for m in messages))
    ui.app.controller.openFiles([str(ui.folder / "foto1.jpg")])
    for _ in range(5):
        ui.app.viewer.next()
        ui.wait(100)
    assert ui.app.viewer.state.value("name").isprintable()


@gui
def test_the_page_behind_the_player_gets_no_keys(ui):
    from PySide6.QtCore import Qt

    ui.app.controller.navigate("videos")
    ui.wait(400)
    grid = ui.with_property("cellWidth")
    grid.forceActiveFocus()
    grid.setProperty("currentIndex", 0)
    ui.key(Qt.Key.Key_Return)
    assert ui.until(lambda: ui.player.value("duration") > 0 and not ui.player.value("paused"))
    first = ui.player.value("path")
    ui.key(Qt.Key.Key_N)
    assert ui.until(lambda: ui.player.value("path") != first and ui.player.value("duration") > 0)
    second = ui.player.value("path")
    ui.key(Qt.Key.Key_Return)
    ui.wait(400)
    assert ui.player.value("path") == second

    ui.app.controller.back()
    ui.wait(300)
    ui.key(Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)  # focus the search box
    ui.app.controller.openFiles([str(ui.folder / "azul.mp4")])
    assert ui.until(lambda: ui.player.value("path").endswith("azul.mp4")
                    and not ui.player.value("paused"))
    ui.key(Qt.Key.Key_Space)
    assert ui.until(lambda: ui.player.value("paused"), 3)
    assert ui.app.controller.property("page") == "player"


@gui
def test_another_section_or_playlist_starts_at_the_top(ui):
    for i in range(80):
        Image.new("RGB", (60, 40), (i * 3, 80, 90)).save(ui.folder / f"n{i:02}.jpg")
    ui.app.library.rescan()
    assert ui.until(lambda: not ui.app.library.scanning)
    model = ui.app.library.grid
    ui.app.controller.navigate("images")
    ui.wait(400)
    ui.app.library.toggleFavorite([r["path"] for r in model.rows()[:30]])
    grid = ui.with_property("cellWidth")
    grid.positionViewAtEnd()
    ui.wait(200)
    ui.app.controller.navigate("favorites")
    ui.wait(400)
    grid = ui.with_property("cellWidth")
    assert grid.property("contentY") == grid.property("originY")

    paths = [r["path"] for r in model.rows()]
    lists = [ui.app.library.createPlaylist(name, paths) for name in ("A", "B")]
    ui.app.controller.navigate("playlists", str(lists[0]))
    ui.wait(400)
    view = ui.find(spacing=4, keptY=0)
    view.setProperty("contentY", 900)
    ui.wait(200)
    ui.app.controller.navigate("playlists", str(lists[1]))
    ui.wait(400)
    assert view.property("contentY") == 0


@gui
def test_the_user_is_told_about_a_damaged_library(qapp, folder, monkeypatch):
    from lumbre import app as application
    from lumbre.core import paths

    database = paths.data_dir() / "lumbre.db"
    database.write_bytes(b"not a database" * 100)
    messages = []
    from lumbre.ui.app_controller import AppController
    original = AppController.__init__

    def listening(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.toast.connect(lambda text, error: messages.append(text))

    monkeypatch.setattr(AppController, "__init__", listening)
    driver = Driver(qapp, folder)
    assert any("dañada" in m for m in messages)
    assert driver.close() == []


@gui
def test_trashing_or_presenting_a_single_edited_picture(ui):
    state = edit_first_photo(ui)
    viewer = ui.app.viewer
    viewer.items, viewer.index = [viewer.items[viewer.index]], 0
    viewer.setSlideshow(True)  # one picture: nothing to present, nothing to lose
    assert state.value("canUndo") and not state.value("slideshow")
    viewer.files_removed(list(viewer.items))
    assert not state.value("active")


def test_recovery_by_several_copies_keeps_the_damaged_file(tmp_path):
    code = ("import sys; from lumbre.db.database import open_or_recover; "
            "open_or_recover(sys.argv[1])[0].close()")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    for round_ in range(10):
        directory = tmp_path / str(round_)
        directory.mkdir()
        (directory / "l.db").write_bytes(b"damaged!" * 200)
        runs = [subprocess.Popen([sys.executable, "-c", code, str(directory / "l.db")], env=env,
                                 stderr=subprocess.PIPE) for _ in range(3)]
        for run in runs:
            _, errors = run.communicate(timeout=60)
            assert run.returncode == 0, errors.decode()
        backups = [f for f in directory.iterdir() if ".danada-" in f.name]
        assert [f.read_bytes()[:8] for f in backups] == [b"damaged!"]


@posix_only
def test_moving_a_link_reached_through_a_linked_folder(tmp_path):
    (tmp_path / "deep" / "links").mkdir(parents=True)
    (tmp_path / "deep" / "real.mp4").write_bytes(b"data")
    (tmp_path / "deep" / "links" / "l.mp4").symlink_to("../real.mp4")
    (tmp_path / "shortcut").symlink_to(tmp_path / "deep" / "links")
    (tmp_path / "out").mkdir()
    moved = fileops.move_to(tmp_path / "shortcut" / "l.mp4", tmp_path / "out")
    assert moved.read_bytes() == b"data"
