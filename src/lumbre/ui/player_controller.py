"""Playback state and commands for QML."""
from __future__ import annotations

import io
import logging
import os
import queue
import threading
import time
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtQml import QQmlPropertyMap

from lumbre.core.formats import PLAYABLE, SUBTITLE_EXTENSIONS, kind_of
from lumbre.core.text import human_duration
from lumbre.library.thumbnails import grab, open_grabber, probe_audio
from lumbre.player.engine import EQ_BANDS, EQ_PRESETS, SPEEDS, Engine
from lumbre.player.playqueue import PlayQueue
from lumbre.services import videoexport
from lumbre.ui.library_controller import local_path
from lumbre.ui.providers import MemoryProvider, to_qimage

log = logging.getLogger(__name__)

VIDEO_ADJUSTMENTS = ("brightness", "contrast", "saturation", "gamma")


def _number(value, usual: float) -> float:
    return float(value) if isinstance(value, (int, float)) else usual


class PreviewGrabber:
    """Frames for the timeline hover bubble. Only the latest request is served."""

    def __init__(self, deliver) -> None:
        self._requests: queue.Queue = queue.Queue()
        self._deliver = deliver
        self._thread: threading.Thread | None = None

    def request(self, path: str, seconds: float) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="preview")
            self._thread.start()
        self._requests.put((path, seconds))

    def release(self) -> None:
        """Close the file held open, so that it can be renamed or removed."""
        if self._thread is not None:
            done = threading.Event()
            self._requests.put(done)
            done.wait(timeout=12)

    def stop(self) -> None:
        if self._thread is not None:
            self._requests.put(None)
            self._thread.join(timeout=12)
            self._thread = None

    def _run(self) -> None:
        player, current = None, ""
        while True:
            try:
                item = self._requests.get(timeout=20)
            except queue.Empty:
                if player is not None:  # release the decoder when idle
                    player.terminate()
                    player, current = None, ""
                continue
            while item is not None and not self._requests.empty():
                item = self._requests.get()
            if item is None:
                break
            if isinstance(item, threading.Event):
                if player is not None:
                    player.terminate()
                    player, current = None, ""
                item.set()
                continue
            path, seconds = item
            try:
                if path != current or player is None:
                    if player is not None:
                        player.terminate()
                    player, current = open_grabber(path, "0"), path
                if player is None:
                    continue
                player.command("seek", seconds, "absolute+keyframes")
                deadline = time.monotonic() + 3
                time.sleep(0.03)
                while player.seeking and time.monotonic() < deadline:
                    time.sleep(0.02)
                frame = grab(player)
                if frame is not None:
                    frame.thumbnail((400, 240), Image.Resampling.BILINEAR)
                    self._deliver(path, seconds, frame)
            except Exception:
                log.debug("preview failed", exc_info=True)
        if player is not None:
            player.terminate()


class PlayerController(QObject):
    message = Signal(str, bool)
    opened = Signal()
    closed = Signal()
    mediaChanged = Signal()
    confirmSave = Signal(bool, str)  # can rewrite the original, what a new file cannot keep
    pausedOnBack = Signal()  # first time only, to explain it

    _property = Signal(str, object)
    _loadedSignal = Signal()
    _failedSignal = Signal(str)
    _previewSignal = Signal(object)
    _exportProgress = Signal(float)
    _exportDone = Signal(str)

    def __init__(self, engine: Engine, library, settings, previews: MemoryProvider,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.engine, self.library, self.settings = engine, library, settings
        self.previews = previews
        self.queue = PlayQueue()
        self._loaded = False
        self._media: dict | None = None
        self._external_subs: list[str] = []
        self._preview_count = 0
        self._sub_inset = 0.0
        self._on_screen = False
        self._still_count = 0
        self._queue_items: list[str] = []
        self._confirmed = dict.fromkeys(VIDEO_ADJUSTMENTS, 0)
        self._pending = None  # what to do once the user has answered about saving
        self._interrupted = False  # that question stopped a playing video
        self._left_early = False  # left the page before the video had loaded
        self._released: tuple | None = None  # closed while its file is renamed or moved
        self._prefs: dict = {}  # what the user changed for the file in the player
        self._kind = "video"  # "video" or "audio": which shared equalizer applies
        self._export: dict | None = None
        self.queue.set_repeat(settings.get("repeat"))
        self._grabber = PreviewGrabber(
            lambda path, at, frame: self._previewSignal.emit((path, at, frame)))

        self._state = QQmlPropertyMap(self)
        for key, value in dict(
                active=False, path="", title="", position=0.0, duration=0.0, paused=True,
                volume=settings.get("volume"), muted=settings.get("muted"),
                speed=1.0,
                equalizer=[0.0] * len(EQ_BANDS), eqShared=False, normalize=False,
                repeat="off", shuffle=False, hasNext=False,
                hasPrevious=False, count=0, index=0, subtitlesVisible=True, subDelay=0.0,
                audioDelay=0.0, favorite=False, error="", videoError="", aspect="fit",
                aspectRatio="", zoom=0.0, rotation=0, flipH=False, flipV=False, brightness=0,
                contrast=0, saturation=0, gamma=0, resumedFrom=0.0, audioTracks=[],
                subtitleTracks=[], audioDevices=[], info=[], previewSource="", kind="video",
                artist="", cover="", still="", pending=[], exporting=False,
                exportProgress=0.0, exportLabel="").items():
            self._state.insert(key, value)

        queued = Qt.ConnectionType.QueuedConnection
        self._property.connect(self._on_property, queued)
        self._loadedSignal.connect(self._on_loaded, queued)
        self._failedSignal.connect(self._on_failed, queued)
        self._previewSignal.connect(self._on_preview, queued)
        self._exportProgress.connect(self._on_export_progress, queued)
        self._exportDone.connect(self._on_export_done, queued)
        engine.on_property = self._property.emit
        engine.on_loaded = self._loadedSignal.emit
        engine.on_failed = self._failedSignal.emit

        self._saver = QTimer(self, interval=5000)
        self._saver.timeout.connect(self.savePosition)
        self._apply_preferences()

    # ----- setup --------------------------------------------------------------------
    def _apply_preferences(self) -> None:
        s = self.settings
        self.engine.set_volume(s.get("volume"))
        self.engine.set("mute", s.get("muted"))
        for key in ("sub_scale", "sub_color", "sub_font", "sub_position", "sub_background",
                    "sub_outline", "scaler", "audio_channels", "audio_device",
                    "audio_language", "subtitle_language"):
            self.applySetting(key)

    @Slot(str)
    def applySetting(self, key: str) -> None:
        value = self.settings.get(key) if key in (
            "sub_scale", "sub_color", "sub_font", "sub_position", "sub_background",
            "sub_outline", "scaler", "audio_channels", "audio_device", "audio_language",
            "subtitle_language", "hwdec", "eq_shared_audio", "eq_shared_video") else None
        e = self.engine
        try:
            if key == "sub_scale":
                e.set("sub-scale", min(max(value, 0.3), 3.0))
            elif key == "sub_color":
                e.set("sub-color", value)
            elif key == "sub_font":
                e.set("sub-font", value or "sans-serif")
            elif key == "sub_position":
                lowest = 100 - self._sub_inset * 100  # keep clear of the controls
                e.set("sub-pos", round(min(max(value, 0), lowest)))
            elif key == "sub_background":
                alpha = round(min(max(value, 0), 100) * 2.55)
                e.set("sub-back-color", f"#{alpha:02X}000000")
            elif key == "sub_outline":
                e.set("sub-border-size", min(max(value, 0.0), 6.0))
            elif key == "scaler":
                e.set("scale", value)
            elif key == "audio_channels":
                e.set("audio-channels", value)
            elif key == "audio_device":
                e.set("audio-device", value)
            elif key == "audio_language":
                e.set("alang", value)
            elif key == "subtitle_language":
                e.set("slang", value)
            elif key == "normalize_all":
                self._apply_audio()
            elif key in ("eq_shared_audio", "eq_shared_video"):
                self._share_equalizer(key.rsplit("_", 1)[1], value)
            elif key == "hwdec":
                e.set("hwdec", value)
        except Exception as exc:
            log.warning("could not apply %s: %s", key, exc)
            self.message.emit("El motor de vídeo rechazó ese ajuste.", True)

    @Slot(float)
    def setSubtitleInset(self, fraction: float) -> None:
        """Share of the picture height, from the bottom, covered by controls."""
        self._sub_inset = min(max(fraction, 0.0), 0.5)
        self.applySetting("sub_position")

    def _get_state(self) -> QObject:
        return self._state

    state = Property(QObject, _get_state, constant=True)
    speeds = Property("QVariantList", lambda self: list(SPEEDS), constant=True)
    eqBands = Property("QVariantList", lambda self: list(EQ_BANDS), constant=True)
    eqPresets = Property("QVariantList", lambda self: list(EQ_PRESETS), constant=True)
    eqValues = Property("QVariantMap", lambda self: {k: list(v) for k, v in EQ_PRESETS.items()},
                        constant=True)

    # ----- opening ------------------------------------------------------------------
    def open(self, files: list[str], index: int = 0) -> None:
        if self.hold(lambda: self.open(files, index)):
            return
        self.savePosition()
        if self.queue.set(files, index) is None:
            return
        self._on_screen = True
        self._load_current()
        self.opened.emit()

    def _load_current(self, restart: bool = False, paused: bool = False,
                      at: float | None = None) -> None:
        self._released = None
        path = self.queue.current
        if path is None:
            return
        self._loaded = False
        self._left_early = False
        self._external_subs = []
        s = self._state
        kind = kind_of(path) or "video"
        if not os.path.isfile(path):
            self._media, self._prefs = None, {}
            self.engine.stop()
            for key, value in (("active", True), ("path", path), ("title", Path(path).stem),
                               ("kind", kind), ("position", 0.0), ("duration", 0.0),
                               ("cover", ""), ("still", ""),
                               ("error", "El archivo ya no existe en esa ubicación.")):
                s.insert(key, value)
            self._update_queue_state()
            return
        self._media = self.library.ensure_media(path)
        start = 0.0
        if kind == "video" and self._media and self.settings.get("resume") and not restart:
            start = self.library.db.resume_position(self._media["id"])
        if at is not None:
            start = at
        self._reset_adjustments()  # each file starts as it was recorded
        self._load_prefs(kind)
        title, artist, cover = Path(path).stem, "", ""
        if kind == "audio" and self._media:
            title, artist, cover = self._song(self._media)
        for key, value in dict(
                active=True, path=path, title=title, artist=artist, cover=cover,
                still=cover or self.library.coverUrl(path),
                kind=kind, position=start, duration=0.0, error="", audioTracks=[],
                subtitleTracks=[], info=[], audioDelay=0.0, subDelay=0.0, zoom=0.0, rotation=0,
                flipH=False, flipV=False, aspect="fit", aspectRatio="", previewSource="",
                resumedFrom=start,
                favorite=bool(self._media and self._media["favorite"])).items():
            s.insert(key, value)
        self._update_queue_state()
        self.engine.set_aspect_mode("fit")
        self.engine.set_aspect_ratio("")
        # a song's picture is drawn by the interface, not by the video engine
        self.engine.load(path, start, paused, video=kind == "video")
        s.insert("paused", paused)
        if self._media:
            self.library.db.add_history(self._media["id"])
        self._saver.start()
        self.mediaChanged.emit()

    def _song(self, row: dict) -> tuple[str, str, str]:
        """Title, artist and cover of a song, reading its tags if nobody has yet."""
        if not row.get("probed"):
            target = self.library.thumbnailer.path_for(row)
            try:
                self.library.db.set_probe(row["id"], **probe_audio(row["path"], target))
                row = self.library.db.get(row["id"])
                self._media = row
            except Exception:
                log.debug("could not read %s", row["path"], exc_info=True)
        cover = self.library.coverUrl(row["path"])
        return (row.get("title") or Path(row["name"]).stem,
                row.get("artist") or "Artista desconocido", cover)

    def _update_queue_state(self) -> None:
        q, s = self.queue, self._state
        s.insert("hasNext", q.peek(1) is not None)
        s.insert("hasPrevious", q.peek(-1) is not None)
        s.insert("count", len(q))
        s.insert("index", q.index)
        s.insert("repeat", q.repeat)
        s.insert("shuffle", q.shuffle)
        if q.items != self._queue_items:
            self._queue_items = list(q.items)
            self.library.show_queue(q.items[:500])

    # ----- leaving and coming back to the player page ----------------------------------
    def leave(self, quiet: bool = False) -> None:
        """The page is hidden: the file stays loaded, ready in the bar at the bottom."""
        if not self._on_screen:
            return
        self._on_screen = False
        self.savePosition()
        interrupted, self._interrupted = self._interrupted, False
        if self._state.value("kind") != "video":
            return
        if not self._loaded:
            self._left_early = True  # apply this once it has loaded
            return
        if interrupted and self.settings.get("keep_playing_on_back"):
            self.engine.set("pause", False)
        else:
            self._pause_on_leaving(interrupted or not self.engine.get("pause", False), quiet)
        self._capture_still()
        if self.engine.tracks("audio"):  # a silent video would end without a picture
            self.engine.set_video(False)

    def enter(self) -> None:
        self._on_screen = True
        if self._loaded and self._state.value("kind") == "video":
            self.engine.set_video(True)

    def _pause_on_leaving(self, playing: bool, quiet: bool = False) -> None:
        if not playing or self.settings.get("keep_playing_on_back"):
            return
        self.engine.set("pause", True)
        if not quiet and not self.settings.get("back_notice_seen"):
            self.settings.set("back_notice_seen", True)
            self.pausedOnBack.emit()

    def _capture_still(self) -> None:
        try:
            frame = self.engine.player.screenshot_raw(includes="video")
            frame = frame.convert("RGB")
        except Exception:
            return  # nothing on screen yet: the bar shows the icon instead
        frame.thumbnail((640, 360), Image.Resampling.BILINEAR)
        self._still_count += 1
        self.previews.images["still"] = to_qimage(frame)
        self._state.insert("still", f"image://preview/still/{self._still_count}")

    # ----- picture changes: keep, undo or save -----------------------------------------
    def _adjustments(self) -> dict:
        s = self._state
        return {name: s.value(name) for name in (*VIDEO_ADJUSTMENTS, "rotation", "flipH", "flipV")}

    @Slot(result=bool)
    def unsaved(self) -> bool:
        return bool(self._loaded and self._state.value("kind") == "video"
                    and any(self._adjustments().values()))

    def hold(self, action) -> bool:
        """If going on would lose picture changes, keep `action` for later and ask."""
        if self._export is not None:
            return True
        if not self.unsaved():
            return False
        self._pending = action
        self._interrupted = not self.engine.get("pause", False)
        self.pause()
        path = self._state.value("path")
        self.confirmSave.emit(videoexport.can_replace(path), self._losses())
        return True

    def _losses(self) -> str:
        """What the player has in this file that a re-encoded one will not."""
        tracks = self.engine.get("track-list", [])
        video = self.engine.get("video-params", {})
        lost = []
        if video.get("gamma") in ("pq", "hlg") or video.get("primaries") == "bt.2020":
            lost.append("el color HDR (puede verse apagado)")
        if sum(t.get("type") == "audio" and not t.get("external") for t in tracks) > 1:
            lost.append("las otras pistas de audio")
        if any(t.get("type") == "sub" and not t.get("external") for t in tracks):
            lost.append("los subtítulos incluidos")
        if self.engine.get("chapter-list", []):
            lost.append("los capítulos")
        if any(t.get("albumart") for t in tracks):
            lost.append("la carátula incluida")
        return ", ".join(lost)

    @Slot()
    def cancelSave(self) -> None:
        self._pending = None
        if self._interrupted:  # nothing changed: go on as before
            self._interrupted = False
            self.engine.set("pause", False)

    @Slot()
    def discardAndContinue(self) -> None:
        action, self._pending = self._pending, None
        self.resetPicture()
        self._confirmed.update(dict.fromkeys(VIDEO_ADJUSTMENTS, 0))
        self._update_pending()
        if action:
            action()
        self._interrupted = False

    @Slot(bool)
    def saveAndContinue(self, replace: bool) -> None:
        """replace: rewrite the original; otherwise make a new file beside it."""
        path = self._state.value("path")
        if self._export is not None or not path:
            return
        adjust = self._adjustments()
        audio = next((t["id"] for t in self.engine.get("track-list", [])
                      if t.get("type") == "audio" and t.get("selected") and not t.get("external")), None)
        target = None if replace else str(videoexport.copy_name(path))
        job = {"source": path, "target": target, "adjust": adjust, "action": self._pending,
               "position": self.engine.get("time-pos", 0.0) or 0.0, "cancel": threading.Event()}
        self._pending = None
        if replace:  # an open file cannot be replaced on every system
            self._let_go()
        self._export = job
        for key, value in (("exporting", True), ("exportProgress", 0.0),
                           ("exportLabel", "Actualizando el vídeo…" if replace
                            else "Creando la copia…")):
            self._state.insert(key, value)

        def work() -> None:
            last = [0.0]

            def progress(fraction: float) -> None:
                if fraction - last[0] >= 0.01 or fraction >= 1:
                    last[0] = fraction
                    self._exportProgress.emit(fraction)

            error = ""
            try:
                if target is None:
                    videoexport.replace(path, adjust, progress, job["cancel"], audio)
                else:
                    videoexport.encode(path, target, adjust, progress, job["cancel"], audio)
            except videoexport.Cancelled:
                error = "Cancelado. El original no se ha tocado."
            except videoexport.ExportError as exc:
                error = str(exc)
            except Exception as exc:
                log.exception("export failed")
                error = f"No se pudo guardar el vídeo: {exc}"
            self._exportDone.emit(error)

        job["thread"] = threading.Thread(target=work, name="export")
        job["thread"].start()

    @Slot()
    def cancelExport(self) -> None:
        if self._export:
            self._export["cancel"].set()

    def _on_export_progress(self, fraction: float) -> None:
        self._state.insert("exportProgress", fraction)

    def _on_export_done(self, error: str) -> None:
        job, self._export = self._export, None
        if job is None:
            return
        job["thread"].join()
        self._state.insert("exporting", False)
        replaced = job["target"] is None
        if replaced and not os.path.isfile(job["source"]):  # saved under another name
            self._interrupted = False
            self._close()
            self.library.rescan()
            self.message.emit(error, True)
            return
        if replaced:
            self.library.file_changed(job["source"])
            self._reload(job["position"])
            if error:  # put the changes back so they can be saved another way
                for name, value in job["adjust"].items():
                    self._restore(name, value)
        if error:
            self._interrupted = False
            self.message.emit(error, True)
            return
        if not replaced:
            self.library.file_added(job["target"])
            self.resetPicture()
        self._confirmed.update(dict.fromkeys(VIDEO_ADJUSTMENTS, 0))
        self._update_pending()
        self.message.emit("Vídeo actualizado. El anterior está en la papelera." if replaced
                          else f"Copia creada: {Path(job['target']).name}", False)
        if job["action"]:
            job["action"]()
        self._interrupted = False

    def _reload(self, position: float) -> None:
        """Open the current file again, paused where it was."""
        self._media = self.library.ensure_media(self._state.value("path"))
        if self._media:
            duration = self._media.get("duration") or 0
            self.library.db.save_position(self._media["id"], position, duration or position * 2)
        self._load_current(paused=True)
        self._queue_items = []
        self._update_queue_state()

    def _restore(self, name: str, value) -> None:
        if name in VIDEO_ADJUSTMENTS:
            self.setAdjustment(name, value)
        elif name == "rotation":
            self.engine.set("video-rotate", value)
            self._state.insert("rotation", value)
        else:
            self.engine.set_flip(name[-1].lower(), value)
            self._state.insert(name, value)

    def _reset_adjustments(self) -> None:
        for name in VIDEO_ADJUSTMENTS:
            self.engine.set(name, 0)
            self._state.insert(name, 0)
        self._confirmed = dict.fromkeys(VIDEO_ADJUSTMENTS, 0)
        self._update_pending()

    def _update_pending(self) -> None:
        self._state.insert("pending", [n for n in VIDEO_ADJUSTMENTS
                                       if self._state.value(n) != self._confirmed[n]])

    @Slot(str)
    def confirmAdjustment(self, name: str) -> None:
        if name in VIDEO_ADJUSTMENTS:
            self._confirmed[name] = self._state.value(name)
            self._update_pending()

    @Slot(str)
    def revertAdjustment(self, name: str) -> None:
        if name in VIDEO_ADJUSTMENTS:
            self.setAdjustment(name, self._confirmed[name])

    # ----- what belongs to each file ---------------------------------------------------
    def _load_prefs(self, kind: str) -> None:
        """Every file starts as recorded, plus only what was changed for it."""
        self._kind = "audio" if kind == "audio" else "video"
        self._prefs = self.library.db.file_prefs(self._media["id"]) if self._media else {}
        self.engine.set_speed(_number(self._prefs.get("speed"), 1.0))
        visible = bool(self._prefs.get("subs", True))
        self.engine.set("sub-visibility", visible)
        self._state.insert("subtitlesVisible", visible)
        self._apply_audio()

    def _shared(self) -> bool:
        return self.settings.get(f"eq_shared_{self._kind}")

    def _equalizer(self) -> list[float]:
        """The bands that apply now: the shared ones, or else this file's."""
        return self._bands(self.settings.get(f"eq_{self._kind}") if self._shared()
                           else self._prefs.get("equalizer"))

    @staticmethod
    def _bands(values) -> list[float]:
        if not isinstance(values, list) or len(values) != len(EQ_BANDS):
            return [0.0] * len(EQ_BANDS)
        return [_number(v, 0.0) for v in values]

    def _apply_audio(self) -> None:
        equalizer = self._equalizer()
        normalize = bool(self._prefs.get("normalize", self.settings.get("normalize_all")))
        self._state.insert("equalizer", equalizer)
        self._state.insert("eqShared", self._shared())
        self._state.insert("normalize", normalize)
        try:
            self.engine.set_audio_processing(equalizer=equalizer, normalize=normalize)
        except Exception as exc:
            log.warning("could not apply the audio filters: %s", exc)
            self.message.emit("El motor rechazó ese ajuste de sonido.", True)

    def _apply_track_prefs(self) -> None:
        """What can only be set once the file is open."""
        self.engine.set("audio-delay", _number(self._prefs.get("audio_delay"), 0.0))
        self.engine.set("sub-delay", _number(self._prefs.get("sub_delay"), 0.0))
        for key, option, kind in (("aid", "aid", "audio"), ("sid", "sid", "sub")):
            wanted = self._prefs.get(key)
            # the file may have changed since: never ask for a track that is not there
            if wanted == "no" and kind == "sub":
                self.engine.set(option, "no")
            elif any(t["id"] == wanted for t in self.engine.tracks(kind)):
                self.engine.set(option, wanted)

    def _remember(self, key: str, value, usual=None) -> None:
        """Keep a change with its file; going back to the usual value forgets it."""
        if value == usual:
            self._prefs.pop(key, None)
        else:
            self._prefs[key] = value
        if self._media:
            self.library.db.set_file_prefs(self._media["id"], self._prefs)

    # ----- engine events ---------------------------------------------------------------
    def _on_loaded(self) -> None:
        if self.engine.path is None:
            return
        self._loaded = True
        self._apply_track_prefs()
        # mpv only reports changes, and a file that starts playing changes nothing.
        self._state.insert("paused", bool(self.engine.get("pause", False)))
        self._refresh_tracks()
        self._state.insert("audioDevices", self.engine.audio_devices())
        duration = self.engine.get("duration", 0.0)
        self._state.insert("duration", duration)
        if not self.engine.tracks("video") and not self.engine.tracks("audio"):
            self._on_failed("El archivo no contiene vídeo ni audio reproducible.")
        QTimer.singleShot(600, self.refreshInfo)
        if not self._on_screen and self._state.value("kind") == "video":
            if self._left_early:
                self._left_early = False
                self._pause_on_leaving(not self.engine.get("pause", False))
            if self.engine.tracks("audio"):
                self.engine.set_video(False)

    def _on_failed(self, message: str) -> None:
        self._loaded = False
        self._state.insert("error", message)
        self._state.insert("paused", True)

    def _refresh_tracks(self) -> None:
        self._state.insert("audioTracks", self.engine.tracks("audio"))
        self._state.insert("subtitleTracks", self.engine.tracks("sub"))

    def _on_property(self, name: str, value: object) -> None:
        s = self._state
        if name == "time-pos":
            if value is not None and self._loaded:
                s.insert("position", float(value))
        elif name == "duration":
            if value is not None:
                s.insert("duration", float(value))
        elif name == "pause":
            s.insert("paused", bool(value))
            if value:
                self.savePosition()
        elif name == "volume" and value is not None:
            s.insert("volume", float(value))
            self.settings.set("volume", float(value))
        elif name == "mute" and value is not None:
            s.insert("muted", bool(value))
            self.settings.set("muted", bool(value))
        elif name == "speed" and value is not None:
            s.insert("speed", round(float(value), 2))
        elif name == "track-list":
            self._refresh_tracks()
        elif name == "sub-delay" and value is not None:
            s.insert("subDelay", round(float(value), 2))
        elif name == "audio-delay" and value is not None:
            s.insert("audioDelay", round(float(value), 2))
        elif name == "eof-reached" and value:
            self._on_end()

    def _on_end(self) -> None:
        # A queued notification may belong to the previous file: ask the engine.
        if not self._loaded or not self.engine.get("eof-reached", False):
            return
        self.savePosition()
        if self.queue.repeat == "one":
            self.engine.seek(0)
            self.engine.set("pause", False)
        elif not self.hold(self._advance):
            self._advance()

    def _advance(self) -> None:
        """What happens after the last frame. Songs always go on; videos as chosen."""
        action = "play"
        if self._state.value("kind") == "video":
            action = self.settings.get("end_action")
            if action == "stop" and self.queue.repeat == "all":
                action = "play"  # asking to repeat the list is asking to go on
        if action == "stop":
            return
        for _ in range(len(self.queue)):  # skip entries whose file has gone
            if not self.queue.move(1, automatic=True):
                break
            if os.path.isfile(self.queue.current):
                self._load_current(paused=action == "next_paused")
                break

    # ----- persistence ----------------------------------------------------------------
    @Slot()
    def savePosition(self) -> None:
        if not (self._loaded and self._media and self._media["kind"] == "video"):
            return
        position = self.engine.get("time-pos")
        duration = self.engine.get("duration")
        if position is not None and duration:
            self.library.db.save_position(self._media["id"], float(position), float(duration))

    @Slot()
    def close(self) -> None:
        if not self._state.value("active") or self.hold(self.close):
            return
        self._close()

    def _close(self) -> None:
        self.savePosition()
        self._saver.stop()
        self._loaded = False
        self.engine.stop()
        self._on_screen = False
        self._pending = None
        self._state.insert("active", False)
        self.queue.set([])
        self._update_queue_state()
        self.library.refresh_all()
        self.closed.emit()

    def file_renamed(self, old: str, new: str) -> None:
        current = bool(self._state.value("active")) and old == self._state.value("path")
        self.queue.replace(old, new)
        if current:
            self._media = self.library.ensure_media(new)
            self._state.insert("path", new)
            if self._state.value("kind") == "video":
                self._state.insert("title", Path(new).stem)
        self._update_queue_state()

    def files_removed(self, gone: list[str]) -> None:
        for path in gone:
            current = path == self.queue.current
            self.queue.replace(path, None)
            if current:
                self._media = None  # its index row is gone
                if self._state.value("active"):
                    self._close()
        self._update_queue_state()

    def _let_go(self) -> None:
        """Close the open file everywhere the player holds it."""
        self._grabber.release()
        self.savePosition()
        self._loaded = False
        self.engine.stop()
        deadline = time.monotonic() + 2
        while not self.engine.get("idle-active", True) and time.monotonic() < deadline:
            time.sleep(0.02)

    def release_files(self, targets: list[str]) -> None:
        """About to rename, move or trash: Windows refuses while a file is open."""
        if (self._export is not None or not self._loaded or not self._state.value("active")
                or self._state.value("path") not in targets):
            return
        released = (self.engine.get("time-pos", 0.0) or 0.0, bool(self.engine.get("pause", False)),
                    self._adjustments(), dict(self._confirmed))
        self._let_go()
        self._released = released

    def files_settled(self) -> None:
        """The operation is over: open the file again, wherever it is now."""
        released, self._released = self._released, None
        if released is None or not self._state.value("active"):
            return
        position, paused, adjust, confirmed = released
        self._load_current(paused=paused, at=position)
        for name, value in adjust.items():
            if value:
                self._restore(name, value)
        self._confirmed = confirmed
        self._update_pending()

    # ----- transport --------------------------------------------------------------------
    @Slot()
    def playPause(self) -> None:
        if not self._loaded:
            return
        if self.engine.get("eof-reached", False):
            self.engine.seek(0)
            self.engine.set("pause", False)
        else:
            self.engine.set("pause", not self.engine.get("pause", False))

    @Slot()
    def pause(self) -> None:
        if self._loaded:
            self.engine.set("pause", True)

    @Slot()
    def stop(self) -> None:
        """Back to the beginning, paused."""
        if self._loaded:
            self.engine.set("pause", True)
            self.engine.seek(0)

    @Slot()
    def restart(self) -> None:
        if self._loaded:
            self.engine.seek(0)
            self.engine.set("pause", False)
            self._state.insert("resumedFrom", 0.0)

    @Slot(float)
    def seek(self, seconds: float) -> None:
        if self._loaded:
            self.engine.seek(seconds)

    @Slot(float)
    def seekBy(self, delta: float) -> None:
        if self._loaded:
            self.engine.seek_by(delta)

    @Slot()
    def next(self) -> None:
        if self.hold(self.next):
            return
        self.savePosition()
        if self.queue.move(1):
            self._load_current()

    @Slot()
    def previous(self) -> None:
        if self.hold(self.previous):
            return
        self.savePosition()
        if self._loaded and (self.engine.get("time-pos", 0) > 5 or self.queue.peek(-1) is None):
            self.engine.seek(0)
        elif self.queue.move(-1):
            self._load_current()

    @Slot(int)
    def jump(self, index: int) -> None:
        if index == self.queue.index or self.hold(lambda: self.jump(index)):
            return
        self.savePosition()
        if self.queue.jump(index):
            self._load_current()

    @Slot()
    def cycleRepeat(self) -> None:
        self.queue.cycle_repeat()
        self.settings.set("repeat", self.queue.repeat)
        self._update_queue_state()

    @Slot(str)
    def setRepeat(self, mode: str) -> None:
        self.queue.set_repeat(mode)
        self.settings.set("repeat", self.queue.repeat)
        self._update_queue_state()

    @Slot("QStringList")
    def playNext(self, paths: list[str]) -> None:
        files = [p for p in paths if kind_of(p) in PLAYABLE]
        if not files:
            self.message.emit("Las fotos no van en la cola de reproducción.", True)
            return
        if not self._state.value("active"):
            self.open(files)
            return
        for path in reversed(files):
            self.queue.play_next(path)
        self._update_queue_state()
        self.message.emit("Se reproducirá a continuación.", False)

    @Slot()
    def toggleShuffle(self) -> None:
        self.queue.set_shuffle(not self.queue.shuffle)
        self._update_queue_state()

    # ----- sound and picture --------------------------------------------------------------
    @Slot(float)
    def setVolume(self, value: float) -> None:
        self.engine.set_volume(value)
        if value > 0 and self.engine.get("mute", False):
            self.engine.set("mute", False)

    @Slot(float)
    def changeVolume(self, delta: float) -> None:
        self.setVolume(self.engine.get("volume", 0.0) + delta)

    @Slot()
    def toggleMute(self) -> None:
        self.engine.set("mute", not self.engine.get("mute", False))

    @Slot(float)
    def setSpeed(self, value: float) -> None:
        self.engine.set_speed(value)
        speed = round(float(self.engine.get("speed", 1.0)), 2)
        self._state.insert("speed", speed)
        self._remember("speed", speed, 1.0)

    @Slot(int)
    def stepSpeed(self, direction: int) -> None:
        current = self.engine.get("speed", 1.0)
        options = [s for s in SPEEDS if (s - current) * direction > 0.001]
        if options:
            self.setSpeed(min(options) if direction > 0 else max(options))

    @Slot(int)
    def setAudioTrack(self, track: int) -> None:
        self.engine.set("aid", track)
        self._remember("aid", track)
        self._refresh_tracks()

    @Slot(int)
    def setSubtitleTrack(self, track: int) -> None:
        self.engine.set("sid", track if track > 0 else "no")
        self._remember("sid", track if track > 0 else "no")
        if track > 0:
            self._set_subtitles_visible(True)
        self._refresh_tracks()

    def _set_subtitles_visible(self, value: bool) -> None:
        self.engine.set("sub-visibility", value)
        self._state.insert("subtitlesVisible", value)
        self._remember("subs", value, True)

    @Slot()
    def toggleSubtitles(self) -> None:
        self._set_subtitles_visible(not self._state.value("subtitlesVisible"))

    @Slot(str)
    def loadSubtitle(self, url: str) -> None:
        path = local_path(url)
        if Path(path).suffix.lower() not in SUBTITLE_EXTENSIONS or not os.path.isfile(path):
            self.message.emit("Elige un archivo de subtítulos SRT, ASS, SSA o VTT.", True)
            return
        if not self._loaded:
            return
        try:
            self.engine.add_subtitle(path)
        except Exception:
            self.message.emit("No se pudieron leer esos subtítulos.", True)
            return
        self._set_subtitles_visible(True)
        self._refresh_tracks()
        self.message.emit("Subtítulos cargados.", False)

    @Slot(float)
    def shiftSubtitles(self, delta: float) -> None:
        self.setSubtitleDelay(0.0 if delta == 0 else self.engine.get("sub-delay", 0.0) + delta)

    @Slot(float)
    def shiftAudio(self, delta: float) -> None:
        self.setAudioDelay(0.0 if delta == 0 else self.engine.get("audio-delay", 0.0) + delta)

    @Slot(float)
    def setSubtitleDelay(self, seconds: float) -> None:
        self._set_delay("sub-delay", "subDelay", "sub_delay", seconds)

    @Slot(float)
    def setAudioDelay(self, seconds: float) -> None:
        self._set_delay("audio-delay", "audioDelay", "audio_delay", seconds)

    def _set_delay(self, option: str, shown: str, key: str, seconds: float) -> None:
        value = round(min(max(seconds, -600.0), 600.0), 2)
        self.engine.set(option, value)
        self._state.insert(shown, value)
        self._remember(key, value, 0.0)

    @Slot(int, float)
    def setEqualizerBand(self, band: int, gain: float) -> None:
        values = self._equalizer()
        if 0 <= band < len(values):
            values[band] = round(min(max(gain, -12.0), 12.0), 1)
            self._set_equalizer(values)

    @Slot(str, result="QVariantList")
    def equalizerPreset(self, name: str) -> list:
        values = [float(v) for v in EQ_PRESETS.get(name, EQ_PRESETS["Normal"])]
        self._set_equalizer(values)
        return values

    def _set_equalizer(self, values: list[float]) -> None:
        if self._shared():  # each file's own stays put, for when this is switched off
            self.settings.set(f"eq_{self._kind}", values)
        else:
            self._remember("equalizer", values, [0.0] * len(EQ_BANDS))
        self._apply_audio()

    def _share_equalizer(self, kind: str, shared: bool) -> None:
        """Switched on while a file with its own equalizer plays: that one is kept for all."""
        if shared and self._state.value("active") and self._kind == kind:
            own = self._bands(self._prefs.get("equalizer"))
            if any(own):
                self.settings.set(f"eq_{kind}", own)
        self._apply_audio()

    @Slot(str, str)
    def setSharedEqualizer(self, kind: str, name: str) -> None:
        """Choose, from Settings, the preset used by all the music or all the videos."""
        if kind in ("audio", "video") and name in EQ_PRESETS:
            self.settings.set(f"eq_{kind}", [float(v) for v in EQ_PRESETS[name]])
            self._apply_audio()

    @Slot(bool)
    def setNormalize(self, value: bool) -> None:
        self._remember("normalize", value, self.settings.get("normalize_all"))
        self._apply_audio()

    @Slot()
    def resetAudio(self) -> None:
        """This file's sound as it was recorded."""
        self._prefs.pop("normalize", None)
        self.setAudioDelay(0.0)
        self._set_equalizer([0.0] * len(EQ_BANDS))

    @Slot(str)
    def setAspect(self, mode: str) -> None:
        self.engine.set_aspect_mode(mode)
        self._state.insert("aspect", mode)

    @Slot(str)
    def setAspectRatio(self, ratio: str) -> None:
        self.engine.set_aspect_ratio(ratio)
        self._state.insert("aspectRatio", ratio)

    @Slot(float)
    def setZoom(self, value: float) -> None:
        """log2 scale factor: 0 is 100 %, 1 is 200 %."""
        value = min(max(value, -1.0), 2.0)
        self.engine.set("video-zoom", value)
        if value <= 0:
            self.engine.set("video-pan-x", 0)
            self.engine.set("video-pan-y", 0)
        self._state.insert("zoom", value)

    @Slot(float, float)
    def panBy(self, dx: float, dy: float) -> None:
        """Drag an enlarged picture; arguments are fractions of the view."""
        scale = 2.0 ** float(self._state.value("zoom"))
        if scale <= 1:
            return
        limit = (1 - 1 / scale) / 2
        for name, delta in (("video-pan-x", dx), ("video-pan-y", dy)):
            value = self.engine.get(name, 0.0) + delta / scale
            self.engine.set(name, min(max(value, -limit), limit))

    @Slot()
    def rotate(self) -> None:
        value = (int(self._state.value("rotation")) + 90) % 360
        self.engine.set("video-rotate", value)
        self._state.insert("rotation", value)

    @Slot(str)
    def toggleFlip(self, axis: str) -> None:
        if not self._loaded or axis not in ("h", "v"):
            return
        key = "flipH" if axis == "h" else "flipV"
        value = not self._state.value(key)
        try:
            self.engine.set_flip(axis, value)
        except Exception:
            self.message.emit("No se puede voltear este vídeo.", True)
            return
        self._state.insert(key, value)

    @Slot(str, int)
    def setAdjustment(self, name: str, value: int) -> None:
        if name in VIDEO_ADJUSTMENTS:
            value = min(max(value, -100), 100)
            self.engine.set(name, value)
            self._state.insert(name, value)
            self._update_pending()

    @Slot()
    def resetPicture(self) -> None:
        for name in VIDEO_ADJUSTMENTS:
            self.setAdjustment(name, 0)
        self.setZoom(0)
        self.setAspect("fit")
        self.setAspectRatio("")
        self.engine.set("video-rotate", 0)
        self._state.insert("rotation", 0)
        for axis, key in (("h", "flipH"), ("v", "flipV")):
            if self._state.value(key):
                self.toggleFlip(axis)

    @Slot()
    def toggleFavorite(self) -> None:
        if self._media:
            self.library.toggleFavorite([self._media["path"]])
            self._media = self.library.db.get(self._media["id"])
            self._state.insert("favorite", bool(self._media and self._media["favorite"]))

    @Slot()
    def refreshInfo(self) -> None:
        if self._loaded:
            self._state.insert("info", self.engine.info())

    # ----- timeline preview ------------------------------------------------------------------
    @Slot(float)
    def requestPreview(self, seconds: float) -> None:
        path = self._state.value("path")
        if self._loaded and path and kind_of(path) == "video":
            self._grabber.request(path, seconds)

    def _on_preview(self, payload: tuple) -> None:
        path, _, frame = payload
        if path != self._state.value("path"):
            return
        self._preview_count += 1
        self.previews.images["frame"] = to_qimage(frame)
        self._state.insert("previewSource", f"image://preview/frame/{self._preview_count}")

    @Slot(float, result=str)
    def formatTime(self, seconds: float) -> str:
        return human_duration(max(seconds, 0))

    def shutdown(self) -> None:
        if self._export is not None:
            self._export["cancel"].set()
            self._export["thread"].join(timeout=30)
        self.savePosition()
        self._saver.stop()
        self._loaded = False
        self._grabber.stop()
