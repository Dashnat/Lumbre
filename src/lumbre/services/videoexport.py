"""Write a video again with the picture adjustments applied to it.

libmpv does the encoding, so no other program is needed. It writes one video and one
audio track; callers must warn when the source has more than that.
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from lumbre.library.thumbnails import SAFE_MPV_OPTIONS
from lumbre.services import fileops

log = logging.getLogger(__name__)

_X264 = dict(ovc="libx264", ovcopts="crf=18,preset=medium", oac="aac", oacopts="b=192k",
             vf_tail="format=yuv420p")
_FORMATS = {
    ".mp4": _X264, ".m4v": _X264, ".mov": _X264, ".mkv": _X264, ".ts": _X264, ".mts": _X264,
    ".m2ts": _X264, ".flv": _X264,
    ".avi": dict(_X264, oac="libmp3lame"),
    ".webm": dict(ovc="libvpx-vp9", ovcopts="crf=30,b=0,deadline=good,cpu-used=4",
                  oac="libopus", oacopts="b=128k", vf_tail="format=yuv420p"),
}


class ExportError(Exception):
    pass


class Cancelled(ExportError):
    pass


def can_replace(path: str | Path) -> bool:
    """Whether the result can keep the original's name and container."""
    return Path(path).suffix.lower() in _FORMATS


def copy_name(source: str | Path) -> Path:
    """A free name next to the original: "Fiesta (editado).mp4"."""
    source = Path(source)
    ext = source.suffix if can_replace(source) else ".mp4"
    candidate = source.with_name(f"{source.stem} (editado){ext}")
    number = 2
    while os.path.lexists(candidate):
        candidate = source.with_name(f"{source.stem} (editado {number}){ext}")
        number += 1
    return candidate


def filters(adjust: dict) -> str:
    """The libavfilter chain that reproduces what the player is showing."""
    chain = []
    # flips act on the stored picture and rotation comes after, as in the player
    if adjust.get("flipH"):
        chain.append("hflip")
    if adjust.get("flipV"):
        chain.append("vflip")
    chain += {90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}.get(
        int(adjust.get("rotation", 0)) % 360, [])
    tone = []
    if adjust.get("brightness"):
        tone.append(f"brightness={adjust['brightness'] / 100:.3f}")
    if adjust.get("contrast"):
        tone.append(f"contrast={(100 + adjust['contrast']) / 100:.3f}")
    if adjust.get("saturation"):
        tone.append(f"saturation={(100 + adjust['saturation']) / 100:.3f}")
    if adjust.get("gamma"):
        tone.append(f"gamma={math.exp(math.log(8.0) * adjust['gamma'] / 100):.3f}")
    if tone:
        chain.append("eq=" + ":".join(tone))
    return ",".join(chain)


def _duration(path: Path) -> float:
    import mpv

    probe = mpv.MPV(vo="null", ao="null", pause=True, hwdec="no", **SAFE_MPV_OPTIONS)
    try:
        probe.play(str(path))
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and probe.duration is None:
            time.sleep(0.02)
        return float(probe.duration or 0)
    finally:
        probe.terminate()


def encode(source: str | Path, target: str | Path, adjust: dict,
           progress: Callable[[float], None] = lambda fraction: None,
           cancel: threading.Event | None = None, audio_track: int | None = None) -> None:
    """Encode `source` into `target`, which must not exist. Nothing is left on failure."""
    import mpv

    source, target = Path(source), Path(target)
    spec = dict(_FORMATS.get(target.suffix.lower(), _X264))
    tail = spec.pop("vf_tail")
    # an even size is required by the encoders
    chain = ",".join(c for c in (filters(adjust), "scale=trunc(iw/2)*2:trunc(ih/2)*2", tail) if c)
    cancel = cancel or threading.Event()
    failure: list[str] = []
    if os.path.lexists(target):
        raise ExportError(f"Ya existe {target.name}.")
    try:
        encoder = mpv.MPV(o=str(target), vf=f"lavfi=[{chain}]", hwdec="no",
                          log_handler=lambda level, part, text: failure.append(text.strip()),
                          loglevel="error", sid="no", sub_auto="no", cover_art_auto="no",
                          aid=audio_track or "auto",
                          **spec, **SAFE_MPV_OPTIONS)
    except Exception as exc:
        raise ExportError("Este equipo no puede crear ese formato de vídeo.") from exc
    try:
        ended = threading.Event()
        errored = []

        @encoder.event_callback("end-file")
        def on_end(event):
            data = event.data
            if data is not None and data.reason == data.ERROR:
                errored.append(True)
            ended.set()

        encoder.play(str(source))
        while not ended.wait(0.2):
            if cancel.is_set():
                raise Cancelled("Cancelado.")
            percent = encoder.percent_pos
            if percent is not None:
                progress(min(max(percent / 100, 0.0), 0.99))
    finally:
        encoder.terminate()  # closes and finishes the file
        if cancel.is_set() or not ended.is_set():
            _discard(target)
    if cancel.is_set():  # asked for after the last look: still honoured
        _discard(target)
        raise Cancelled("Cancelado.")
    expected = _duration(source)
    actual = _duration(target) if target.is_file() else 0.0
    if errored or actual <= 0 or (expected and actual < expected - 2.0):
        _discard(target)
        log.warning("export failed: %s", failure[-3:])
        raise ExportError("No se pudo crear el vídeo con esos cambios.")
    progress(1.0)


def _discard(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def replace(source: str | Path, adjust: dict,
            progress: Callable[[float], None] = lambda fraction: None,
            cancel: threading.Event | None = None, audio_track: int | None = None) -> None:
    """Rewrite the original. The previous version goes to the recycle bin.

    The original is only touched once the new file exists and has been checked, and
    from then on the new file is never deleted.
    """
    source = Path(source)
    if not can_replace(source):
        raise ExportError("Este formato no se puede reescribir. Usa «Crear una copia».")
    if not source.is_file():  # a leftover temporary could be the only copy left
        raise ExportError(f"El archivo ya no existe: {source.name}")
    temp = source.with_name(f".{source.stem}.lumbre-nuevo{source.suffix}")
    _discard(temp)
    encode(source, temp, adjust, progress, cancel, audio_track)
    for attempt in range(6):  # something else may be reading it for a moment
        try:
            fileops.trash(str(source))
            break
        except (fileops.FileOpError, OSError) as exc:
            if attempt == 5:
                _discard(temp)
                raise ExportError("No se pudo mandar el original a la papelera, así que no se "
                                  "ha tocado. Usa «Crear una copia».") from exc
            time.sleep(0.4)
    for _ in range(10):  # an antivirus or a sync program may hold it for a moment
        try:
            os.replace(temp, source)
            return
        except OSError:
            time.sleep(0.3)
    rescued = copy_name(source)
    try:
        os.replace(temp, rescued)
    except OSError:
        rescued = temp
    raise ExportError(f"El vídeo nuevo se ha guardado como «{rescued.name}» porque no se pudo "
                      "usar el nombre original. El anterior está en la papelera.")
