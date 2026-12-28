"""Updating: finding a newer build, downloading it, and putting it in place."""
import hashlib
import json
import os
import subprocess
import sys
import threading
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from conftest import HAS_DISPLAY
from lumbre.services import updater
from test_app import Driver, folder, originals, ui  # noqa: F401 (fixtures)

gui = pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display (xvfb-run)")
NEW = {"Lumbre.exe": b"new program", "_internal/code.bin": b"new code", "LEEME.txt": b"new notes"}


class Site:
    """The downloads page, served from this computer."""

    def __init__(self, root: Path, address: str):
        self.root, self.address = root, address

    def publish(self, version: str = "1.1", files: dict = NEW, **changes) -> None:
        packed = self.root / "download" / f"v{version}" / "Lumbre-Windows.zip"
        packed.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(packed, "w") as archive:
            for name, data in files.items():
                archive.writestr(f"Lumbre/{name}", data)
        data = packed.read_bytes()
        self.manifest({"compilacion": 15, "version": version, "bytes": len(data),
                       "sha256": hashlib.sha256(data).hexdigest(), **changes})

    def manifest(self, content: dict) -> None:
        where = self.root / "latest" / "download" / "actualizacion.json"
        where.parent.mkdir(parents=True, exist_ok=True)
        where.write_text(json.dumps(content), encoding="utf-8")


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setenv("LUMBRE_HOME", str(tmp_path / "home"))
    for name in ("http_proxy", "HTTP_PROXY"):
        monkeypatch.delenv(name, raising=False)
    root = tmp_path / "site"
    root.mkdir()

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield Site(root, f"http://127.0.0.1:{server.server_address[1]}")
    server.shutdown()
    server.server_close()


def installed(where: Path) -> Path:
    """A folder with an older Lumbre in it, and something of the person's beside it."""
    (where / "_internal").mkdir(parents=True)
    (where / "_internal" / "code.bin").write_bytes(b"old code")
    (where / "_internal" / "gone.bin").write_bytes(b"not in the new one")
    (where / "Lumbre.exe").write_bytes(b"old program")
    (where / "mis notas.txt").write_text("mine")
    return where


def downloaded(site: Site) -> Path:
    release = updater.latest(site.address)
    return updater.unpack(updater.download(release, site.address, updater.staging_folder()))


def test_the_newest_release_is_found_downloaded_and_unpacked(site):
    site.publish()
    release = updater.latest(site.address)
    assert (release.build, release.version) == (15, "1.1")
    seen = []
    program = updater.unpack(
        updater.download(release, site.address, updater.staging_folder(), seen.append))
    assert (program / "Lumbre.exe").read_bytes() == b"new program"
    assert seen[-1] == 1.0
    assert not (program.parent / "Lumbre-Windows.zip").exists()


def test_nothing_published_yet_is_not_an_error(site):
    assert updater.latest(site.address) is None


@pytest.mark.parametrize("change", [
    {"version": "../../otro"}, {"sha256": "abc"}, {"compilacion": 0}, {"bytes": -1},
    {"compilacion": "mucho"},
])
def test_information_that_is_not_what_it_should_be_is_refused(site, change):
    site.publish(**change)
    with pytest.raises(updater.UpdateError):
        updater.latest(site.address)


@pytest.mark.parametrize("change", [{"sha256": "0" * 64}, {"bytes": 10}, {"bytes": 100_000}])
def test_a_file_that_is_not_the_published_one_is_thrown_away(site, change):
    site.publish(**change)
    with pytest.raises(updater.UpdateError):
        downloaded(site)
    assert not (updater.staging_folder() / "Lumbre-Windows.zip").exists()


def test_a_download_without_the_whole_program_is_refused(site):
    site.publish(files={"Lumbre.exe": b"only this"})
    with pytest.raises(updater.UpdateError):
        downloaded(site)


def test_only_this_computer_can_stand_in_for_the_downloads_page(monkeypatch):
    monkeypatch.setenv("LUMBRE_UPDATE_URL", "http://example.com/releases")
    assert updater.releases_url() == updater.RELEASES
    monkeypatch.setenv("LUMBRE_UPDATE_URL", "http://127.0.0.1:8000/")
    assert updater.releases_url() == "http://127.0.0.1:8000"


@pytest.mark.parametrize("version, than, expected", [
    ("1.1", "1.0", True), ("1.10", "1.9", True), ("2.0", "1.9", True), ("1.0.1", "1.0", True),
    ("1.0", "1.0", False), ("1.0.0", "1.0", False), ("1.0", "1.1", False),
])
def test_which_version_is_newer(version, than, expected):
    assert updater.newer(version, than) is expected


def test_the_two_places_that_say_the_version_agree():
    project = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert f'\nversion = "{updater.current_version()}"\n' in project


def test_the_release_carries_what_the_program_looks_for():
    workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "windows.yml").read_text(
        encoding="utf-8")
    publishing = workflow[workflow.index("gh release create"):]
    assert publishing.startswith('gh release create "v$version" ')  # where download() looks
    assert f"dist/{updater.ARCHIVE} dist/{updater.MANIFEST}" in publishing
    for name in ("compilacion", "version", "sha256", "bytes"):
        assert f'"{name}": ' in workflow


def test_updating_swaps_the_program_and_nothing_else(site, tmp_path):
    site.publish()
    program, target = downloaded(site), installed(tmp_path / "Lumbre con ñ")
    updater.apply_update(program, target)
    assert (target / "Lumbre.exe").read_bytes() == b"new program"
    assert (target / "_internal" / "code.bin").read_bytes() == b"new code"
    assert not (target / "_internal" / "gone.bin").exists()
    assert (target / "LEEME.txt").read_bytes() == b"new notes"
    assert (target / "mis notas.txt").read_text() == "mine"
    updater.clean_up(target)
    assert sorted(p.name for p in target.iterdir()) == [
        "LEEME.txt", "Lumbre.exe", "_internal", "mis notas.txt"]
    assert not updater.staging_folder().exists()


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows keeps a file in use in place")
def test_an_update_that_cannot_finish_leaves_the_old_program(site, tmp_path):
    site.publish()
    program, target = downloaded(site), installed(tmp_path / "Lumbre")
    with open(target / "Lumbre.exe", "rb"):  # in use: it cannot be renamed
        with pytest.raises(OSError):
            updater.apply_update(program, target, attempts=2, pause=0.01)
    assert (target / "Lumbre.exe").read_bytes() == b"old program"
    assert (target / "_internal" / "code.bin").read_bytes() == b"old code"
    assert sorted(p.name for p in target.iterdir()) == ["Lumbre.exe", "_internal", "mis notas.txt"]


def test_a_folder_that_is_not_lumbre_is_left_alone(site, tmp_path):
    site.publish()
    program, other = downloaded(site), tmp_path / "fotos"
    other.mkdir()
    with pytest.raises(OSError):
        updater.apply_update(program, other)
    assert list(other.iterdir()) == []


def test_the_new_program_waits_for_the_old_one_and_reopens(site, tmp_path, monkeypatch):
    site.publish()
    program, target = downloaded(site), installed(tmp_path / "Lumbre")
    started = []
    monkeypatch.setattr(sys, "executable", str(program / "Lumbre.exe"))
    monkeypatch.setattr(updater, "_launch", lambda args, where: started.append((args, where)))
    old = subprocess.Popen([os.path.realpath(sys._base_executable), "-c",
                            "import time; time.sleep(1.5)"])
    assert not updater._wait_for_exit(old.pid, 0.1)
    assert updater.run_helper(str(target), old.pid) == 0
    assert old.poll() is not None
    assert started == [([str(target / "Lumbre.exe"), "--updated"], target)]
    assert (target / "Lumbre.exe").read_bytes() == b"new program"


# ----- in the interface -----------------------------------------------------------------

@pytest.fixture
def published(site, tmp_path, monkeypatch, qapp):
    """A packaged Lumbre 1.0, installed in a folder, with 1.1 published."""
    target = installed(tmp_path / "instalado")
    site.publish()
    started = []
    monkeypatch.setattr(updater, "current_build", lambda: 14)
    monkeypatch.setattr(updater, "current_version", lambda: "1.0")
    monkeypatch.setattr(updater, "installed_folder", lambda: target)
    monkeypatch.setattr(updater, "releases_url", lambda: site.address)
    monkeypatch.setattr(updater, "start_install", lambda *args: started.append(args))
    qapp.setQuitOnLastWindowClosed(False)  # closing must not end the whole test run
    yield site, target, started
    qapp.setQuitOnLastWindowClosed(True)


@gui
def test_the_notice_downloads_closes_and_hands_over(published, ui):
    _, target, started = published
    ui.app.updates.start()
    assert ui.until(lambda: ui.find(text="Actualizar") is not None, 8), "no notice"
    assert started == []
    ui.click_text("Actualizar")
    assert ui.until(lambda: not ui.window.isVisible(), 10), "the window did not close"
    assert started == []  # only once everything is saved and shut
    assert ui.app.warnings == []
    ui.app.shutdown()
    [(program, folder_, pid)] = started
    assert (program / "Lumbre.exe").read_bytes() == b"new program"
    assert folder_ == target and pid == os.getpid()


@gui
def test_the_notice_waits_until_the_video_is_left(published, ui):
    ui.open_video("azul.mp4")
    ui.app.updates.start()
    assert ui.until(lambda: ui.app.updates.property("status") == "available", 8)
    ui.wait(300)
    assert ui.find(text="Actualizar") is None
    ui.app.controller.back()
    # leaving a video says first that it was paused: one question at a time
    assert ui.until(lambda: ui.find(text="Entendido") is not None, 5)
    assert ui.find(text="Actualizar") is None
    ui.click_text("Entendido")
    assert ui.until(lambda: ui.find(text="Actualizar") is not None, 5)
    ui.click_text("Ahora no")
    assert ui.until(lambda: ui.find(text="Actualizar") is None, 5)
    assert ui.app.warnings == []


@gui
def test_settings_check_on_request_and_can_stop_the_check_on_opening(published, ui):
    site_, _, started = published
    ui.app.settings_ui.set("check_updates", False)
    ui.app.updates.start()
    ui.wait(300)
    assert ui.app.updates.property("status") == "idle"
    site_.publish("1.0")  # the one already installed, even if it was packaged again
    ui.app.controller.navigate("settings", "")
    ui.click_text("Buscar ahora")
    assert ui.until(lambda: ui.app.updates.property("status") == "current", 8)
    assert ui.until(lambda: ui.find(text="Estás al día.") is not None, 3)
    assert started == [] and ui.app.warnings == []


@gui
def test_without_connection_nothing_is_said_unless_asked(published, ui):
    ui.app.updates._base = "http://127.0.0.1:9"  # nothing listens there
    ui.app.updates.start()
    assert ui.until(lambda: ui.app.updates.property("status") == "idle", 25)
    ui.app.updates.check()
    assert ui.until(lambda: ui.app.updates.property("status") == "error", 25)
    assert "conexión" in ui.app.updates.property("problem")
    assert ui.app.warnings == []
