"""Lists, covers, music, folder tiles and saving picture changes into a video."""
import io
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import Qt

from conftest import HAS_DISPLAY
from lumbre.db import database as database_module
from lumbre.db.database import Database
from lumbre.services import listfile, videoexport

gui = pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display (xvfb-run)")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def picture_bytes(colour) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (120, 120), colour).save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    """A small video, a tagged song with a cover and a video with a cover attached."""
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is needed to generate test media")
    from mutagen.id3 import APIC, ID3, TIT2, TPE1

    root = tmp_path_factory.mktemp("clips")
    ffmpeg("-f", "lavfi", "-i", "color=c=0x606060:size=320x180:rate=25:duration=4",
           "-f", "lavfi", "-i", "sine=duration=4", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-shortest", root / "clip.mp4")
    ffmpeg("-f", "lavfi", "-i", "sine=duration=6", "-c:a", "libmp3lame", root / "cancion.mp3")
    tags = ID3()
    tags.add(TIT2(encoding=3, text="Brisa"))
    tags.add(TPE1(encoding=3, text="Los Faros"))
    tags.add(APIC(encoding=3, mime="image/png", type=3, data=picture_bytes((10, 200, 30))))
    tags.save(root / "cancion.mp3")
    (root / "art.png").write_bytes(picture_bytes((200, 30, 30)))
    ffmpeg("-i", root / "clip.mp4", "-attach", root / "art.png", "-metadata:s:t", "mimetype=image/png",
           "-metadata:s:t", "filename=cover.png", "-c", "copy", root / "portada.mkv")
    (root / "art.png").unlink()
    return root


# ----- lists ------------------------------------------------------------------------
def test_a_list_file_finds_the_files_again_on_another_computer(tmp_path):
    here, there = tmp_path / "here", tmp_path / "there"
    for folder in (here, there):
        folder.mkdir()
    for name in ("a.mp4", "b.mp3"):
        (here / name).write_bytes(b"x")
    saved = listfile.write(tmp_path / "mi lista", "Viaje", [str(here / "a.mp4"), str(here / "b.mp3")])
    assert saved.suffix == ".lumbre"
    with pytest.raises(FileExistsError):
        listfile.write(tmp_path / "mi lista", "Viaje", [])

    for name in ("a.mp4", "b.mp3"):  # the other computer keeps them somewhere else
        shutil.move(here / name, there / name)
    library = {p.name: str(p) for p in there.iterdir()}
    name, paths, missing = listfile.read(saved, library.get)
    assert name == "Viaje" and missing == 0
    assert [Path(p) for p in paths] == [there / "a.mp4", there / "b.mp3"]


def test_the_old_library_is_upgraded_without_losing_anything(tmp_path):
    import sqlite3

    path = tmp_path / "v1.db"
    old = sqlite3.connect(path)
    old.executescript(database_module._SCHEMA)
    old.execute("INSERT INTO folders(id, path, added_at) VALUES(1, '/v', 1)")
    old.execute("INSERT INTO media(id, path, folder_id, kind, name, ext, search, size, mtime, ctime,"
                " added_at, favorite) VALUES(7, '/v/a.mp4', 1, 'video', 'a.mp4', 'mp4', 'a', 1, 1, 1, 1, 1)")
    old.execute("INSERT INTO playback(media_id, position, duration, finished, updated_at) VALUES(7, 42, 100, 0, 1)")
    old.execute("INSERT INTO history(media_id, opened_at) VALUES(7, 1)")
    old.execute("INSERT INTO playlists(id, name, created_at) VALUES(1, 'L', 1)")
    for position in range(3):
        old.execute("INSERT INTO playlist_items(playlist_id, position, path) VALUES(1, ?, '/v/a.mp4')",
                    (position,))
    old.execute("PRAGMA user_version=1")
    old.commit()
    old.close()

    db = Database(path)
    try:
        row = db.get(7)
        assert row["favorite"] == 1 and row["position"] == 42 and row["imported"] == 0
        assert [r["id"] for r in db.history()] == [7]
        assert db.playlist_paths(1) == ["/v/a.mp4"], "repeated entries become one"
        db.upsert_media("/v/song.mp3", "audio", 1, 1, 1, 1)  # the new kind is accepted
    finally:
        db.close()


# ----- covers -------------------------------------------------------------------------
def test_songs_and_videos_give_their_own_covers(clips):
    from lumbre.library import coverart

    info, cover = coverart.read_audio(clips / "cancion.mp3")
    assert info["title"] == "Brisa" and info["artist"] == "Los Faros" and info["duration"] > 5
    assert cover == picture_bytes((10, 200, 30))
    art = coverart.full_cover(clips / "portada.mkv", "video")
    assert art is not None and art.getpixel((60, 60))[0] > 180
    assert coverart.full_cover(clips / "clip.mp4", "video") is None


# ----- saving picture changes ---------------------------------------------------------
def test_a_copy_carries_the_changes_and_the_original_stays(clips, tmp_path):
    source = tmp_path / "clip.mp4"
    shutil.copy(clips / "clip.mp4", source)
    before = source.read_bytes()
    target = videoexport.copy_name(source)
    assert target.name == "clip (editado).mp4"
    seen = []
    videoexport.encode(source, target, {"rotation": 90, "brightness": 40}, seen.append)
    assert source.read_bytes() == before and seen[-1] == 1.0
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
         "-of", "csv=p=0", str(target)], capture_output=True, text=True, check=True)
    assert probe.stdout.strip() == "180,320"
    frame = tmp_path / "frame.png"
    ffmpeg("-ss", "1", "-i", target, "-frames:v", "1", frame)
    assert Image.open(frame).convert("L").getpixel((90, 160)) > 130, "brighter than the grey 96"


def test_cancelling_leaves_nothing_behind(clips, tmp_path):
    source = tmp_path / "clip.mp4"
    shutil.copy(clips / "clip.mp4", source)
    before = source.read_bytes()
    stop = threading.Event()
    stop.set()
    with pytest.raises(videoexport.Cancelled):
        videoexport.replace(source, {"contrast": 20}, cancel=stop)
    assert source.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["clip.mp4"]


def test_rewriting_keeps_one_file_and_the_old_one_goes_to_the_bin(clips, tmp_path, monkeypatch):
    from lumbre.services import fileops

    source = tmp_path / "clip.mp4"
    shutil.copy(clips / "clip.mp4", source)
    before = source.read_bytes()
    binned = tmp_path / "bin"
    binned.mkdir()
    monkeypatch.setattr(fileops, "trash", lambda path: shutil.move(path, binned / "clip.mp4"))
    videoexport.replace(source, {"saturation": -50})
    assert source.read_bytes() != before and (binned / "clip.mp4").read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bin", "clip.mp4"]


# ----- in the application ---------------------------------------------------------------
@pytest.fixture
def app_ui(qapp, clips, tmp_path, monkeypatch):
    from test_app import HARMLESS, Driver

    monkeypatch.setenv("LUMBRE_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    (tmp_path / "xdg").mkdir()  # the recycle bin lives there
    root = tmp_path / "library"
    for folder in ("Viaje", "Fiesta"):
        (root / folder).mkdir(parents=True)
    for name in ("uno.mp4", "dos.mp4"):
        shutil.copy(clips / "clip.mp4", root / "Viaje" / name)
    shutil.copy(clips / "portada.mkv", root / "Fiesta" / "portada.mkv")
    shutil.copy(clips / "cancion.mp3", root / "cancion.mp3")
    for i, colour in enumerate(((200, 40, 40), (40, 160, 60))):
        Image.new("RGB", (320, 240), colour).save(root / "Viaje" / f"foto{i}.jpg")
    driver = Driver(qapp, root)
    driver.app.library.addFolder(str(root))
    assert driver.until(lambda: not driver.app.library.scanning)
    yield driver
    if not driver.app._closed:
        assert [w for w in driver.close() if not any(h in w for h in HARMLESS)] == []


def names(ui):
    return [r["name"] for r in ui.app.library.grid.rows()]


@gui
def test_videos_and_pictures_are_grouped_in_folder_tiles(app_ui):
    ui, c = app_ui, app_ui.app.controller
    c.navigate("videos")
    assert names(ui) == ["Fiesta", "Viaje"]
    c.openFrom(ui.app.library.grid, 1)
    assert names(ui) == ["dos.mp4", "uno.mp4"]
    c.navigate("images")
    assert names(ui) == ["Viaje"]
    c.navigate("music")
    assert [r["title"] for r in ui.app.library.grid.rows()] == ["Brisa"]
    row = ui.app.library.grid.rows()[0]
    assert ui.until(lambda: bool(ui.app.library.coverUrl(row["path"])))
    c.navigate("videos")
    ui.app.library.setFilter("grouped", False)
    assert sorted(names(ui)) == ["dos.mp4", "portada.mkv", "uno.mp4"]


@gui
def test_a_file_cannot_be_added_to_a_list_twice(app_ui):
    library = app_ui.app.library
    said = []
    library.message.connect(lambda text, error: said.append(text))
    song = str(app_ui.folder / "cancion.mp3")
    first = library.createPlaylist("Una", [song])
    library.addToPlaylist(first, [song])
    assert app_ui.app.db.playlist_paths(first) == [song]
    assert any("Ya está" in text for text in said)
    entry = library.listsFor([song])[0]
    assert entry["all"] and entry["some"] and entry["color"]


@gui
def test_going_back_pauses_and_explains_it_once(app_ui):
    ui = app_ui
    video = ui.folder / "Viaje" / "uno.mp4"
    notices = []
    ui.app.player.pausedOnBack.connect(lambda: notices.append(True))
    ui.app.controller.openFiles([str(video)])
    assert ui.until(lambda: ui.player.value("position") > 0.2)
    ui.app.controller.back()
    assert ui.until(lambda: ui.app.engine.get("pause"))
    assert ui.player.value("active") and notices == [True]
    ui.app.controller.showPlayer()
    ui.app.player.playPause()
    assert ui.until(lambda: not ui.player.value("paused"))
    ui.app.controller.back()
    assert ui.until(lambda: ui.app.engine.get("pause")) and notices == [True]

    ui.app.settings_ui.set("keep_playing_on_back", True)
    ui.app.controller.showPlayer()
    ui.app.player.playPause()
    assert ui.until(lambda: not ui.player.value("paused"))
    ui.app.controller.back()
    ui.wait(400)
    assert not ui.app.engine.get("pause")


@gui
def test_repeating_the_list_never_stops_between_files(app_ui):
    ui = app_ui
    c = ui.app.controller
    c.navigate("videos", str(ui.folder / "Viaje"))
    ui.app.player.setRepeat("all")
    c.playRows(0, False)
    seen = []
    for _ in range(3):  # round the list and back to the start
        assert ui.until(lambda: ui.player.value("duration") > 3 and not ui.player.value("paused"))
        current = ui.player.value("path")
        seen.append(Path(current).name)
        ui.app.player.seek(3.6)
        assert ui.until(lambda: ui.player.value("path") != current, 8)
        assert ui.until(lambda: not ui.app.engine.get("pause"), 5)
    assert seen == ["dos.mp4", "uno.mp4", "dos.mp4"]


@gui
def test_the_next_video_can_wait_paused(app_ui):
    ui = app_ui
    ui.app.settings_ui.set("end_action", "next_paused")
    ui.app.controller.navigate("videos", str(ui.folder / "Viaje"))
    ui.app.controller.playRows(0, False)
    assert ui.until(lambda: ui.player.value("duration") > 3)
    ui.app.player.seek(3.6)
    assert ui.until(lambda: ui.player.value("path").endswith("uno.mp4"), 8)
    ui.wait(600)
    assert ui.app.engine.get("pause") and ui.app.engine.get("time-pos") < 1


@gui
def test_leaving_an_adjusted_video_asks_and_saves_a_copy(app_ui):
    ui = app_ui
    player = ui.app.player
    video = ui.folder / "Viaje" / "uno.mp4"
    before = video.read_bytes()
    asked = []
    player.confirmSave.connect(lambda can, lossy: asked.append((can, lossy)))
    ui.app.controller.openFiles([str(video)])
    assert ui.until(lambda: ui.player.value("duration") > 3)

    player.setAdjustment("brightness", 30)
    player.confirmAdjustment("brightness")
    player.setAdjustment("brightness", 60)
    assert list(ui.player.value("pending")) == ["brightness"]
    player.revertAdjustment("brightness")
    assert ui.player.value("brightness") == 30 and list(ui.player.value("pending")) == []

    ui.app.controller.back()
    assert ui.app.controller.property("page") == "player" and asked == [(True, "")]
    player.cancelSave()
    assert ui.until(lambda: not ui.app.engine.get("pause")), "cancelling goes on playing"

    ui.app.controller.back()
    player.saveAndContinue(False)
    assert ui.until(lambda: ui.app.controller.page != "player", 30)
    assert video.read_bytes() == before
    assert (video.parent / "uno (editado).mp4").stat().st_size > 1000
    assert not player.unsaved()


@gui
def test_the_interface_size_changes_without_restarting(app_ui):
    from PySide6.QtCore import QPointF

    ui = app_ui
    search = ui.find(iconName="search")

    def on_screen():
        top, bottom = search.mapToScene(QPointF(0, 0)), search.mapToScene(QPointF(0, search.height()))
        return bottom.y() - top.y()

    assert on_screen() == pytest.approx(search.height())
    ui.app.settings_ui.set("ui_scale", 1.3)
    ui.wait(300)
    assert on_screen() == pytest.approx(search.height() * 1.3)


@gui
def test_a_slideshow_without_repeating_stops_at_the_last_photo(app_ui):
    ui = app_ui
    ui.app.settings_ui.set("slideshow_loop", False)
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "foto0.jpg")])
    viewer = ui.app.viewer
    assert ui.until(lambda: not viewer.state.value("loading"))
    viewer.setSlideshow(True)
    viewer._slideshow_step()
    assert viewer.state.value("index") == 1 and viewer.state.value("slideshow")
    assert ui.until(lambda: not viewer.state.value("loading"))
    viewer._slideshow_step()
    assert viewer.state.value("index") == 1 and not viewer.state.value("slideshow")


@gui
def test_updating_the_video_that_is_open(app_ui):
    ui = app_ui
    player = ui.app.player
    video = ui.folder / "Viaje" / "uno.mp4"
    before = video.read_bytes()
    ui.app.controller.openFiles([str(video)])
    assert ui.until(lambda: ui.player.value("duration") > 3)
    player.setAdjustment("saturation", -60)
    ui.app.controller.back()
    player.saveAndContinue(True)
    assert ui.until(lambda: not ui.player.value("exporting") and ui.app.controller.page != "player", 30)
    assert video.read_bytes() != before
    assert [p for p in video.parent.iterdir() if p.name.startswith(".")] == []
    assert ui.player.value("active") and ui.player.value("saturation") == 0
    assert ui.until(lambda: ui.app.engine.get("pause"))


@gui
def test_imported_music_chosen_covers_and_saving_a_cover(app_ui, clips, tmp_path):
    ui = app_ui
    library = ui.app.library
    outside = tmp_path / "suelta.mp3"
    shutil.copy(clips / "cancion.mp3", outside)
    library.importFiles([outside.as_uri()])
    ui.app.controller.navigate("music")
    assert ui.until(lambda: "suelta.mp3" in names(ui))

    target = tmp_path / "caratula.png"
    library.saveCoverImage(str(outside), target.as_uri())
    assert Image.open(target).convert("RGB").getpixel((60, 60))[1] > 150

    before = library.coverUrl(str(outside))
    photo = ui.folder / "Viaje" / "foto0.jpg"
    library.setCover("media", str(outside), photo.as_uri())
    assert library.hasCover("media", str(outside))
    assert ui.until(lambda: library.coverUrl(str(outside)) not in ("", before))
    library.clearCover("media", str(outside))
    assert not library.hasCover("media", str(outside))

    library.removeFromLibrary([str(outside)])
    assert ui.until(lambda: "suelta.mp3" not in names(ui)) and outside.exists()


# ----- found by the independent review -----------------------------------------------------
def test_the_new_video_survives_when_the_old_name_cannot_be_used(clips, tmp_path, monkeypatch):
    from lumbre.services import fileops

    source = tmp_path / "clip.mp4"
    shutil.copy(clips / "clip.mp4", source)
    binned = tmp_path / "bin"
    binned.mkdir()
    monkeypatch.setattr(fileops, "trash", lambda path: shutil.move(path, binned / "clip.mp4"))
    real = os.replace

    def locked(src, dst):
        if Path(dst) == source:
            raise PermissionError("in use")
        real(src, dst)

    monkeypatch.setattr(videoexport.os, "replace", locked)
    with pytest.raises(videoexport.ExportError, match="clip \\(editado\\)"):
        videoexport.replace(source, {"contrast": 30})
    assert (tmp_path / "clip (editado).mp4").stat().st_size > 1000
    assert (binned / "clip.mp4").is_file()


def test_play_next_shows_where_it_will_play():
    from lumbre.player.playqueue import PlayQueue

    queue = PlayQueue()
    queue.set(["a", "b", "c"], 1)
    queue.play_next("z")
    assert queue.items == ["a", "b", "z", "c"] and queue.current == "b"
    assert queue.move(1) == "z" and queue.move(1) == "c"
    queue.play_next("a")
    assert queue.items == ["b", "z", "c", "a"] and queue.current == "c"


@gui
def test_the_bar_follows_renames_and_removals(app_ui):
    ui = app_ui
    folder = ui.folder / "Viaje"
    ui.app.controller.navigate("videos", str(folder))
    ui.app.controller.playRows(0, False)
    assert ui.until(lambda: ui.player.value("duration") > 3)
    ui.app.controller.back()
    ui.app.player.setAdjustment("contrast", 20)
    ui.app.player.requestPreview(1.0)  # the hover preview keeps the file open too
    ui.wait(800)
    assert ui.app.library.renameFile(str(folder / "dos.mp4"), "tres")
    assert ui.until(lambda: ui.player.value("duration") > 3)
    assert ui.player.value("contrast") == 20 and ui.app.engine.get("pause")
    assert ui.player.value("path") == str(folder / "tres.mp4") and ui.player.value("title") == "tres"
    assert [r["name"] for r in ui.app.library.queue.rows()] == ["tres.mp4", "uno.mp4"]
    ui.app.player.setAdjustment("contrast", 0)
    ui.app.library.trashFiles([str(folder / "uno.mp4")])
    assert ui.until(lambda: [r["name"] for r in ui.app.library.queue.rows()] == ["tres.mp4"])


@gui
def test_a_silent_video_plays_from_the_bar(app_ui, clips):
    ui = app_ui
    silent = ui.folder / "Fiesta" / "mudo.mp4"
    ffmpeg("-i", clips / "clip.mp4", "-an", "-c", "copy", silent)
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "uno.mp4")])
    assert ui.until(lambda: ui.player.value("duration") > 3)
    ui.app.controller.back()
    ui.app.player.open([str(ui.folder / "Viaje" / "uno.mp4"), str(silent)], 0)
    ui.app.controller.back()
    ui.app.player.next()
    assert ui.until(lambda: ui.player.value("path") == str(silent) and ui.player.value("duration") > 3)
    ui.wait(300)
    assert ui.player.value("error") == ""


@gui
def test_back_before_the_video_loads_still_pauses(app_ui):
    ui = app_ui
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "uno.mp4")])
    ui.app.controller.back()  # no time to load
    assert ui.until(lambda: ui.player.value("duration") > 3)
    assert ui.until(lambda: ui.app.engine.get("pause"))


@gui
def test_unsaved_changes_are_asked_about_before_a_photo_and_on_close(app_ui):
    ui = app_ui
    asked = []
    ui.app.player.confirmSave.connect(lambda *a: asked.append(a))
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "uno.mp4")])
    assert ui.until(lambda: ui.player.value("duration") > 3)
    ui.app.player.setAdjustment("brightness", 40)
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "foto0.jpg")])
    assert ui.app.controller.property("page") == "player" and len(asked) == 1
    ui.app.player.cancelSave()
    ui.app.player.close()
    assert ui.player.value("active") and len(asked) == 2
    ui.app.player.discardAndContinue()
    assert not ui.player.value("active")


@gui
def test_music_goes_on_while_looking_at_photos(app_ui):
    ui = app_ui
    ui.app.controller.openFiles([str(ui.folder / "cancion.mp3")])
    assert ui.until(lambda: ui.player.value("duration") > 3)
    ui.app.controller.back()
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "foto0.jpg")])
    ui.wait(400)
    assert not ui.app.engine.get("pause")


# ----- covers written into the files -----------------------------------------------------------
def red_dot(picture):
    r, g, b = picture.convert("RGB").getpixel((picture.width // 2, picture.height // 2))
    return r > 200 and g < 60 and b < 60


def test_a_cover_written_into_a_file_travels_with_it(clips, tmp_path):
    import io

    from lumbre.library import coverart

    picture = Image.new("RGB", (2000, 2000), (230, 20, 20))
    song = tmp_path / "otra" / "cancion.mp3"
    video = tmp_path / "otra" / "clip.mp4"
    plain = tmp_path / "otra" / "tono.m4a"
    song.parent.mkdir()
    shutil.copy(clips / "cancion.mp3", song)
    shutil.copy(clips / "clip.mp4", video)
    ffmpeg("-f", "lavfi", "-i", "sine=duration=3", "-c:a", "aac", plain)
    before = coverart.read_audio(song)[0]
    for path in (song, video, plain):
        stamp = path.stat().st_mtime
        coverart.embed(path, picture)
        assert path.stat().st_mtime != stamp
    # read back as another computer would: from the file alone
    for path in (song, plain):
        with Image.open(io.BytesIO(coverart.read_audio(path)[1])) as img:
            assert red_dot(img) and max(img.size) == coverart.EMBED_SIDE
    with Image.open(io.BytesIO(coverart.video_attachment(video))) as img:
        assert red_dot(img)
    after = coverart.read_audio(song)[0]
    assert after["title"] == before["title"] and after["artist"] == before["artist"]
    assert [p for p in song.parent.iterdir() if p.name.startswith(".")] == []


def streams(path):
    """A fingerprint of the sound and video packets, pictures attached to the file aside."""
    done = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:V?", "-map", "0:a?",
                           "-c", "copy", "-f", "streamhash", "-"], capture_output=True, text=True)
    assert done.returncode == 0 and not done.stderr, done.stderr
    return done.stdout


@pytest.mark.parametrize("layout", [[], ["-movflags", "+faststart"]])
def test_writing_a_cover_leaves_sound_and_video_as_they_were(clips, tmp_path, layout):
    from lumbre.library import coverart

    video = tmp_path / "clip.mp4"
    ffmpeg("-i", clips / "clip.mp4", "-c", "copy", *layout, video)
    before = streams(video)
    for colour in ((230, 20, 20), (20, 20, 230)):  # the second replaces the first
        coverart.embed(video, Image.new("RGB", (800, 800), colour))
        assert streams(video) == before


def test_a_file_that_cannot_take_the_cover_is_left_alone(tmp_path):
    from lumbre.library import coverart
    from lumbre.services.fileops import FileOpError

    broken = tmp_path / "roto.mp4"
    broken.write_bytes(b"esto no es un video")
    with pytest.raises(FileOpError):
        coverart.embed(broken, Image.new("RGB", (64, 64)))
    assert broken.read_bytes() == b"esto no es un video"
    assert [p.name for p in tmp_path.iterdir()] == ["roto.mp4"]
    with pytest.raises(FileOpError, match="MP3"):
        coverart.embed(tmp_path / "peli.mkv", Image.new("RGB", (64, 64)))


@gui
def test_embedding_the_chosen_cover_from_the_app(app_ui, tmp_path):
    ui = app_ui
    library = ui.app.library
    photo = tmp_path / "roja.png"
    Image.new("RGB", (600, 600), (230, 20, 20)).save(photo)
    video = ui.folder / "Viaje" / "uno.mp4"
    ui.app.controller.openFiles([str(video)])
    assert ui.until(lambda: ui.player.value("duration") > 3)
    ui.app.controller.back()  # the file stays open in the bar while it is rewritten
    library.toggleFavorite([str(video)])
    library.setCover("media", str(video), photo.as_uri())
    said = []
    library.message.connect(lambda text, error: said.append((text, error)))
    library.embedCover(str(video))
    assert ui.until(lambda: not library.hasCover("media", str(video)), 30), said
    assert not any(error for _, error in said)
    assert ui.until(lambda: ui.player.value("duration") > 3) and ui.app.engine.get("pause")
    assert library.isFavorite(str(video))

    def shown():
        row = library.db.get_by_path(str(video))
        thumb = library.thumbnailer.path_for(row)
        return thumb.exists() and red_dot(Image.open(thumb))

    ui.app.controller.navigate("videos", str(video.parent))
    assert ui.until(shown, 30)


# ----- what belongs to each file -----------------------------------------------------------------
@gui
def test_speed_and_sound_stay_with_their_file(app_ui):
    ui = app_ui
    player, engine = ui.app.player, ui.app.engine
    one, two = str(ui.folder / "Viaje" / "uno.mp4"), str(ui.folder / "Viaje" / "dos.mp4")

    def open_file(path):
        player.open([path], 0)
        assert ui.until(lambda: ui.player.value("path") == path and ui.player.value("duration") > 3)
        ui.wait(200)

    open_file(one)
    player.setSpeed(4)
    player.equalizerPreset("Más graves")
    player.setNormalize(True)
    player.setAudioDelay(0.7)
    player.setSubtitleDelay(-1.2)
    player.toggleSubtitles()
    open_file(two)  # another file starts as recorded
    assert engine.get("speed") == 1 and engine.get("af") == [] and engine.get("audio-delay") == 0
    assert engine.get("sub-delay") == 0 and engine.get("sub-visibility")
    assert ui.player.value("speed") == 1 and not ui.player.value("normalize")
    assert list(ui.player.value("equalizer")) == [0.0] * 10
    open_file(one)  # and the first one keeps its own
    before = engine.get("time-pos")
    assert ui.until(lambda: engine.get("time-pos") > before + 1)
    # the engine took every filter: sound still comes out of the chain
    assert engine.get("audio-out-params") and "filter" not in engine.last_error.lower()
    assert engine.get("speed") == 4 and "equalizer" in str(engine.get("af"))
    assert "dynaudnorm" in str(engine.get("af")) and not engine.get("sub-visibility")
    assert engine.get("audio-delay") == pytest.approx(0.7)
    assert engine.get("sub-delay") == pytest.approx(-1.2)
    player.setSpeed(1)
    player.resetAudio()
    player.setSubtitleDelay(0)
    player.toggleSubtitles()
    assert ui.app.db.file_prefs(ui.app.db.get_by_path(one)["id"]) == {}


@gui
def test_sound_settings_follow_a_renamed_file_and_the_chosen_track(app_ui, clips):
    ui = app_ui
    player, engine = ui.app.player, ui.app.engine
    double = ui.folder / "Viaje" / "doble.mp4"
    ffmpeg("-i", clips / "clip.mp4", "-f", "lavfi", "-i", "sine=frequency=900:duration=8",
           "-map", "0:v", "-map", "0:a", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", double)
    other = str(ui.folder / "Viaje" / "uno.mp4")

    def open_file(path):
        player.open([path], 0)
        assert ui.until(lambda: ui.player.value("path") == path and ui.player.value("duration") > 3)
        ui.wait(300)

    open_file(str(double))
    player.setAudioTrack(2)
    player.setSpeed(1.5)
    open_file(other)
    assert engine.get("aid") == 1 and engine.get("speed") == 1
    ui.app.controller.back()
    assert ui.app.library.renameFile(str(double), "renombrado")
    open_file(str(double.with_name("renombrado.mp4")))
    assert engine.get("aid") == 2 and engine.get("speed") == 1.5


@gui
def test_equalizer_numbers_can_be_typed_and_are_shown_exactly(app_ui):
    ui = app_ui
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "uno.mp4")])
    assert ui.until(lambda: ui.player.value("duration") > 3)
    page = ui.with_property("panelTab")
    page.setProperty("panelTab", "audio")
    page.setProperty("panelOpen", True)
    ui.wait(400)
    ui.app.player.equalizerPreset("Más agudos")
    ui.wait(200)
    fields = [i for i in ui.items() if i.isVisible()
              and i.metaObject().indexOfProperty("decimals") >= 0
              and i.metaObject().indexOfProperty("picked") < 0 and i.property("decimals") is not None
              and str(i.property("suffix")) == "" and i.property("to") == 12]
    fields.sort(key=lambda f: f.mapToScene(f.boundingRect().topLeft()).x())  # left to right
    assert [f.property("text") for f in fields] == ["-2.5", "-3", "-2", "1", "2", "-1.5", "0.5",
                                                    "1.5", "2", "3.5"]
    fields[2].forceActiveFocus()
    fields[2].setProperty("text", "4,5")
    ui.key(Qt.Key.Key_Return)
    assert ui.until(lambda: list(ui.player.value("equalizer"))[2] == 4.5)
    assert "g=4.5" in str(ui.app.engine.get("af"))


def level(path, filters):
    """Peak and average level, in dB, of a file after these filters."""
    done = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af",
                           ",".join([*filters, "astats=measure_perchannel=none"]), "-f", "null", "-"],
                          capture_output=True, text=True, check=True)
    found = dict(line.split("] ")[-1].split(": ", 1) for line in done.stderr.splitlines()
                 if "level dB" in line)
    return float(found["Peak level dB"]), float(found["RMS level dB"])


#: The curves of the headphone app the user showed, in dB from 63 Hz to 16 kHz.
CURVES = {
    "Más graves": [2.2, 3.7, 3.7, 2.6, 1.2, 0.2, -0.5, -0.2, 0.6],
    "Suave": [0.1, 1.5, 2.2, 1.7, 0.9, 0.1, -1.9, -0.2, -0.2],
    "Dinámico": [1.7, 2.6, 2.2, 0.9, 0.3, 0.1, 0.4, 3.4, 2.4],
    "Claro": [-1.6, -1.2, 0.5, 1.0, 0.2, 0.0, 0.7, 3.3, 2.4],
    "Más agudos": [-3.6, -2.4, 0.7, 1.8, -0.8, 0.7, 2.4, 3.2, 3.5],
}


@pytest.mark.parametrize("name", list(CURVES))
def test_presets_follow_the_curves(tmp_path, name):
    from lumbre.player.engine import EQ_BANDS, EQ_PRESETS, audio_filters, equalizer_peak

    gains = EQ_PRESETS[name]
    peak = equalizer_peak(gains)
    measured = []
    for frequency in EQ_BANDS[1:]:
        tone = tmp_path / f"{frequency}.wav"
        ffmpeg("-f", "lavfi", "-i", f"sine=frequency={frequency}:sample_rate=48000:duration=2",
               "-c:a", "pcm_f32le", tone)
        # the preamp turns everything down by the peak: put it back to read the curve
        measured.append(level(tone, audio_filters(gains, False))[1] - level(tone, [])[1] + peak)
    assert measured == pytest.approx(CURVES[name], abs=0.8), [round(v, 1) for v in measured]


@pytest.mark.parametrize("name", ["Más graves", "Suave", "Dinámico", "Claro", "Más agudos", "Voces",
                                  "Cine", "todo al máximo"])
def test_no_preset_clips_a_loud_song(tmp_path, name):
    from lumbre.player.engine import EQ_PRESETS, audio_filters

    loud = tmp_path / "fuerte.wav"  # noise as loud as a recording can be, in 16 bits
    ffmpeg("-f", "lavfi", "-i", "anoisesrc=color=pink:sample_rate=48000:duration=3:amplitude=1",
           "-af", "volume=12dB", "-c:a", "pcm_s16le", loud)
    gains = EQ_PRESETS.get(name, [12.0] * 10)
    bands = [f for f in audio_filters(gains, False) if f.startswith("equalizer")]
    assert level(loud, ["aformat=sample_fmts=fltp", *bands])[0] > 0.5  # bands alone overflow
    assert level(loud, audio_filters(gains, False))[0] <= -0.2


# ----- one equalizer for all music, another for all videos ---------------------------------------
@gui
def test_one_equalizer_for_all_music_or_all_videos(app_ui):
    from lumbre.player.engine import EQ_PRESETS

    ui = app_ui
    player, settings = ui.app.player, ui.app.settings_ui
    first, second = str(ui.folder / "cancion.mp3"), str(ui.folder / "otra.mp3")
    shutil.copy(first, second)
    video = str(ui.folder / "Viaje" / "uno.mp4")
    flat, bass, clear = (EQ_PRESETS[n] for n in ("Normal", "Más graves", "Claro"))

    def open_file(path, bands):
        player.open([path], 0)
        assert ui.until(lambda: ui.player.value("path") == path and ui.player.value("duration") > 3)
        ui.wait(200)
        assert list(ui.player.value("equalizer")) == bands
        assert ("equalizer" in str(ui.app.engine.get("af"))) == any(bands)

    open_file(first, flat)
    player.equalizerPreset("Más graves")
    settings.set("eq_shared_audio", True)  # the one being heard becomes the shared one
    assert ui.player.value("eqShared")
    open_file(second, bass)
    open_file(video, flat)  # videos are apart
    assert not ui.player.value("eqShared")
    player.equalizerPreset("Cine")
    open_file(second, bass)
    player.equalizerPreset("Claro")  # changed in one song, changed in all
    open_file(first, clear)
    player.setSharedEqualizer("audio", "Suave")  # as chosen from Settings
    assert list(ui.player.value("equalizer")) == EQ_PRESETS["Suave"]

    settings.set("eq_shared_video", True)  # no video open at that moment: they start flat
    open_file(video, flat)
    player.equalizerPreset("Claro")
    player.resetAudio()
    assert list(ui.player.value("equalizer")) == flat
    settings.set("eq_shared_video", False)
    open_file(video, EQ_PRESETS["Cine"])  # its own is still there
    settings.set("eq_shared_audio", False)
    open_file(first, bass)  # each file finds its own again
    open_file(second, flat)


@gui
def test_the_shared_equalizer_shows_in_settings_and_in_the_panel(app_ui):
    ui = app_ui
    ui.app.controller.openFiles([str(ui.folder / "Viaje" / "uno.mp4")])
    assert ui.until(lambda: ui.player.value("duration") > 3)
    page = ui.with_property("panelTab")
    page.setProperty("panelTab", "audio")
    page.setProperty("panelOpen", True)
    ui.wait(300)
    assert any("solo para este archivo" in str(i.property("text")) for i in ui.items() if i.isVisible())
    ui.app.settings_ui.set("eq_shared_video", True)
    ui.wait(200)
    assert any("el mismo para todos los vídeos" in str(i.property("text"))
               for i in ui.items() if i.isVisible())
    ui.app.controller.navigate("settings")
    ui.wait(400)
    assert not ui.app.settings.get("back_notice_seen")  # that notice waits for a real "back"
    shown = [str(i.property("text")) for i in ui.items() if i.isVisible()]
    assert "Ecualizador de los vídeos" in shown and "Ecualizador de la música" not in shown
