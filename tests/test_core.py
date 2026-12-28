import json

import pytest

from lumbre.core.formats import kind_of
from lumbre.core.settings import DEFAULTS, Settings
from lumbre.core.text import fold, human_duration


def test_formats():
    assert kind_of("a/b.MKV") == "video"
    assert kind_of("foto.HeIc") == "image"
    assert kind_of("raw.NEF") == "image"
    assert kind_of("notes.txt") is None


def test_text():
    assert fold("Canción ÑANDÚ") == "cancion nandu"
    assert human_duration(3723) == "1:02:03"
    assert human_duration(None) == ""


def test_settings_persist_and_survive_damage(db):
    settings = Settings(db)
    settings.set("volume", 42)
    settings.set("shortcuts", {"mute": "Q"})
    again = Settings(db)
    assert again.get("volume") == 42.0
    assert again.get("shortcuts")["mute"] == "Q"
    assert again.get("shortcuts")["play_pause"] == "Space"  # defaults are merged
    db.set_setting("theme", "{not json")
    db.set_setting("resume", json.dumps("yes"))
    damaged = Settings(db)
    assert damaged.get("theme") == DEFAULTS["theme"]
    assert damaged.get("resume") is True


def test_media_query_search_and_favorites(db, tmp_path):
    folder = db.add_folder(str(tmp_path))
    a = db.upsert_media(str(tmp_path / "Canción.mp4"), "video", 10, 1.0, 1.0, folder)
    b = db.upsert_media(str(tmp_path / "sub" / "foto.jpg"), "image", 20, 2.0, 2.0, folder)
    assert [r["id"] for r in db.query(text="cancion")] == [a]
    assert [r["id"] for r in db.query(kind="image")] == [b]
    assert [r["id"] for r in db.query(directory=str(tmp_path))] == [a]
    assert [r["id"] for r in db.query(sort="size", descending=True)] == [b, a]
    assert db.query(text="100%_") == []
    db.set_favorite(a, True)
    assert [r["id"] for r in db.query(favorites=True)] == [a]


def test_resume_and_history(db, tmp_path):
    media = db.upsert_media(str(tmp_path / "v.mp4"), "video", 1, 1, 1)
    db.save_position(media, 3, 100)
    assert db.resume_position(media) == 0  # too early to matter
    db.save_position(media, 40, 100)
    assert db.resume_position(media) == 40
    assert [r["id"] for r in db.continue_watching()] == [media]
    db.save_position(media, 97, 100)
    assert db.resume_position(media) == 0  # finished
    assert db.continue_watching() == []
    db.add_history(media)
    db.add_history(media)
    assert len(db.history()) == 1


def test_remove_folder_keeps_favorites_and_nested_folders_merge(db, tmp_path):
    inner = db.add_folder(str(tmp_path / "a" / "b"))
    fav = db.upsert_media(str(tmp_path / "a" / "b" / "x.mp4"), "video", 1, 1, 1, inner)
    plain = db.upsert_media(str(tmp_path / "a" / "b" / "y.mp4"), "video", 1, 1, 1, inner)
    outer = db.add_folder(str(tmp_path / "a"))  # absorbs the inner one
    assert [f["path"] for f in db.folders()] == [str(tmp_path / "a")]
    with pytest.raises(ValueError):
        db.add_folder(str(tmp_path / "a" / "c"))
    db.set_favorite(fav, True)
    db.remove_folder(outer)
    assert db.get(plain) is None
    assert db.get(fav)["favorite"] == 1 and db.get(fav)["folder_id"] is None


def test_playlists(db):
    playlist = db.create_playlist("  Viaje ")
    db.set_playlist_paths(playlist, ["/b.mp4", "/a.mp4"])
    assert db.playlist_paths(playlist) == ["/b.mp4", "/a.mp4"]
    assert db.playlists()[0]["name"] == "Viaje" and db.playlists()[0]["count"] == 2
    with pytest.raises(ValueError):
        db.create_playlist("   ")
    db.delete_playlist(playlist)
    assert db.playlists() == []
