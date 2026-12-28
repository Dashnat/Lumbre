"""Thin, explicit wrapper around one libmpv instance.

It is free of Qt: callbacks run on mpv's event thread and the caller is
responsible for marshalling them.
"""
from __future__ import annotations

import cmath
import logging
import math
import os
import re
from collections.abc import Callable
from typing import Any

import mpv

from lumbre.core.text import human_size
from lumbre.library.thumbnails import SAFE_MPV_OPTIONS

log = logging.getLogger(__name__)

SPEEDS = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0)
EQ_BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
# Gentle curves, fitted so that what comes out follows the usual headphone presets
# (neighbouring bands add up, so the band values are smaller than the curve).
EQ_PRESETS = {
    "Normal": [0.0] * 10,
    "Más graves": [1.5, 1.5, 3.0, 3.0, 2.0, 0.5, 0.0, -0.5, -0.5, 0.5],
    "Suave": [0.0, 0.0, 1.0, 1.5, 1.0, 0.5, 0.5, -2.0, 0.0, 0.0],
    "Dinámico": [1.0, 1.0, 2.0, 1.5, 0.5, 0.0, 0.0, -0.5, 2.5, 2.0],
    "Claro": [-1.0, -1.0, -1.0, 0.5, 1.0, 0.0, 0.0, 0.0, 2.5, 2.0],
    "Más agudos": [-2.5, -3.0, -2.0, 1.0, 2.0, -1.5, 0.5, 1.5, 2.0, 3.5],
    "Voces": [-2.0, -1.5, -1.0, 0.0, 0.5, 2.0, 2.0, 1.0, 0.0, -0.5],
    "Cine": [2.0, 1.5, 0.5, 0.0, -0.5, 0.0, 0.5, 1.5, 2.0, 1.5],
}
ASPECT_MODES = ("fit", "crop", "stretch", "original")


def equalizer_peak(gains: list[float]) -> float:
    """The most, in dB, that these band settings raise any frequency.

    Same filter shape as ffmpeg's `equalizer` with a width of one octave.
    """
    peak = 0.0
    for rate in (44100, 48000):
        for step in range(240):
            z = cmath.exp(-2j * math.pi * 20 * 1000 ** (step / 239) / rate)
            total = 0.0
            for centre, gain in zip(EQ_BANDS, gains):
                if abs(gain) < 0.1:
                    continue
                amp = 10 ** (gain / 40)
                w0 = 2 * math.pi * centre / rate
                alpha = math.sin(w0) * math.sinh(math.log(2) / 2 * w0 / math.sin(w0))
                middle = -2 * math.cos(w0) * z
                above = 1 + alpha * amp + middle + (1 - alpha * amp) * z * z
                below = 1 + alpha / amp + middle + (1 - alpha / amp) * z * z
                total += 20 * math.log10(abs(above / below))
            peak = max(peak, total)
    return peak


def audio_filters(gains: list[float], normalize: bool) -> list[str]:
    """The ffmpeg filters for these settings; none at all when nothing is changed."""
    bands = [f"equalizer=f={freq}:t=o:w=1:g={gain:.1f}"
             for freq, gain in zip(EQ_BANDS, gains) if abs(gain) >= 0.1]
    filters = []
    if bands:
        peak = equalizer_peak(gains)
        if peak > 0.05:  # turn down first by as much as the bands will raise
            filters.append(f"volume=volume={-peak:.2f}dB:precision=float")
        filters += bands
    if normalize:
        filters.append("dynaudnorm=f=250:g=15")
    if bands:  # catches the odd sample that the change of phase pushes over
        filters.append("alimiter=limit=0.97:level=false")
    return filters

LANGUAGES = {
    "spa": "Español", "es": "Español", "eng": "Inglés", "en": "Inglés", "fra": "Francés",
    "fre": "Francés", "fr": "Francés", "deu": "Alemán", "ger": "Alemán", "de": "Alemán",
    "ita": "Italiano", "it": "Italiano", "por": "Portugués", "pt": "Portugués",
    "jpn": "Japonés", "ja": "Japonés", "zho": "Chino", "chi": "Chino", "zh": "Chino",
    "kor": "Coreano", "ko": "Coreano", "rus": "Ruso", "ru": "Ruso", "cat": "Catalán",
    "eus": "Euskera", "glg": "Gallego", "ara": "Árabe", "und": "",
}

OBSERVED = (
    "time-pos", "duration", "pause", "volume", "mute", "speed", "track-list", "eof-reached",
    "video-params", "audio-params", "hwdec-current", "sub-delay", "audio-delay",
    "sub-visibility",
)


def track_label(track: dict, number: int) -> str:
    parts = [LANGUAGES.get(track.get("lang") or "", (track.get("lang") or "").upper()),
             track.get("title") or ""]
    name = " · ".join(p for p in parts if p) or f"Pista {number}"
    return f"{name} (externo)" if track.get("external") else name


def track_detail(track: dict) -> str:
    detail = [(track.get("codec") or "").upper()]
    channels = track.get("demux-channel-count")
    if channels:
        detail.append({1: "mono", 2: "estéreo", 6: "5.1", 8: "7.1"}.get(channels, f"{channels} canales"))
    return ", ".join(d for d in detail if d)


def color_depth(pixel: str) -> int:
    """Bits per colour of an mpv pixel format: "p010" is 10, but "nv12" is 8."""
    found = re.search(r"(?:p\d?|gray|y2|x2rgb|x2bgr)(10|12|14|16)(?:le|be)?$", pixel)
    return int(found.group(1)) if found else 8


class Engine:
    def __init__(self, *, video_output: str = "libmpv", settings: dict | None = None,
                 log_errors: bool = True) -> None:
        settings = settings or {}
        options: dict[str, Any] = dict(
            vo=video_output, keep_open="yes", osc=False, osd_level=0,
            input_default_bindings=False, input_vo_keyboard=False,
            sub_auto="fuzzy", sub_font_size=44, volume_max=130, audio_pitch_correction=True,
            hwdec=settings.get("hwdec", "auto-safe"), **SAFE_MPV_OPTIONS)
        if os.environ.get("LUMBRE_AO"):  # tests run without a sound card
            options["ao"] = os.environ["LUMBRE_AO"]
        self.last_error = ""
        if log_errors:
            options.update(log_handler=self._log, loglevel="error")
        self.player = mpv.MPV(**options)
        self.on_property: Callable[[str, Any], None] = lambda name, value: None
        self.on_loaded: Callable[[], None] = lambda: None
        self.on_failed: Callable[[str], None] = lambda message: None
        self.ready = video_output != "libmpv"  # embedded output waits for the surface
        self._waiting: tuple[str, float, bool, bool] | None = None
        self._start_paused = False
        self.path: str | None = None
        self._equalizer = [0.0] * 10
        self._normalize = False
        for name in OBSERVED:
            self.player.observe_property(name, self._observed)
        self.player.event_callback("file-loaded")(self._file_loaded)
        self.player.event_callback("end-file")(self._end_file)

    # ----- mpv thread --------------------------------------------------------
    def _log(self, level: str, component: str, message: str) -> None:
        log.debug("mpv %s %s: %s", level, component, message.rstrip())
        self.last_error = message.strip()

    def _observed(self, name: str, value: Any) -> None:
        self.on_property(name, value)

    def _file_loaded(self, _event: Any) -> None:
        # Set here, not before loadfile: the file being replaced may still be at its
        # end, where keep_open pauses again and the new one would start paused.
        self.player["pause"] = self._start_paused
        self.on_loaded()

    def _end_file(self, event: Any) -> None:
        data = event.data
        if data is not None and data.reason == data.ERROR:
            self.on_failed("No se pudo reproducir el archivo: está dañado o su formato no es compatible.")

    # ----- commands ----------------------------------------------------------
    def surface_ready(self) -> None:
        self.ready = True
        if self._waiting:
            waiting, self._waiting = self._waiting, None
            self.load(*waiting)

    def load(self, path: str, start: float = 0.0, paused: bool = False,
             video: bool = True) -> None:
        """Open a local file. Deferred until video can be shown."""
        path = os.path.abspath(path)
        self.path = path
        if not self.ready:
            self._waiting = (path, start, paused, video)
            return
        self._start_paused = paused
        p = self.player
        for name, value in (("video-zoom", 0), ("video-pan-x", 0), ("video-pan-y", 0),
                            ("video-rotate", 0), ("audio-delay", 0), ("sub-delay", 0),
                            ("aid", "auto"), ("sid", "auto")):
            p[name] = value
        self.set_flip("h", False)
        self.set_flip("v", False)
        p["start"] = f"{start:.3f}" if start > 0 else "none"
        p["vid"] = "auto" if video else "no"
        p["pause"] = paused
        p.command("loadfile", path, "replace")

    def set_video(self, enabled: bool) -> None:
        """Stop decoding pictures while the video is not on screen; sound goes on."""
        self.player["vid"] = "auto" if enabled else "no"

    def stop(self) -> None:
        self._waiting = None
        self.path = None
        self.player.command("stop")

    def seek(self, seconds: float, exact: bool = True) -> None:
        duration = self.player.duration
        if duration is None:
            return
        target = min(max(seconds, 0.0), duration)
        self.player.command_async("seek", target, "absolute+exact" if exact else "absolute+keyframes")

    def seek_by(self, delta: float) -> None:
        position = self.player.time_pos
        if position is not None:
            self.seek(position + delta)

    def set(self, name: str, value: Any) -> None:
        self.player[name] = value

    def get(self, name: str, default: Any = None) -> Any:
        try:
            value = self.player._get_property(name)
        except Exception:
            return default
        return default if value is None else value

    def set_speed(self, value: float) -> None:
        self.player["speed"] = min(max(value, 0.25), 4.0)

    def set_volume(self, value: float) -> None:
        self.player["volume"] = min(max(value, 0.0), 130.0)

    def set_aspect_mode(self, mode: str) -> None:
        if mode not in ASPECT_MODES:
            raise ValueError(mode)
        self.player["keepaspect"] = mode != "stretch"
        self.player["panscan"] = 1.0 if mode == "crop" else 0.0
        self.player["video-unscaled"] = mode == "original"

    def set_aspect_ratio(self, ratio: str) -> None:
        self.player["video-aspect-override"] = ratio or "-1"

    def set_flip(self, axis: str, enabled: bool) -> None:
        label = f"@lumbre-{axis}flip"
        active = any(f.get("label") == label[1:] for f in self.get("vf", []))
        if enabled and not active:
            self.player.command("vf", "add", f"{label}:lavfi=[{axis}flip]")
        elif not enabled and active:
            self.player.command("vf", "remove", label)

    def is_flipped(self, axis: str) -> bool:
        return any(f.get("label") == f"lumbre-{axis}flip" for f in self.get("vf", []))

    def set_audio_processing(self, equalizer: list[float] | None = None,
                             normalize: bool | None = None) -> None:
        if equalizer is not None:
            self._equalizer = [min(max(float(g), -12.0), 12.0) for g in equalizer]
        if normalize is not None:
            self._normalize = normalize
        filters = audio_filters(self._equalizer, self._normalize)
        self.player.command("af", "set", f"lavfi=[{','.join(filters)}]" if filters else "")

    def add_subtitle(self, path: str) -> None:
        self.player.command("sub-add", os.path.abspath(path), "select")

    # ----- queries -----------------------------------------------------------
    def tracks(self, kind: str) -> list[dict]:
        found = [t for t in self.get("track-list", []) if t.get("type") == kind]
        return [{"id": t["id"], "label": track_label(t, i + 1), "detail": track_detail(t),
                 "selected": bool(t.get("selected"))} for i, t in enumerate(found)]

    def audio_devices(self) -> list[dict]:
        return [{"name": d["name"], "label": d.get("description") or d["name"]}
                for d in self.get("audio-device-list", [])]

    def info(self) -> list[dict[str, str]]:
        """Technical facts reported by the engine for the current file."""
        video = self.get("video-params", {})
        audio = self.get("audio-params", {})
        rows: list[tuple[str, str]] = []
        add = lambda label, value: rows.append((label, str(value))) if value not in (None, "") else None
        add("Contenedor", self.get("file-format", ""))
        size = self.get("file-size")
        add("Tamaño", human_size(size) if size else "")
        if video:
            add("Códec de vídeo", self.get("video-codec", ""))
            add("Resolución", f"{video.get('w')} × {video.get('h')}")
            fps = self.get("container-fps")
            add("Fotogramas por segundo", f"{fps:.3f}".rstrip("0").rstrip(".") if fps else "")
            rate = self.get("video-bitrate")
            add("Bitrate de vídeo", f"{rate / 1e6:.2f} Mb/s" if rate else "")
            pixel = video.get("hw-pixelformat") or video.get("pixelformat") or ""
            add("Formato de píxel", pixel)
            add("Profundidad de color", f"{color_depth(pixel)} bits" if pixel else "")
            add("Primarios", video.get("primaries", ""))
            transfer = video.get("gamma", "")
            add("Transferencia", transfer)
            if transfer in ("pq", "hlg"):
                add("HDR", "Contenido HDR, mostrado convertido a SDR")
            hw = self.get("hwdec-current", "no")
            add("Aceleración por hardware", "No" if hw in ("no", "") else f"Sí ({hw})")
            add("Fotogramas descartados", self.get("frame-drop-count", 0))
        if audio:
            add("Códec de audio", self.get("audio-codec", ""))
            add("Frecuencia", f"{audio.get('samplerate')} Hz" if audio.get("samplerate") else "")
            add("Canales", audio.get("hr-channels") or audio.get("channel-count"))
            rate = self.get("audio-bitrate")
            add("Bitrate de audio", f"{rate / 1000:.0f} kb/s" if rate else "")
        return [{"label": k, "value": v} for k, v in rows]

    def terminate(self) -> None:
        self.on_property = lambda name, value: None
        self.player.terminate()
