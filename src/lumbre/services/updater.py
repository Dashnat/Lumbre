"""Looking for a newer Lumbre, downloading it and putting it in place.

The packaged program asks the project's releases page for the latest build. To update, the new
program is unpacked aside, the running one closes, and the *new* one (still aside) swaps
``Lumbre.exe`` and ``_internal`` and starts it again. Nothing else in the folder is touched,
and the library lives somewhere else altogether (see core/paths.py).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lumbre import __version__
from lumbre.core import paths

log = logging.getLogger(__name__)

RELEASES = "https://github.com/Dashnat/Lumbre/releases"  # readable once the repository is public
MANIFEST = "actualizacion.json"
ARCHIVE = "Lumbre-Windows.zip"
PROGRAM = "Lumbre.exe"
INTERNAL = "_internal"
NOTES = ("LEEME.txt", "LICENCIAS.md", "LICENSE")
#: Written by the build; it is not there when running from the source code.
BUILD_FILE = Path(__file__).parents[1] / "ui" / "assets" / "compilacion.txt"
LARGEST = 2 * 1024**3  # anything bigger is not Lumbre


class UpdateError(Exception):
    """Something the person can be told, in the interface's language."""


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Release:
    build: int
    version: str
    sha256: str
    size: int


def current_build() -> int:
    try:
        return int(BUILD_FILE.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0


def current_version() -> str:
    return __version__


def newer(version: str, than: str) -> bool:
    """1.10 comes after 1.9, and 1.0.0 is the same version as 1.0."""
    def parts(text: str) -> tuple:
        numbers = [int(part) for part in text.split(".")]
        return tuple(numbers + [0] * (4 - len(numbers)))

    return parts(version) > parts(than)


def installed_folder() -> Path | None:
    """Where the packaged program is; None when there is nothing that could be replaced."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).parent


def releases_url() -> str:
    # tried out against a server on this same computer, never anywhere else
    override = os.environ.get("LUMBRE_UPDATE_URL", "")
    return override.rstrip("/") if override.startswith("http://127.0.0.1:") else RELEASES


def staging_folder() -> Path:
    return paths.cache_dir() / "actualizacion"


def _open(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": f"Lumbre/{__version__}"})
    return urllib.request.urlopen(request, timeout=20)


def latest(base: str) -> Release | None:
    """The newest published release, or None while nothing has been published."""
    try:
        with _open(f"{base}/latest/download/{MANIFEST}") as response:
            raw = response.read(65536)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise UpdateError(f"El sitio de descargas respondió con un error ({exc.code}).") from exc
    except (OSError, ValueError) as exc:
        raise UpdateError("No se pudo comprobar. Revisa tu conexión a internet.") from exc
    try:
        data = json.loads(raw)
        release = Release(int(data["compilacion"]), str(data["version"]),
                          str(data["sha256"]).lower(), int(data["bytes"]))
    except (ValueError, TypeError, KeyError) as exc:
        raise UpdateError("La información de la versión nueva no se entiende.") from exc
    # these end up in an address and decide what is run: only their exact shape passes
    if not (release.build > 0 and re.fullmatch(r"\d+(\.\d+){1,3}", release.version)
            and re.fullmatch(r"[0-9a-f]{64}", release.sha256) and 0 < release.size < LARGEST):
        raise UpdateError("La información de la versión nueva no se entiende.")
    return release


def download(release: Release, base: str, folder: Path, progress=lambda fraction: None,
             cancelled=lambda: False) -> Path:
    """The ZIP of that release in an emptied `folder`, checked against its fingerprint."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    # room for the ZIP and for what comes out of it
    if shutil.disk_usage(folder).free < release.size * 5:
        raise UpdateError("No hay espacio libre suficiente en el disco para actualizar.")
    archive = folder / ARCHIVE
    digest, received = hashlib.sha256(), 0
    try:
        with _open(f"{base}/download/v{release.version}/{ARCHIVE}") as response, \
                open(archive, "wb") as out:
            while block := response.read(256 * 1024):
                if cancelled():
                    raise Cancelled
                received += len(block)
                if received > release.size:
                    break
                digest.update(block)
                out.write(block)
                progress(received / release.size)
    except OSError as exc:
        raise UpdateError("La descarga se cortó. Revisa tu conexión e inténtalo otra vez.") from exc
    if received != release.size or digest.hexdigest() != release.sha256:
        archive.unlink(missing_ok=True)
        raise UpdateError("El archivo descargado no es el publicado. No se ha instalado nada.")
    return archive


def unpack(archive: Path) -> Path:
    """The program inside the ZIP, unpacked next to it."""
    folder = archive.parent
    try:
        with zipfile.ZipFile(archive) as packed:
            packed.extractall(folder)  # drops "..", drive letters and leading slashes
    except (OSError, zipfile.BadZipFile) as exc:
        raise UpdateError("No se pudo descomprimir la versión nueva.") from exc
    program = folder / "Lumbre"
    if not (program / PROGRAM).is_file() or not (program / INTERNAL).is_dir():
        raise UpdateError("La descarga no trae el programa completo. No se ha instalado nada.")
    archive.unlink(missing_ok=True)
    return program


def writable(folder: Path) -> bool:
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


# ----- putting it in place --------------------------------------------------------------

def _delete(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def _rename(source: Path, destination: Path, attempts: int, pause: float) -> None:
    for attempt in range(attempts):
        try:
            source.rename(destination)
            return
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(pause)  # an antivirus, or the old program still letting go


def apply_update(program: Path, target: Path, attempts: int = 60, pause: float = 0.5) -> None:
    """Replace the program in `target` with the one in `program`, or leave it as it was."""
    if not (target / PROGRAM).is_file() or not (target / INTERNAL).is_dir():
        raise OSError(f"{target} no es una carpeta de Lumbre")
    if program.resolve() == target.resolve():
        raise OSError("la versión nueva y la instalada son la misma carpeta")
    # the folder first: if something is still using it, nothing else has moved yet
    names = (INTERNAL, PROGRAM)
    new = {name: target / f"{name}.nuevo" for name in names}
    old = {name: target / f"{name}.anterior" for name in names}
    for name in names:
        _delete(new[name])
        _delete(old[name])
    moved, placed = [], []
    try:
        shutil.copytree(program / INTERNAL, new[INTERNAL])
        shutil.copy2(program / PROGRAM, new[PROGRAM])
        for name in names:
            _rename(target / name, old[name], attempts, pause)
            moved.append(name)
        for name in names:
            _rename(new[name], target / name, attempts, pause)
            placed.append(name)
    except OSError:
        for name in placed:
            _rename(target / name, new[name], attempts, pause)
        for name in moved:
            _rename(old[name], target / name, attempts, pause)
        for name in names:
            _delete(new[name])
        raise
    for note in NOTES:
        try:
            shutil.copy2(program / note, target / note)
        except OSError:
            pass  # a text file is not worth undoing an update for


def clean_up(target: Path) -> None:
    """Remove what the last update left: the replaced program and the downloaded one."""
    for name in (INTERNAL, PROGRAM):
        if (target / name).exists():  # never the only copy
            _delete(target / f"{name}.anterior")
        _delete(target / f"{name}.nuevo")
    staging = staging_folder()
    if not Path(sys.executable).is_relative_to(staging):
        shutil.rmtree(staging, ignore_errors=True)


def _launch(arguments: list[str], folder: Path) -> None:
    """Start a copy of Lumbre that outlives this one and takes nothing from its folder."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:  # this program's libraries must not be picked up by the next one
        ours = os.path.normcase(bundled)
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
                                      if p and os.path.normcase(p) != ours)
    flags = 0
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(arguments, cwd=folder, env=env, close_fds=True, creationflags=flags)


def start_install(program: Path, target: Path, pid: int) -> None:
    """Called as this program closes: the new one takes over from where it was unpacked."""
    _launch([str(program / PROGRAM), "--apply-update", str(target), str(pid)], program.parent)


def _wait_for_exit(pid: int, seconds: float) -> bool:
    if pid <= 0:
        return True
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return True  # it has already gone
        try:
            return kernel.WaitForSingleObject(handle, int(seconds * 1000)) == 0
        finally:
            kernel.CloseHandle(handle)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.2)
    return False


def run_helper(target: str, pid: int) -> int:
    """`Lumbre.exe --apply-update <folder> <pid>`, run by the newly downloaded program."""
    logging.basicConfig(filename=paths.data_dir() / "actualizacion.log", filemode="w",
                        encoding="utf-8", level=logging.INFO,
                        format="%(asctime)s %(levelname)s: %(message)s")
    folder = Path(target)
    program = Path(sys.executable).parent
    if not _wait_for_exit(pid, 120):
        log.error("Lumbre no llegó a cerrarse; no se cambia nada")
        return 1
    try:
        apply_update(program, folder)
        outcome, code = "--updated", 0
        log.info("actualizado desde %s", program)
    except OSError:
        log.exception("no se pudo actualizar; queda la versión anterior")
        outcome, code = "--update-failed", 1
    try:
        _launch([str(folder / PROGRAM), outcome], folder)
    except OSError:
        log.exception("no se pudo volver a abrir Lumbre")
        return 1
    return code
