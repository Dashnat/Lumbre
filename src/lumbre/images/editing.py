"""Non-destructive picture edits: an immutable recipe applied on demand."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from lumbre.images import loader

FILTERS = ("none", "sepia", "vivid", "fade", "noir")


@dataclass(frozen=True)
class EditParams:
    # tone and colour, -1..1 with 0 meaning untouched
    exposure: float = 0.0
    brightness: float = 0.0
    contrast: float = 0.0
    highlights: float = 0.0
    shadows: float = 0.0
    saturation: float = 0.0
    temperature: float = 0.0
    sharpness: float = 0.0  # 0..1
    grayscale: bool = False
    filter: str = "none"
    # geometry, applied in this order
    rotation: int = 0  # clockwise quarter turns, 0..3
    flip_h: bool = False
    flip_v: bool = False
    angle: float = 0.0  # free rotation in degrees, clockwise
    crop: tuple[float, float, float, float] | None = None  # x, y, w, h in 0..1

    @property
    def is_identity(self) -> bool:
        return self == EditParams()


def clamp_crop(x: float, y: float, w: float, h: float) -> tuple[float, float, float, float]:
    x, y = min(max(x, 0.0), 0.99), min(max(y, 0.0), 0.99)
    return x, y, min(max(w, 0.01), 1.0 - x), min(max(h, 0.01), 1.0 - y)


class EditHistory:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._stack = [EditParams()]
        self._index = 0

    @property
    def current(self) -> EditParams:
        return self._stack[self._index]

    @property
    def can_undo(self) -> bool:
        return self._index > 0

    @property
    def can_redo(self) -> bool:
        return self._index < len(self._stack) - 1

    def push(self, **changes: object) -> EditParams:
        new = replace(self.current, **changes)
        if new != self.current:
            del self._stack[self._index + 1:]
            self._stack.append(new)
            self._index += 1
        return new

    def undo(self) -> EditParams:
        self._index = max(self._index - 1, 0)
        return self.current

    def redo(self) -> EditParams:
        self._index = min(self._index + 1, len(self._stack) - 1)
        return self.current

    def as_dict(self) -> dict:
        return asdict(self.current)


def rotated(p: EditParams, turns: int) -> dict:
    """Changes that turn the picture *as it is shown* by quarter turns clockwise."""
    flip_h, flip_v, crop = p.flip_h, p.flip_v, p.crop
    for _ in range(turns % 4):
        flip_h, flip_v = flip_v, flip_h  # turning comes before flipping
        if crop:
            x, y, w, h = crop
            crop = (1 - y - h, x, h, w)
    return dict(rotation=(p.rotation + turns) % 4, flip_h=flip_h, flip_v=flip_v, crop=crop)


def flipped(p: EditParams, axis: str) -> dict:
    """Changes that mirror the picture as it is shown; "h" or "v"."""
    crop = p.crop
    if crop:
        x, y, w, h = crop
        crop = (1 - x - w, y, w, h) if axis == "h" else (x, 1 - y - h, w, h)
    changes = {"flip_h": not p.flip_h} if axis == "h" else {"flip_v": not p.flip_v}
    return {**changes, "angle": -p.angle or 0.0, "crop": crop}


def _geometry(img: Image.Image, p: EditParams) -> Image.Image:
    turns = {1: Image.Transpose.ROTATE_270, 2: Image.Transpose.ROTATE_180,
             3: Image.Transpose.ROTATE_90}
    if p.rotation % 4:
        img = img.transpose(turns[p.rotation % 4])
    if p.flip_h:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if p.flip_v:
        img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    if p.angle:
        img = img.rotate(-p.angle, Image.Resampling.BICUBIC, expand=True)
    if p.crop:
        x, y, w, h = p.crop
        left, top = round(x * img.width), round(y * img.height)
        img = img.crop((left, top, max(left + 1, round((x + w) * img.width)),
                        max(top + 1, round((y + h) * img.height))))
    return img


def _tone_lut(p: EditParams) -> np.ndarray:
    v = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    v = v * 2.0 ** (p.exposure * 1.5)
    v = v + p.brightness * 0.35
    v = (v - 0.5) * (1.0 + p.contrast * (1.0 if p.contrast > 0 else 0.8)) + 0.5
    v = np.clip(v, 0.0, 1.0)
    v = v + p.shadows * 0.45 * (1.0 - v) ** 2 * np.clip(v * 4.0, 0.0, 1.0)
    v = v + p.highlights * 0.45 * v ** 2 * np.clip((1.0 - v) * 4.0, 0.0, 1.0)
    return np.clip(v * 255.0 + 0.5, 0, 255).astype(np.uint8)


_LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def _colour(rgb: np.ndarray, p: EditParams) -> np.ndarray:
    """Colour operations on an (h, w, 3) uint8 array, in strips to bound memory."""
    out = np.empty_like(rgb)
    for top in range(0, rgb.shape[0], 512):
        c = rgb[top:top + 512].astype(np.float32)
        if p.temperature:
            c *= np.array([1 + 0.22 * p.temperature, 1, 1 - 0.22 * p.temperature],
                          dtype=np.float32)
        saturation = 1.0 + p.saturation + (0.35 if p.filter == "vivid" else 0.0)
        if p.grayscale or p.filter in ("noir", "sepia"):
            saturation = 0.0
        if saturation != 1.0:
            grey = (c @ _LUMA)[..., None]
            c = grey + (c - grey) * saturation
        if p.filter == "sepia":
            c *= np.array([1.12, 0.96, 0.74], dtype=np.float32)
        elif p.filter == "noir":
            c = (c - 128.0) * 1.35 + 122.0
        elif p.filter == "fade":
            c = c * 0.82 + 34.0
        out[top:top + 512] = np.clip(c, 0, 255)
    return out


def apply(img: Image.Image, p: EditParams) -> Image.Image:
    img = _geometry(img, p)
    if p.is_identity:
        return img
    alpha = img.getchannel("A") if img.mode == "RGBA" else None
    rgb = np.asarray(img.convert("RGB"))
    if any((p.exposure, p.brightness, p.contrast, p.highlights, p.shadows)):
        rgb = _tone_lut(p)[rgb]
    if p.temperature or p.saturation or p.grayscale or p.filter != "none":
        rgb = _colour(rgb, p)
    result = Image.fromarray(np.ascontiguousarray(rgb))
    if p.sharpness > 0:
        result = result.filter(ImageFilter.UnsharpMask(
            radius=max(1.0, max(result.size) / 1600), percent=int(p.sharpness * 250), threshold=2))
    if alpha is not None:
        result.putalpha(alpha)
    elif img.mode == "RGBA":
        result = result.convert("RGBA")
    return result


SAVE_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP",
                ".tif": "TIFF", ".tiff": "TIFF"}


def suggested_copy(source: str | Path) -> Path:
    """A free file name next to the original, never the original itself."""
    source = Path(source)
    ext = source.suffix if source.suffix.lower() in SAVE_FORMATS else ".jpg"
    candidate = source.with_name(f"{source.stem}_editada{ext}")
    number = 2
    while candidate.exists():
        candidate = source.with_name(f"{source.stem}_editada_{number}{ext}")
        number += 1
    return candidate


# Tags that describe the photograph. TIFF and RAW files also keep the layout of
# their own pixels in EXIF; copying that into another file corrupts it.
_DESCRIPTIVE_TAGS = (270, 271, 272, 282, 283, 296, 305, 306, 315, 33432)
_EXIF_IFD, _GPS_IFD = 0x8769, 0x8825
_UNPORTABLE = (0x927C, 0xA005)  # maker note and interoperability pointer


def _metadata_for_copy(source: Path, size: tuple[int, int]) -> bytes | None:
    try:
        with Image.open(source) as original:
            old = original.getexif()
            new = Image.Exif()
            for tag in _DESCRIPTIVE_TAGS:
                if tag in old:
                    new[tag] = old[tag]
            for pointer in (_EXIF_IFD, _GPS_IFD):
                values = {k: v for k, v in old.get_ifd(pointer).items() if k not in _UNPORTABLE}
                if values:
                    if pointer == _EXIF_IFD:
                        values[0xA002], values[0xA003] = size
                    new.get_ifd(pointer).update(values)
                    new[pointer] = new.get_ifd(pointer)
            if not len(new):
                return None
            new[0x0112] = 1  # pixels are already upright
            data = new.tobytes()
            return data if len(data) < 65_000 else None  # the JPEG limit
    except Exception:
        return None  # formats without EXIF (RAW, SVG) simply copy none


def save_copy(source: str | Path, params: EditParams, destination: str | Path) -> Path:
    """Render at full resolution into a new file. Existing files are never replaced."""
    source, destination = Path(source), Path(destination)
    fmt = SAVE_FORMATS.get(destination.suffix.lower())
    if not fmt:
        raise ValueError("Guarda la copia como JPG, PNG, WebP o TIFF.")
    if destination.exists():
        raise ValueError("Ya existe un archivo con ese nombre. Elige otro.")
    img, _ = loader.load(source)
    result = apply(img, params)
    options: dict = {}
    if fmt in ("JPEG", "WEBP"):
        options["quality"] = 94
    if fmt == "JPEG" and result.mode == "RGBA":
        flat = Image.new("RGB", result.size, "white")
        flat.paste(result, mask=result.getchannel("A"))
        result = flat
    exif = _metadata_for_copy(source, result.size)
    if exif:
        options["exif"] = exif
    # "xb" guarantees we do not clobber a file created in the meantime.
    with open(destination, "xb") as handle:
        try:
            result.save(handle, fmt, **options)
        except Exception:
            handle.close()
            destination.unlink(missing_ok=True)
            raise
    return destination
