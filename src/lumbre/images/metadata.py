"""Technical information and EXIF for the side panel."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from PIL import Image

from lumbre.core.text import human_size
from lumbre.images import loader  # noqa: F401  (registers the HEIF opener)

_ORIENTATIONS = {
    1: "Normal", 2: "Espejo horizontal", 3: "Girada 180°", 4: "Espejo vertical",
    5: "Espejo y 90° antihorario", 6: "Girada 90° horario", 7: "Espejo y 90° horario",
    8: "Girada 90° antihorario",
}


def _exif(path: Path) -> tuple[dict, dict, dict]:
    try:
        with Image.open(path) as img:
            base = img.getexif()
            return dict(base), dict(base.get_ifd(0x8769)), dict(base.get_ifd(0x8825))
    except Exception:  # EXIF is optional information; never fail because of it
        return {}, {}, {}


def _text(value: object) -> str:
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return str(value).replace("\x00", "").strip()


def _number(value: object) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def parse_date(value: object) -> float | None:
    try:
        return dt.datetime.strptime(_text(value)[:19], "%Y:%m:%d %H:%M:%S").timestamp()
    except (ValueError, OverflowError, OSError):
        return None


def capture_time(path: str | Path) -> float | None:
    base, exif, _ = _exif(Path(path))
    return parse_date(exif.get(36867) or base.get(306))


def _coordinate(values: object, ref: object) -> float | None:
    try:
        degrees, minutes, seconds = (float(v) for v in values)  # type: ignore[union-attr]
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    result = degrees + minutes / 60 + seconds / 3600
    return -result if _text(ref).upper() in ("S", "W") else result


def _stamp(seconds: float) -> str:
    return dt.datetime.fromtimestamp(seconds).strftime("%d/%m/%Y %H:%M")


def describe(path: str | Path, size: tuple[int, int] | None = None) -> list[dict[str, str]]:
    """Return [{label, value}] with only the facts that are actually known."""
    path = Path(path)
    base, exif, gps = _exif(path)
    rows: list[tuple[str, str]] = [
        ("Nombre", path.name), ("Formato", path.suffix.lstrip(".").upper())]
    if size:
        rows.append(("Resolución", f"{size[0]} × {size[1]}"))
    try:
        stat = path.stat()
        rows.append(("Tamaño", human_size(stat.st_size)))
        if hasattr(stat, "st_birthtime"):
            rows.append(("Creado", _stamp(stat.st_birthtime)))
        rows.append(("Modificado", _stamp(stat.st_mtime)))
    except OSError:
        pass
    taken = parse_date(exif.get(36867) or base.get(306))
    if taken:
        rows.append(("Capturado", _stamp(taken)))
    if 0x0112 in base:
        rows.append(("Orientación", _ORIENTATIONS.get(base[0x0112], str(base[0x0112]))))
    for label, value in (("Cámara", base.get(271)), ("Modelo", base.get(272)),
                         ("Objetivo", exif.get(42036))):
        if value and _text(value):
            rows.append((label, _text(value)))
    iso = exif.get(34855)
    if iso:
        rows.append(("ISO", str(iso[0] if isinstance(iso, tuple) else iso)))
    aperture = _number(exif.get(33437))
    if aperture:
        rows.append(("Apertura", f"f/{aperture:.1f}"))
    shutter = _number(exif.get(33434))
    if shutter:
        rows.append(("Obturación",
                     f"1/{round(1 / shutter)} s" if shutter < 1 else f"{shutter:g} s"))
    focal = _number(exif.get(37386))
    if focal:
        rows.append(("Distancia focal", f"{focal:g} mm"))
    lat, lon = _coordinate(gps.get(2), gps.get(1)), _coordinate(gps.get(4), gps.get(3))
    if lat is not None and lon is not None:
        rows.append(("GPS", f"{lat:.6f}, {lon:.6f}"))
    return [{"label": label, "value": value} for label, value in rows]
