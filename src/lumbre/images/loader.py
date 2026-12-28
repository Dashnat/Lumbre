"""Decode any supported still image into an upright sRGB Pillow image."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

from lumbre.core.formats import RAW_EXTENSIONS

register_heif_opener()
# Refuse absurdly large pictures (decompression bombs). Pillow raises at twice this.
Image.MAX_IMAGE_PIXELS = 150_000_000


class ImageError(Exception):
    """A user-presentable reason why a picture cannot be opened."""


def _to_srgb(img: Image.Image) -> Image.Image:
    profile = img.info.get("icc_profile")
    if not profile or img.mode not in ("RGB", "RGBA", "CMYK"):
        return img
    try:
        out_mode = "RGB" if img.mode == "CMYK" else img.mode
        return ImageCms.profileToProfile(
            img, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
            ImageCms.createProfile("sRGB"), outputMode=out_mode)
    except (ImageCms.PyCMSError, OSError, ValueError):
        return img  # a broken profile should not hide the picture


def _to_eight_bits(img: Image.Image) -> Image.Image:
    """Scale by the depth of the format, never by what this picture happens to hold."""
    values = np.asarray(img).astype(np.float64)
    top = float(values.max()) if values.size else 0.0
    if img.mode == "F" and top <= 1.0:
        values *= 255.0
    elif top > 65535:
        values *= 255.0 / top
    elif img.mode.startswith("I;16") or top > 255:
        values /= 257.0
    return Image.fromarray(np.clip(values + 0.5, 0, 255).astype(np.uint8))


def _normalise(img: Image.Image) -> Image.Image:
    img = _to_srgb(img)
    if img.mode in ("RGB", "RGBA"):
        return img
    if img.mode.startswith(("I", "F")):  # 16/32-bit greyscale
        img = _to_eight_bits(img)
    has_alpha = "A" in img.mode or "transparency" in img.info
    return img.convert("RGBA" if has_alpha else "RGB")


def _load_raw(path: Path, max_side: int | None) -> tuple[Image.Image, tuple[int, int]]:
    import rawpy

    try:
        with rawpy.imread(str(path)) as raw:
            sizes = raw.sizes
            size = (sizes.width, sizes.height)
            if sizes.flip in (5, 6):
                size = (size[1], size[0])
            if max_side and max_side <= 2048:
                try:  # the camera's embedded preview is far faster
                    thumb = raw.extract_thumb()
                    if thumb.format == rawpy.ThumbFormat.JPEG:
                        img = ImageOps.exif_transpose(Image.open(io.BytesIO(thumb.data)))
                        if max(img.size) >= max_side:
                            img.thumbnail((max_side, max_side))
                            return _normalise(img), size
                except rawpy.LibRawError:
                    pass
            half = bool(max_side) and max_side <= max(size) // 2
            img = Image.fromarray(raw.postprocess(use_camera_wb=True, half_size=half))
    except rawpy.LibRawError as exc:
        raise ImageError("El archivo RAW está dañado o esta cámara no es compatible.") from exc
    if max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return img, size


def _load_svg(path: Path, max_side: int | None) -> tuple[Image.Image, tuple[int, int]]:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        raise ImageError("El archivo SVG no es válido.")
    size = renderer.defaultSize()
    width, height = max(size.width(), 1), max(size.height(), 1)
    # a saved copy keeps the drawing's own size; small drawings are rendered larger
    target = min(max_side, 4096) if max_side else min(max(width, height, 2048), 8192)
    scale = target / max(width, height)
    canvas = QImage(max(round(width * scale), 1), max(round(height * scale), 1),
                    QImage.Format.Format_RGBA8888)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    renderer.render(painter)
    painter.end()
    img = Image.frombuffer("RGBA", (canvas.width(), canvas.height()), bytes(canvas.constBits()),
                           "raw", "RGBA", canvas.bytesPerLine(), 1)
    return img, (width, height)


def load(path: str | Path, max_side: int | None = None) -> tuple[Image.Image, tuple[int, int]]:
    """Return (image, original size after orientation).

    max_side bounds the returned image; None keeps the full resolution.
    """
    path = Path(path)
    ext = path.suffix.lower()
    try:
        if ext in RAW_EXTENSIONS:
            return _load_raw(path, max_side)
        if ext == ".svg":
            return _load_svg(path, max_side)
        with Image.open(path) as img:
            size = img.size
            if img.getexif().get(0x0112, 1) in (5, 6, 7, 8):
                size = (size[1], size[0])
            if max_side and img.format == "JPEG":
                img.draft("RGB", (max_side, max_side))
            img.load()
            out = ImageOps.exif_transpose(img)
            out = _normalise(out)
            if out is img:
                out = img.copy()
        if max_side:
            out.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        return out, size
    except ImageError:
        raise
    except FileNotFoundError as exc:
        raise ImageError("El archivo ya no existe.") from exc
    except PermissionError as exc:
        raise ImageError("No hay permiso para leer el archivo.") from exc
    except Image.DecompressionBombError as exc:
        raise ImageError("La imagen es demasiado grande para abrirla con seguridad.") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError) as exc:
        raise ImageError("El archivo está dañado o no es una imagen compatible.") from exc
