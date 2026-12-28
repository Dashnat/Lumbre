"""Picture viewer, slideshow and non-destructive editor."""
from __future__ import annotations

import logging
import os
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Property, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtQml import QQmlPropertyMap

from lumbre.images import editing, loader, metadata
from lumbre.ui.library_controller import local_path
from lumbre.ui.providers import MemoryProvider, to_qimage

log = logging.getLogger(__name__)
DISPLAY_LIMIT = 8192  # common GPU texture limit
PROXY_SIDE = 1600
LEFTOVER_SIDE = 1920  # enough for the picture that shrinks away when the viewer closes


class ViewerController(QObject):
    message = Signal(str, bool)
    opened = Signal()
    closed = Signal()
    confirmDiscard = Signal()  # edits would be lost: the interface must ask

    _decoded = Signal(object)
    _rendered = Signal(object)

    def __init__(self, library, settings, provider: MemoryProvider,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.library, self.settings, self.provider = library, settings, provider
        self.items: list[str] = []
        self.index = -1
        self.history = editing.EditHistory()
        self._saved: editing.EditParams | None = None
        self._saving: dict[str, tuple[str, editing.EditParams]] = {}
        self._pending = None
        self._showing_proxy = False
        self._proxy: Image.Image | None = None
        self._preview = editing.EditParams()
        self._token = 0
        self._render_busy = self._render_dirty = False
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="viewer")
        self._info: list = []

        self._state = QQmlPropertyMap(self)
        for key, value in dict(
                active=False, path="", name="", index=0, count=0, source="", animated=False,
                imageWidth=0, imageHeight=0, loading=False, error="", editing=False,
                canUndo=False, canRedo=False, dirty=False, favorite=False, slideshow=False,
                reduced=False, leftover="").items():
            self._state.insert(key, value)
        self._edit = QQmlPropertyMap(self)
        self._publish_edit(editing.EditParams())

        self._decoded.connect(self._on_decoded, Qt.ConnectionType.QueuedConnection)
        self._rendered.connect(self._on_rendered, Qt.ConnectionType.QueuedConnection)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._slideshow_step)

    infoChanged = Signal()
    state = Property(QObject, lambda self: self._state, constant=True)
    edit = Property(QObject, lambda self: self._edit, constant=True)
    info = Property("QVariantList", lambda self: self._info, notify=infoChanged)
    filters = Property("QVariantList", lambda self: list(editing.FILTERS), constant=True)

    # ----- unsaved edits -----------------------------------------------------------
    @Slot(result=bool)
    def unsaved(self) -> bool:
        current = self.history.current
        return (bool(self._state.value("editing")) and not current.is_identity
                and current != self._saved)

    def hold(self, action) -> bool:
        """If going on would lose edits, keep `action` for later and ask."""
        if not self.unsaved():
            return False
        self._pending = action
        self.confirmDiscard.emit()
        return True

    @Slot()
    def discardAndContinue(self) -> None:
        action, self._pending = self._pending, None
        self.discard()
        if action:
            action()

    @Slot()
    def discard(self) -> None:
        self.history.reset()
        self._saved = None
        self._publish_edit(self.history.current)
        for key in ("canUndo", "canRedo", "dirty"):
            self._state.insert(key, False)

    # ----- navigation ------------------------------------------------------------
    def open(self, files: list[str], index: int = 0) -> None:
        if not files or self.hold(lambda: self.open(files, index)):
            return
        self.items = list(files)
        self.index = min(max(index, 0), len(files) - 1)
        self._load()
        self.opened.emit()

    def _load(self) -> None:
        path = self.items[self.index]
        self._token += 1
        token = self._token
        self.history.reset()
        self._saved = None
        self._proxy = None
        self._showing_proxy = False
        self._publish_edit(self.history.current)
        row = self.library.ensure_media(path) if os.path.isfile(path) else None
        if row:
            self.library.db.add_history(row["id"])
        animated = False
        if Path(path).suffix.lower() in (".gif", ".webp", ".png") and os.path.isfile(path):
            try:
                with Image.open(path) as probe:
                    animated = bool(getattr(probe, "is_animated", False))
                    animated_size = probe.size
            except Exception:
                animated = False
        for key, value in dict(
                active=True, path=path, name=Path(path).name, index=self.index,
                count=len(self.items), animated=animated, loading=not animated, error="",
                editing=False, canUndo=False, canRedo=False, dirty=False, reduced=False,
                favorite=bool(row and row["favorite"])).items():
            self._state.insert(key, value)
        self._info = []
        self.infoChanged.emit()
        if animated:
            self._state.insert("imageWidth", animated_size[0])
            self._state.insert("imageHeight", animated_size[1])
            self._state.insert("source", QUrl.fromLocalFile(path).toString())
        self._pool.submit(self._decode, token, path, animated)

    def _decode(self, token: int, path: str, animated: bool) -> None:
        if token != self._token:
            return  # the user has already moved on
        try:
            if animated:
                with Image.open(path) as probe:
                    size = probe.size
                payload = (token, None, None, size, metadata.describe(path, size), "")
            else:
                img, size = loader.load(path, DISPLAY_LIMIT)
                proxy = img.copy()
                proxy.thumbnail((PROXY_SIDE, PROXY_SIDE), Image.Resampling.LANCZOS)
                payload = (token, to_qimage(img), proxy, size, metadata.describe(path, size), "")
        except loader.ImageError as exc:
            payload = (token, None, None, (0, 0), metadata.describe(path), str(exc))
        except Exception as exc:
            log.exception("could not decode %s", path)
            payload = (token, None, None, (0, 0), [], f"No se pudo abrir la imagen: {exc}")
        self._decoded.emit(payload)

    def _on_decoded(self, payload: tuple) -> None:
        token, image, proxy, size, info, error = payload
        if token != self._token:
            return
        self._showing_proxy = False
        self._info = info
        self.infoChanged.emit()
        if self._state.value("animated"):
            return
        self._proxy = proxy
        self._state.insert("loading", False)
        self._state.insert("error", error)
        if image is None:
            self._state.insert("source", "")
            return
        self._state.insert("imageWidth", size[0])
        self._state.insert("imageHeight", size[1])
        self._state.insert("reduced", max(size) > DISPLAY_LIMIT)
        self._show(image, token)

    def _show(self, image, token: int) -> None:
        self.provider.images.clear()
        self._render_serial = getattr(self, "_render_serial", 0) + 1
        key = f"p{token}_{self._render_serial}"
        self.provider.images[key] = image
        self._state.insert("source", f"image://view/{key}")

    def _step(self, delta: int) -> None:
        if len(self.items) > 1 and not self.hold(lambda: self._step(delta)):
            self.index = (self.index + delta) % len(self.items)
            self._load()

    @Slot()
    def next(self) -> None:
        self._step(1)

    @Slot()
    def previous(self) -> None:
        self._step(-1)

    @Slot()
    def close(self) -> None:
        if not self._state.value("active") or self.hold(self.close):
            return
        self.setSlideshow(False)
        self._state.insert("editing", False)
        self._token += 1
        self._proxy = None
        self._keep_leftover()
        self._state.insert("active", False)
        self._state.insert("source", "")
        self.library.refresh_all()
        self.closed.emit()

    def _keep_leftover(self) -> None:
        """Frees the picture on screen, keeping a small copy for the closing animation.

        The file itself will not do: it may be one that QML cannot read (HEIC, RAW), or so big
        that loading it again would stall the interface.
        """
        shown = None
        if not (self._state.value("loading") or self._state.value("animated")):
            shown = next(iter(self.provider.images.values()), None)
        self.provider.images.clear()
        leftover = ""
        if shown is not None:
            if max(shown.width(), shown.height()) > LEFTOVER_SIDE:
                shown = shown.scaled(LEFTOVER_SIDE, LEFTOVER_SIDE,
                                     Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
            key = f"left{self._token}"
            self.provider.images[key] = shown
            leftover = f"image://view/{key}"
        self._state.insert("leftover", leftover)

    def file_renamed(self, old: str, new: str) -> None:
        self.items = [new if p == old else p for p in self.items]
        if self._state.value("path") == old:
            self._state.insert("path", new)
            self._state.insert("name", Path(new).name)

    def files_removed(self, gone: list[str]) -> None:
        if not self._state.value("active"):
            return
        current = self._state.value("path")
        before = sum(1 for p in self.items[:self.index] if p in gone)
        self.items = [p for p in self.items if p not in gone]
        if not self.items:
            self.discard()
            self.close()
            return
        self.index = min(self.index - before, len(self.items) - 1)
        if current in gone:
            self.discard()  # the picture itself is gone
            self._load()
        else:
            self._state.insert("index", self.index)
            self._state.insert("count", len(self.items))

    @Slot()
    def toggleFavorite(self) -> None:
        path = self._state.value("path")
        self.library.toggleFavorite([path])
        self._state.insert("favorite", self.library.isFavorite(path))

    # ----- slideshow ----------------------------------------------------------------
    @Slot(bool)
    def setSlideshow(self, running: bool) -> None:
        running = running and len(self.items) > 1
        if running and self.hold(lambda: self.setSlideshow(True)):
            return
        if running:
            self.setEditing(False)
            self._seen = {self.index}
            self._timer.start(min(max(self.settings.get("slideshow_interval"), 1), 3600) * 1000)
        else:
            self._timer.stop()
        self._state.insert("slideshow", running)

    def _slideshow_step(self) -> None:
        if self._state.value("loading"):
            return
        loop = self.settings.get("slideshow_loop")
        if self.settings.get("slideshow_shuffle") and len(self.items) > 2:
            left = [i for i in range(len(self.items)) if i not in self._seen]
            if not left:
                if not loop:
                    self.setSlideshow(False)
                    return
                self._seen.clear()
                left = [i for i in range(len(self.items)) if i != self.index]
            self.index = random.choice(left)
            self._seen.add(self.index)
            self._load()
        elif not loop and self.index >= len(self.items) - 1:
            self.setSlideshow(False)
        else:
            self._step(1)

    # ----- editing --------------------------------------------------------------------
    def _publish_edit(self, params: editing.EditParams) -> None:
        for key, value in vars(params).items():
            if key == "crop":
                self._edit.insert("cropped", value is not None)
            else:
                self._edit.insert(key, value)

    @Slot(bool)
    def setEditing(self, enabled: bool) -> None:
        if enabled and (self._state.value("animated") or self._proxy is None):
            self.message.emit("Esta imagen no se puede editar.", True)
            return
        if enabled:
            self.setSlideshow(False)
        elif self.hold(lambda: self.setEditing(False)):
            return
        else:
            self.discard()
            if self._showing_proxy:  # go back to the full resolution picture
                self._showing_proxy = self._render_dirty = False
                self._token += 1
                self._pool.submit(self._decode, self._token, self._state.value("path"), False)
        self._state.insert("editing", enabled)

    def _apply(self, params: editing.EditParams) -> None:
        self._preview = params
        self._publish_edit(params)
        self._state.insert("canUndo", self.history.can_undo)
        self._state.insert("canRedo", self.history.can_redo)
        self._state.insert("dirty", not self.history.current.is_identity)
        self._render()

    def _render(self) -> None:
        if self._proxy is None:
            return
        if self._render_busy:
            self._render_dirty = True  # render the newest recipe when free
            return
        self._render_busy = True
        self._pool.submit(self._render_job, self._token, self._proxy, self._preview)

    def _render_job(self, token: int, proxy: Image.Image, params: editing.EditParams) -> None:
        try:
            image = to_qimage(editing.apply(proxy, params))
        except Exception:
            log.exception("edit preview failed")
            image = None
        self._rendered.emit((token, image))

    def _on_rendered(self, payload: tuple) -> None:
        token, image = payload
        self._render_busy = False
        if token == self._token and image is not None:
            self._state.insert("imageWidth", image.width())
            self._state.insert("imageHeight", image.height())
            self._showing_proxy = True
            self._show(image, token)
        if self._render_dirty:
            self._render_dirty = False
            self._render()

    @staticmethod
    def _clean(key: str, value: object) -> dict:
        if key in ("grayscale", "flip_h", "flip_v"):
            return {key: bool(value)}
        if key == "filter" and value in editing.FILTERS:
            return {key: value}
        if key in ("exposure", "brightness", "contrast", "highlights", "shadows", "saturation",
                   "temperature"):
            return {key: min(max(float(value), -1.0), 1.0)}
        if key == "sharpness":
            return {key: min(max(float(value), 0.0), 1.0)}
        if key == "angle":
            return {key: min(max(float(value), -45.0), 45.0)}
        raise ValueError(key)

    @Slot(str, "QVariant")
    def preview(self, key: str, value: object) -> None:
        """Live feedback while a slider is being dragged; not yet undoable."""
        from dataclasses import replace

        if self._state.value("editing"):
            self._preview = replace(self.history.current, **self._clean(key, value))
            self._publish_edit(self._preview)
            self._render()

    @Slot(str, "QVariant")
    def commit(self, key: str, value: object) -> None:
        if self._state.value("editing"):
            self._apply(self.history.push(**self._clean(key, value)))

    @Slot(int)
    def rotate(self, turns: int) -> None:
        if self._state.value("editing"):
            params = self.history.current
            self._apply(self.history.push(**editing.rotated(params, turns)))

    @Slot(str)
    def flip(self, axis: str) -> None:
        if self._state.value("editing"):
            params = self.history.current
            self._apply(self.history.push(**editing.flipped(params, axis)))

    @Slot(float, float, float, float)
    def setCrop(self, x: float, y: float, w: float, h: float) -> None:
        """Crop rectangle relative to the picture as currently shown."""
        if not self._state.value("editing") or w < 0.02 or h < 0.02:
            return
        x, y, w, h = editing.clamp_crop(x, y, w, h)
        old = self.history.current.crop
        if old:  # compose with the existing crop
            ox, oy, ow, oh = old
            x, y, w, h = ox + x * ow, oy + y * oh, w * ow, h * oh
        self._apply(self.history.push(crop=(x, y, w, h)))

    @Slot()
    def undo(self) -> None:
        if self._state.value("editing"):
            self._apply(self.history.undo())

    @Slot()
    def redo(self) -> None:
        if self._state.value("editing"):
            self._apply(self.history.redo())

    @Slot()
    def resetEdits(self) -> None:
        if self._state.value("editing"):
            self._apply(self.history.push(**vars(editing.EditParams())))

    @Slot(result=str)
    def suggestedCopyUrl(self) -> str:
        return QUrl.fromLocalFile(str(editing.suggested_copy(self._state.value("path")))).toString()

    @Slot(str)
    def saveCopy(self, url: str) -> None:
        source = self._state.value("path")
        target = local_path(url) if url else str(editing.suggested_copy(source))
        params = self.history.current
        self._saving[str(Path(target))] = (source, params)
        self.message.emit("Guardando copia…", False)
        self._pool.submit(self._save_job, source, params, target)

    saved = Signal(str, str)

    def _save_job(self, source: str, params: editing.EditParams, target: str) -> None:
        try:
            result = editing.save_copy(source, params, str(Path(target)))
            self.saved.emit(str(result), "")
        except (ValueError, OSError, loader.ImageError) as exc:
            self.saved.emit("", str(exc))

    def on_saved(self, path: str, error: str) -> None:
        if error:
            self.message.emit(f"No se guardó la copia: {error}", True)
            return
        source, params = self._saving.pop(path, ("", None))
        if source == self._state.value("path"):
            self._saved = params
        self.library.ensure_media(path)
        self.library.refresh_all()
        self.message.emit(f"Copia guardada como {Path(path).name}.", False)

    def shutdown(self) -> None:
        self._timer.stop()
        self._token += 1
        # not cancelled: a copy waiting to be saved must still be written
        self._pool.shutdown(wait=True)
