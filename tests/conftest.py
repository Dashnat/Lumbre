import os
import shutil
import subprocess
import sys
import time

import pytest

os.environ.setdefault("LUMBRE_AO", "null")


def wait_until(predicate, timeout=8.0, step=0.02, pump=None):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pump:
            pump()
        if predicate():
            return True
        time.sleep(step)
    return False


@pytest.fixture(scope="session")
def media(tmp_path_factory):
    """Small real media files generated once per run."""
    from PIL import Image

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is needed to generate test videos")
    root = tmp_path_factory.mktemp("media")
    srt = "1\n00:00:00,200 --> 00:00:05,000\nHola desde Lumbre\n"
    (root / "subs.srt").write_text(srt, encoding="utf-8")

    def ffmpeg(*args):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)

    video = ["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=12"]
    tone = ["-f", "lavfi", "-i", "sine=frequency=440:duration=12"]
    tone2 = ["-f", "lavfi", "-i", "sine=frequency=880:duration=12"]
    ffmpeg(*video, *tone, *tone2, "-i", str(root / "subs.srt"),
           "-map", "0", "-map", "1", "-map", "2", "-map", "3",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-c:s", "srt",
           "-metadata:s:a:0", "language=spa", "-metadata:s:a:1", "language=eng",
           "-metadata:s:s:0", "language=spa", str(root / "multi.mkv"))
    ffmpeg(*video, *tone, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
           "-t", "8", str(root / "clip.mp4"))
    # sidecar subtitle next to clip.mp4, to check automatic discovery
    (root / "clip.srt").write_text(srt, encoding="utf-8")
    (root / "subs.srt").unlink()

    photo = Image.new("RGB", (800, 600), (200, 40, 40))
    photo.paste((40, 160, 60), (0, 0, 400, 300))
    exif = Image.Exif()
    exif[271], exif[272], exif[0x0112] = "Canon", "EOS Prueba", 6
    sub = exif.get_ifd(0x8769)
    sub[36867], sub[34855] = "2024:05:17 18:30:00", 200
    sub[33437], sub[33434], sub[37386] = 2.8, 0.004, 50.0
    photo.save(root / "photo.jpg", exif=exif, quality=95)
    for name in ("still.png", "still.webp", "still.bmp", "still.tiff", "still.gif",
                 "still.heic", "still.avif"):
        photo.save(root / name)
    photo.resize((64, 64)).save(root / "still.ico")
    (root / "vector.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100">'
        '<rect width="200" height="100" fill="#336699"/></svg>')
    (root / "broken.jpg").write_bytes(b"\xff\xd8\xff this is not a picture")
    (root / "broken.mp4").write_bytes(os.urandom(4096))
    (root / "notes.txt").write_text("not media")
    return root


@pytest.fixture
def db(tmp_path):
    from lumbre.db.database import Database

    database = Database(tmp_path / "test.db")
    yield database
    database.close()


HAS_DISPLAY = sys.platform in ("win32", "darwin") or bool(
    os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
#: For behaviour that Windows cannot have (links without privileges, "\\" in names).
posix_only = pytest.mark.skipif(sys.platform == "win32", reason="not possible on Windows")


@pytest.fixture(scope="session")
def qapp():
    """One application for the whole run: with OpenGL when there is a display."""
    if HAS_DISPLAY:
        from lumbre.app import create_qt_app

        return create_qt_app(["tests"])
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.instance() or QGuiApplication([])
