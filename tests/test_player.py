import random

import pytest
from conftest import wait_until

from lumbre.player.engine import Engine, color_depth
from lumbre.player.playqueue import PlayQueue


def test_queue_navigation_repeat_and_shuffle():
    q = PlayQueue(random.Random(1))
    assert q.set(list("abcd"), 1) == "b"
    assert q.move(1) == "c" and q.move(-1) == "b"
    q.jump(3)
    assert q.move(1) is None
    q.repeat = "all"
    assert q.move(1) == "a"
    q.repeat = "one"
    assert q.move(1, automatic=True) == "a" and q.move(1) == "b"
    q.repeat = "off"
    q.set_shuffle(True)
    seen = [q.current]
    while (item := q.move(1)) is not None:
        seen.append(item)
    assert sorted(seen) == list("abcd") and seen[0] == "b"


def test_queue_replace_and_remove():
    q = PlayQueue()
    q.set(list("abc"), 1)
    q.replace("b", "B")
    assert q.current == "B"
    q.replace("a", None)
    assert q.items == ["B", "c"] and q.current == "B" and q.move(1) == "c"


def test_color_depth_of_pixel_formats():
    depths = {"yuv420p": 8, "nv12": 8, "rgba": 8, "yuv420p10": 10, "p010": 10, "p210": 10,
              "p012": 12, "gbrp12le": 12, "yuv444p16": 16}
    assert {name: color_depth(name) for name in depths} == depths


@pytest.fixture
def engine():
    instance = Engine(video_output="null")
    yield instance
    instance.terminate()


def _loaded(engine, path, start=0.0):
    flags = []
    engine.on_loaded = lambda: flags.append(True)
    engine.load(str(path), start)
    assert wait_until(lambda: flags and engine.get("time-pos") is not None)


def test_playback_controls(engine, media):
    _loaded(engine, media / "multi.mkv")
    assert 11 < engine.get("duration") < 13
    assert wait_until(lambda: engine.get("time-pos") > 0.3)
    engine.set("pause", True)
    frozen = engine.get("time-pos")
    engine.seek(7)
    assert wait_until(lambda: abs(engine.get("time-pos") - 7) < 0.3)
    engine.seek_by(-2)
    assert wait_until(lambda: abs(engine.get("time-pos") - 5) < 0.3), frozen
    engine.seek(999)
    assert wait_until(lambda: engine.get("eof-reached"))
    engine.set_speed(9)
    assert engine.get("speed") == 4.0
    engine.set_volume(-5)
    assert engine.get("volume") == 0


def test_resume_start_position(engine, media):
    _loaded(engine, media / "multi.mkv", start=6)
    assert engine.get("time-pos") >= 5.8


def test_tracks_and_subtitles(engine, media):
    _loaded(engine, media / "multi.mkv")
    audio = engine.tracks("audio")
    assert [t["label"] for t in audio] == ["Español", "Inglés"]
    engine.set("aid", audio[1]["id"])
    assert wait_until(lambda: engine.tracks("audio")[1]["selected"])
    assert [t["label"] for t in engine.tracks("sub")] == ["Español"]
    engine.set("sid", "no")
    assert not engine.tracks("sub")[0]["selected"]
    engine.set("sub-delay", 1.5)
    engine.set("audio-delay", -0.5)
    assert engine.get("sub-delay") == 1.5 and engine.get("audio-delay") == -0.5


def test_sidecar_subtitle_is_found(engine, media):
    _loaded(engine, media / "clip.mp4")
    assert wait_until(lambda: engine.tracks("sub"))
    assert "externo" in engine.tracks("sub")[0]["label"]
    assert wait_until(lambda: engine.get("sub-text") == "Hola desde Lumbre")


def test_processing_flip_aspect_and_info(engine, media):
    _loaded(engine, media / "multi.mkv")
    engine.set_audio_processing([6, 0, 0, 0, -3, 0, 0, 0, 0, 2], True)
    chain = str(engine.get("af"))
    assert "equalizer=f=31" in chain and "dynaudnorm" in chain
    engine.set_audio_processing([0] * 10, False)
    assert engine.get("af") == []
    engine.set_flip("h", True)
    engine.set_flip("v", True)
    assert engine.is_flipped("h") and engine.is_flipped("v")
    engine.set_flip("h", False)
    assert not engine.is_flipped("h") and engine.is_flipped("v")
    engine.set_aspect_mode("crop")
    assert engine.get("panscan") == 1.0
    engine.set_aspect_mode("stretch")
    assert engine.get("keepaspect") is False
    info = {r["label"]: r["value"] for r in engine.info()}
    assert info["Resolución"] == "640 × 360" and info["Profundidad de color"] == "8 bits"
    # "No" without a graphics card, "Sí (decoder)" with one
    acceleration = info["Aceleración por hardware"]
    assert acceleration == "No" or acceleration.startswith("Sí (")


def test_corrupt_file_reports_failure(engine, media):
    errors = []
    engine.on_failed = errors.append
    engine.load(str(media / "broken.mp4"))
    assert wait_until(lambda: errors)


def test_load_waits_for_surface(media):
    engine = Engine(video_output="libmpv")
    try:
        engine.load(str(media / "clip.mp4"))
        assert engine.get("path") is None
    finally:
        engine.terminate()
