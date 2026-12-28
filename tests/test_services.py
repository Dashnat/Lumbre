import sys
from pathlib import Path

import pytest

from lumbre.services import fileops, m3u


def test_rename_copy_move_never_overwrite(tmp_path):
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_text("A")
    b.write_text("B")
    with pytest.raises(fileops.FileOpError):
        fileops.rename(a, "b")
    for bad in ("", "..", "x/y", "a\x00"):
        with pytest.raises(fileops.FileOpError):
            fileops.rename(a, bad)
    renamed = fileops.rename(a, "nuevo")
    assert renamed.name == "nuevo.mp4" and not a.exists()
    other = tmp_path / "other"
    other.mkdir()
    (other / "b.mp4").write_text("keep")
    copy = fileops.copy_to(b, other)
    assert copy.name == "b (2).mp4" and (other / "b.mp4").read_text() == "keep"
    moved = fileops.move_to(b, other)
    assert moved.name == "b (3).mp4" and not b.exists()


def test_trash_moves_to_wastebasket(tmp_path, monkeypatch, qapp):
    (tmp_path / "xdg").mkdir()  # Qt needs the data directory to exist
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    victim = tmp_path / "victim.jpg"
    victim.write_text("x")
    fileops.trash(victim)
    assert not victim.exists()
    if sys.platform.startswith("linux"):  # elsewhere it goes to the system's own bin
        assert (tmp_path / "xdg" / "Trash" / "files" / "victim.jpg").read_text() == "x"
    with pytest.raises(fileops.FileOpError):
        fileops.trash(victim)


def test_m3u_round_trip_and_filtering(tmp_path):
    for name in ("uno.mp4", "#dos.mp4", "doc.txt"):
        (tmp_path / name).write_text("x")
    out = m3u.write(tmp_path / "lista", [str(tmp_path / "uno.mp4"), str(tmp_path / "#dos.mp4")])
    assert out.suffix == ".m3u8"
    paths, skipped = m3u.read(out)
    assert [Path(p).name for p in paths] == ["uno.mp4", "#dos.mp4"] and skipped == 0
    out.write_text("#EXTM3U\nhttp://example.com/a.mp4\ndoc.txt\nnada.mp4\nuno.mp4\n")
    paths, skipped = m3u.read(out)
    assert len(paths) == 1 and skipped == 3
