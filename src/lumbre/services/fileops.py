"""File operations requested by the user. Nothing here overwrites or erases."""
from __future__ import annotations

import contextlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

_FORBIDDEN = set('/\\:*?"<>|')
# Windows renames never replace a file, and refuses to delete read-only ones.
_WINDOWS = os.name == "nt"


class FileOpError(Exception):
    pass


def validate_name(name: str) -> str:
    name = name.strip()
    if not name or name in (".", ".."):
        raise FileOpError("Escribe un nombre válido.")
    bad = sorted(c for c in set(name) if c in _FORBIDDEN or ord(c) < 32)
    if bad:
        raise FileOpError(f"El nombre no puede contener: {' '.join(bad) or 'caracteres de control'}")
    if len(name.encode()) > 255:
        raise FileOpError("El nombre es demasiado largo.")
    return name


def _source(path: str | Path) -> Path:
    path = Path(path)
    if not path.is_file():
        raise FileOpError(f"El archivo ya no existe: {path.name}")
    return path


def _free_name(directory: Path, name: str) -> Path:
    target = directory / name
    number = 2
    while target.exists() or target.is_symlink():
        stem, suffix = Path(name).stem, Path(name).suffix
        target = directory / f"{stem} ({number}){suffix}"
        number += 1
    return target


def rename(path: str | Path, new_name: str) -> Path:
    """Rename in place. The extension is kept when the new name omits it."""
    source = _source(path)
    new_name = validate_name(new_name)
    if Path(new_name).suffix.lower() != source.suffix.lower():
        new_name += source.suffix
    target = source.with_name(new_name)
    if target.name == source.name:
        return source
    if os.path.lexists(target) and not _same_entry_in_other_case(source, target):
        raise FileOpError(f"Ya existe “{new_name}” en la carpeta.")
    source.rename(target)
    return target


def _same_entry_in_other_case(source: Path, target: Path) -> bool:
    """True on case-insensitive disks when both names are one directory entry.

    Links are never "the same": following them would let a rename destroy the
    file they point to.
    """
    if source.name.casefold() != target.name.casefold():
        return False
    if source.is_symlink() or target.is_symlink():
        return False
    return os.path.samestat(os.lstat(source), os.lstat(target))


def _directory(path: str | Path) -> Path:
    directory = Path(path)
    if not directory.is_dir():
        raise FileOpError("La carpeta de destino no existe.")
    return directory


def _place(temporary: str | Path, target: Path) -> None:
    """Give a finished file its name; fails if something already has it."""
    if _WINDOWS:
        os.rename(temporary, target)
        return
    try:
        os.link(temporary, target)  # fails instead of overwriting
    except FileExistsError:
        raise
    except OSError:  # no hard links on this disk
        os.rename(temporary, target)
        return
    os.unlink(temporary)


def _remove(path: Path) -> None:
    """Delete our own leftovers, or the original of a move the user asked for."""
    try:
        path.unlink()
    except PermissionError:
        if not _WINDOWS:
            raise
        os.chmod(path, stat.S_IWRITE)  # the read-only attribute
        path.unlink()


def _copy_into(source: Path, directory: Path) -> Path:
    """Copy under a temporary name, then give it a free name without replacing.

    A failure (full disk, unplugged drive) leaves nothing half written.
    """
    handle, temporary = tempfile.mkstemp(prefix=".lumbre-", suffix=".part", dir=directory)
    try:
        with os.fdopen(handle, "wb") as out, open(source, "rb") as data:
            shutil.copyfileobj(data, out, 1024 * 1024)
        with contextlib.suppress(OSError):  # some disks cannot keep dates or modes
            shutil.copystat(source, temporary)
        while True:
            target = _free_name(directory, source.name)
            try:
                _place(temporary, target)
            except FileExistsError:
                continue
            return target
    finally:
        with contextlib.suppress(FileNotFoundError):
            _remove(Path(temporary))


def copy_to(path: str | Path, directory: str | Path) -> Path:
    source = _source(path)
    directory = _directory(directory)
    try:
        return _copy_into(source, directory)
    except OSError as exc:
        raise FileOpError(f"No se pudo copiar {source.name}: {exc.strerror}") from exc


def move_to(path: str | Path, directory: str | Path) -> Path:
    source = _source(path)
    directory = _directory(directory)
    if directory.resolve() == source.parent.resolve():
        return source
    try:
        target = _free_name(directory, source.name)
        if source.is_symlink():  # a relative link would break elsewhere
            pointee = os.path.normpath(os.path.join(os.path.realpath(source.parent), os.readlink(source)))
            os.symlink(pointee, target)
        elif _WINDOWS:
            try:
                os.rename(source, target)  # same disk: instant, never replaces
                return target
            except FileExistsError:
                raise
            except OSError:  # another disk
                target = _copy_into(source, directory)
        else:
            try:
                os.link(source, target)  # same disk: instant and never overwrites
            except FileExistsError:
                raise
            except OSError:  # another disk, or one without hard links
                target = _copy_into(source, directory)
        try:
            _remove(source)
        except OSError:
            _remove(target)  # the original stays: do not leave two of them
            raise
    except OSError as exc:
        raise FileOpError(f"No se pudo mover {source.name}: {exc.strerror}") from exc
    return target


def trash(path: str | Path) -> None:
    """Send to the system wastebasket. There is deliberately no permanent delete."""
    from PySide6.QtCore import QFile

    source = _source(path)
    result = QFile.moveToTrash(str(source))
    ok = result[0] if isinstance(result, tuple) else result
    if not ok:
        raise FileOpError(
            f"No se pudo enviar “{source.name}” a la papelera. El archivo no se ha borrado.")


def reveal(path: str | Path) -> None:
    """Show the file in the system file manager."""
    path = Path(path)
    if not path.exists():
        raise FileOpError("El archivo ya no existe.")
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
        else:
            folder = path if path.is_dir() else path.parent
            subprocess.Popen(["xdg-open", str(folder)])
    except OSError as exc:
        raise FileOpError("No se pudo abrir el explorador de archivos.") from exc
