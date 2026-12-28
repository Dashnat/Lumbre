"""Image sources for QML that live in memory."""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer

ICONS = Path(__file__).parent / "assets" / "icons"


def to_qimage(img: Image.Image) -> QImage:
    img = img if img.mode == "RGBA" else img.convert("RGBA")
    data = img.tobytes()
    return QImage(data, img.width, img.height, img.width * 4,
                  QImage.Format.Format_RGBA8888).copy()


class IconProvider(QQuickImageProvider):
    """image://icon/<name>/<aarrggbb|rrggbb> renders a Lucide icon in that colour."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, ident: str, size: QSize, requested: QSize) -> QImage:
        name, _, colour = ident.partition("/")
        colour = colour or "ffffff"
        opacity = 1.0
        if len(colour) == 8:  # QML writes translucent colours as AARRGGBB
            opacity, colour = int(colour[:2], 16) / 255, colour[2:]
        side = max(requested.width(), requested.height(), 24)
        image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        try:
            svg = (ICONS / f"{Path(name).name}.svg").read_text(encoding="utf-8")
        except OSError:
            return image
        renderer = QSvgRenderer(QByteArray(svg.replace("currentColor", f"#{colour}").encode()))
        painter = QPainter(image)
        painter.setOpacity(opacity)
        renderer.render(painter)
        painter.end()
        return image


class MemoryProvider(QQuickImageProvider):
    """Serves images that a controller prepared off the GUI thread."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.images: dict[str, QImage] = {}

    def requestImage(self, ident: str, size: QSize, requested: QSize) -> QImage:
        key = ident.split("/")[0]
        image = self.images.get(key)
        if image is None:
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        return image
