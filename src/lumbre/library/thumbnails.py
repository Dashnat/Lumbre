"""Thumbnail cache and the background worker that fills it.

Video frames are grabbed with libmpv itself, so no ffmpeg binary is needed.
"""
from __future__ import annotations

import hashlib
import io
import itertools
import logging
import os
import queue
import threading
import time
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageStat

from lumbre.db.database import Database
from lumbre.images import loader, metadata
from lumbre.library import coverart

log = logging.getLogger(__name__)
THUMB_SIDE = 480

#: Options that keep every mpv instance from running external code or fetching URLs.
SAFE_MPV_OPTIONS = dict(load_scripts=False, config=False, ytdl=False, terminal=False,
                        audio_file_auto="no", access_references="no")


def cache_path(cache_dir: Path, path: str, mtime: float, size: int) -> Path:
    key = hashlib.sha1(f"{path}|{mtime}|{size}".encode("utf-8", "surrogatepass")).hexdigest()
    return cache_dir / "thumbs" / key[:2] / f"{key}.jpg"


def _save(img: Image.Image, target: Path) -> None:
    img.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.Resampling.LANCZOS)
    if img.mode == "RGBA":
        flat = Image.new("RGB", img.size, (38, 46, 62))
        flat.paste(img, mask=img.getchannel("A"))
        img = flat
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(f".{threading.get_ident()}.tmp")
    img.convert("RGB").save(temp, "JPEG", quality=82)
    os.replace(temp, target)


def open_grabber(path: str, start: str):
    """A paused, windowless mpv positioned at `start`, or None if it cannot decode."""
    import mpv

    player = mpv.MPV(vo="null", ao="null", aid="no", sid="no", sub_auto="no", pause=True,
                     hwdec="no", start=start, hr_seek="no", **SAFE_MPV_OPTIONS)
    player.play(str(path))
    deadline, started = time.monotonic() + 10, time.monotonic()
    while time.monotonic() < deadline:
        if player.time_pos is not None and player.video_params:
            return player
        # idle again after a moment means the file failed or has no video
        if time.monotonic() - started > 0.5 and player.idle_active:
            break
        time.sleep(0.02)
    if player.duration is not None and not player.idle_active:
        return player
    player.terminate()
    return None


def grab(player) -> Image.Image | None:
    for _ in range(40):
        try:
            frame = player.screenshot_raw(includes="video")
            if frame is not None:
                return frame.convert("RGB")
        except Exception:
            pass
        time.sleep(0.025)
    return None


def probe_video(path: str, target: Path) -> dict:
    info: dict = {}
    frame = attached = None
    for start in ("20%", "50%"):
        player = open_grabber(path, start)
        if player is None:
            break
        try:
            info["duration"] = player.duration
            params = player.video_params or {}
            info["width"], info["height"] = params.get("w"), params.get("h")
            info["codec"] = player.video_format
            if attached is None:  # a cover stored in the file wins over a frame
                attached = any(t.get("albumart") for t in (player.track_list or []))
            frame = grab(player) if params else None
        finally:
            player.terminate()
        # a fade or black leader makes a useless cover: try the middle instead
        if frame is None or ImageStat.Stat(frame.convert("L")).mean[0] > 18:
            break
    if attached:
        data = coverart.video_attachment(path)
        if data:
            frame = Image.open(io.BytesIO(data)).convert("RGB")
    if frame is not None:
        _save(frame, target)
    return info


def probe_audio(path: str, target: Path) -> dict:
    """Tags, duration and the picture: embedded, or a cover file in the folder."""
    info, data = coverart.read_audio(path)
    picture = None
    if data:
        try:
            picture = Image.open(io.BytesIO(data))
            picture.load()
        except Exception:
            picture = None
    if picture is None:
        beside = coverart.folder_cover(path)
        if beside:
            try:
                picture, _ = loader.load(str(beside), THUMB_SIDE)
            except loader.ImageError:
                picture = None
    if picture is not None:
        _save(picture.convert("RGB"), target)
    return info


def probe_image(path: str, target: Path) -> dict:
    img, size = loader.load(path, THUMB_SIDE)
    _save(img, target)
    return {"width": size[0], "height": size[1], "taken_at": metadata.capture_time(path)}


def generate(path: str, kind: str, target: Path) -> dict:
    """Create the thumbnail and return what was learnt about the file."""
    probe = {"video": probe_video, "audio": probe_audio}.get(kind, probe_image)
    return probe(path, target)


class Thumbnailer:
    """Priority queue served by worker threads (one for video, one for pictures).

    Visible items (priority 0) jump ahead of the background pass (priority 1).
    `on_done(media_id, thumb_path | "")` is called from a worker thread.
    """

    def __init__(self, db_path: str, cache_dir: Path,
                 on_done: Callable[[int, str], None]) -> None:
        self.db_path, self.cache_dir, self.on_done = db_path, cache_dir, on_done
        self._queues = {k: queue.PriorityQueue() for k in ("video", "image")}
        self._pending: dict[int, int] = {}
        self._failed: set[tuple[int, float]] = set()
        self._order = itertools.count()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._threads = [threading.Thread(target=self._run, args=(k,), daemon=True,
                                          name=f"thumbs-{k}") for k in self._queues]
        for thread in self._threads:
            thread.start()

    def path_for(self, row: dict) -> Path:
        return cache_path(self.cache_dir, row["path"], row["mtime"], row["size"])

    def request(self, row: dict, priority: int = 0) -> None:
        media_id = row["id"]
        with self._lock:
            if (media_id, row["mtime"]) in self._failed:
                return
            queued = self._pending.get(media_id)
            if queued is not None and queued <= priority:
                return
            self._pending[media_id] = priority
        # newest visible requests first: they are what the user is looking at
        order = -next(self._order) if priority == 0 else next(self._order)
        lane = "video" if row["kind"] == "video" else "image"
        self._queues[lane].put((priority, order, dict(row)))

    @property
    def pending(self) -> int:
        with self._lock:
            return len(self._pending)

    def stop(self) -> None:
        self._stop.set()
        for q in self._queues.values():
            q.put((-1, 0, None))
        for thread in self._threads:
            thread.join(timeout=12)

    def _run(self, kind: str) -> None:
        db = Database(self.db_path)
        try:
            while not self._stop.is_set():
                _, _, row = self._queues[kind].get()
                if row is None:
                    break
                with self._lock:
                    if row["id"] not in self._pending:
                        continue  # already handled through another priority
                try:
                    self._process(db, row)
                except Exception:
                    log.exception("thumbnail worker failed on %s", row["path"])
        finally:
            db.close()

    def _process(self, db: Database, row: dict) -> None:
        target = self.path_for(row)
        result = str(target)
        info: dict = {}
        try:
            if not target.exists() or not row.get("probed"):
                info = generate(row["path"], row["kind"], target)
                db.set_probe(row["id"], **info)
        except loader.ImageError as exc:
            log.info("no thumbnail for %s: %s", row["path"], exc)
        except Exception as exc:
            log.warning("no thumbnail for %s: %s", row["path"], exc)
        if not target.exists():
            result = ""
            if not info:
                db.set_probe(row["id"])
            with self._lock:
                self._failed.add((row["id"], row["mtime"]))
        with self._lock:
            self._pending.pop(row["id"], None)
        if not self._stop.is_set():
            self.on_done(row["id"], result)
