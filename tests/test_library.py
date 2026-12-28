import shutil

from conftest import wait_until

from lumbre.db.database import Database
from lumbre.library import thumbnails
from lumbre.library.scanner import scan_folder


def _library(db, media, tmp_path):
    root = tmp_path / "lib"
    shutil.copytree(media, root)
    (root / ".hidden.jpg").write_bytes(b"x")
    folder = db.add_folder(str(root))
    return root, folder


def test_scan_detects_new_changed_deleted_and_returned(db, media, tmp_path):
    root, folder = _library(db, media, tmp_path)
    first = scan_folder(db, folder, str(root))
    names = {r["name"] for r in db.query()}
    assert first.added == len(names) >= 13
    assert "notes.txt" not in names and ".hidden.jpg" not in names

    assert scan_folder(db, folder, str(root)).added == 0
    photo = db.get_by_path(str(root / "photo.jpg"))
    db.set_favorite(photo["id"], True)
    (root / "photo.jpg").rename(tmp_path / "away.jpg")
    assert scan_folder(db, folder, str(root)).removed == 1
    assert db.query(favorites=True) == []
    (tmp_path / "away.jpg").rename(root / "photo.jpg")
    scan_folder(db, folder, str(root))
    assert [r["id"] for r in db.query(favorites=True)] == [photo["id"]]


def test_unavailable_root_keeps_index(db, media, tmp_path):
    root, folder = _library(db, media, tmp_path)
    scan_folder(db, folder, str(root))
    before = len(db.query())
    root.rename(tmp_path / "unplugged")
    assert scan_folder(db, folder, str(root)).unavailable
    assert len(db.query()) == before


def test_thumbnails_and_probe(media, tmp_path):
    video = thumbnails.generate(str(media / "multi.mkv"), "video", tmp_path / "v.jpg")
    assert (video["width"], video["height"]) == (640, 360)
    assert 11 < video["duration"] < 13 and (tmp_path / "v.jpg").stat().st_size > 1000
    photo = thumbnails.generate(str(media / "photo.jpg"), "image", tmp_path / "p.jpg")
    assert (photo["width"], photo["height"]) == (600, 800)  # EXIF rotation applied
    assert photo["taken_at"]
    assert thumbnails.generate(str(media / "broken.mp4"), "video", tmp_path / "b.jpg") == {}
    assert not (tmp_path / "b.jpg").exists()


def test_worker_handles_good_and_broken_files(media, tmp_path):
    path = str(tmp_path / "w.db")
    db = Database(path)
    done = {}
    worker = thumbnails.Thumbnailer(path, tmp_path / "cache", lambda i, p: done.__setitem__(i, p))
    ids = []
    for name, kind in (("clip.mp4", "video"), ("still.heic", "image"), ("broken.jpg", "image")):
        stat = (media / name).stat()
        ids.append(db.upsert_media(str(media / name), kind, stat.st_size, stat.st_mtime, 0))
        worker.request(db.get(ids[-1]))
    assert wait_until(lambda: len(done) == 3, 30)
    worker.stop()
    assert done[ids[0]] and done[ids[1]] and done[ids[2]] == ""
    assert db.unprobed() == []
    db.close()
