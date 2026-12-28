"""Draws libmpv beneath the Qt Quick scene.

mpv gets its own OpenGL context (sharing textures with Qt's) because leaked GL
state from Qt corrupted colours; see docs/DECISIONES.md. Requires the "basic"
render loop, so everything here runs on the GUI thread.
"""
from __future__ import annotations

import logging

import mpv
from PySide6.QtCore import QByteArray, Qt, Signal
from PySide6.QtGui import QOffscreenSurface, QOpenGLContext
from PySide6.QtOpenGL import QOpenGLFramebufferObject
from PySide6.QtQuick import QQuickItem

log = logging.getLogger(__name__)

GL_READ_FRAMEBUFFER, GL_DRAW_FRAMEBUFFER, GL_FRAMEBUFFER = 0x8CA8, 0x8CA9, 0x8D40
GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D = 0x8CE0, 0x0DE1
GL_COLOR_BUFFER_BIT, GL_LINEAR = 0x4000, 0x2601


def _proc_address(_ctx, name):
    return int(QOpenGLContext.currentContext().getProcAddress(QByteArray(name)))


class VideoSurface(QQuickItem):
    """QML item marking where the current video is drawn."""

    engine = None  # set once by the application before the QML is loaded
    frameWanted = Signal()
    failed = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._window = None
        self._proc = mpv.MpvGlGetProcAddressFn(_proc_address)
        self._context: QOpenGLContext | None = None
        self._offscreen: QOffscreenSurface | None = None
        self._render = None
        self._fbo: QOpenGLFramebufferObject | None = None
        self._reader: QOpenGLFramebufferObject | None = None
        self._broken = False
        self.frames = 0
        self.frameWanted.connect(self._request_update, Qt.ConnectionType.QueuedConnection)
        self.windowChanged.connect(self._attach)

    def _attach(self, window) -> None:
        if window is None or window is self._window:
            return
        self._window = window
        window.beforeRenderPassRecording.connect(self._paint, Qt.ConnectionType.DirectConnection)
        window.sceneGraphInvalidated.connect(self.release, Qt.ConnectionType.DirectConnection)

    def _request_update(self) -> None:
        if self._window is not None:
            self._window.update()

    def _target(self) -> tuple[int, int, int, int] | None:
        """Destination rectangle in OpenGL window pixels."""
        if not self.isVisible() or self.width() < 2 or self.height() < 2:
            return None
        ratio = self._window.effectiveDevicePixelRatio()
        origin = self.mapToScene(self.boundingRect().topLeft())
        x, y = round(origin.x() * ratio), round(origin.y() * ratio)
        w, h = round(self.width() * ratio), round(self.height() * ratio)
        return x, round(self._window.height() * ratio) - y - h, w, h

    def _create(self, qt: QOpenGLContext) -> None:
        self._offscreen = QOffscreenSurface()
        self._offscreen.setFormat(qt.format())
        self._offscreen.create()
        self._context = QOpenGLContext()
        self._context.setFormat(qt.format())
        self._context.setShareContext(qt)
        if not self._context.create() or not self._context.makeCurrent(self._offscreen):
            raise RuntimeError("no se pudo crear el contexto OpenGL")
        self._render = mpv.MpvRenderContext(
            self.engine.player, "opengl",
            opengl_init_params={"get_proc_address": self._proc})
        self._render.update_cb = self.frameWanted.emit

    def _paint(self) -> None:
        if self._broken or self.engine is None:
            return
        target = self._target()
        if self._render is not None and target is None:
            return
        self._window.beginExternalCommands()
        qt = QOpenGLContext.currentContext()
        screen = qt.surface()
        try:
            if self._render is None:
                self._create(qt)
                qt.makeCurrent(screen)
                self.engine.surface_ready()
            if target is None:
                return
            x, y, w, h = target
            self._context.makeCurrent(self._offscreen)
            if self._fbo is None or (self._fbo.width(), self._fbo.height()) != (w, h):
                self._fbo = QOpenGLFramebufferObject(w, h)
            self._render.render(flip_y=False, block_for_target_time=False,
                                opengl_fbo={"w": w, "h": h, "fbo": self._fbo.handle()})
            self._context.functions().glFlush()
            texture = self._fbo.texture()

            qt.makeCurrent(screen)
            gl = qt.extraFunctions()
            if self._reader is None:
                self._reader = QOpenGLFramebufferObject(1, 1)
            screen_fbo = qt.defaultFramebufferObject()
            gl.glBindFramebuffer(GL_READ_FRAMEBUFFER, self._reader.handle())
            gl.glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0,
                                      GL_TEXTURE_2D, texture, 0)
            gl.glBindFramebuffer(GL_DRAW_FRAMEBUFFER, screen_fbo)
            # mpv's rows are top-down, the window's bottom-up: blit mirrored.
            gl.glBlitFramebuffer(0, 0, w, h, x, y + h, x + w, y, GL_COLOR_BUFFER_BIT, GL_LINEAR)
            gl.glBindFramebuffer(GL_FRAMEBUFFER, screen_fbo)
            self.frames += 1
        except Exception as exc:
            log.exception("video output failed")
            self._broken = True
            self.failed.emit(f"No se puede mostrar vídeo en este equipo (OpenGL): {exc}")
        finally:
            qt.makeCurrent(screen)
            self._window.endExternalCommands()

    def release(self) -> None:
        """Free GPU objects. Must happen before the mpv core is terminated."""
        if self._context is None:
            return
        if self._offscreen is not None and self._context.makeCurrent(self._offscreen):
            if self._render is not None:
                self._render.free()
            self._fbo = None
            self._context.doneCurrent()
        self._render = self._reader = self._context = self._offscreen = None
