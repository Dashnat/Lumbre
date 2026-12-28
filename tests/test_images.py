import struct

import numpy as np
import pytest
from PIL import Image

from lumbre.images import editing, loader, metadata

FORMATS = ["photo.jpg", "still.png", "still.webp", "still.bmp", "still.tiff", "still.gif",
           "still.heic", "still.avif", "still.ico", "vector.svg"]


@pytest.mark.parametrize("name", FORMATS)
def test_every_declared_format_opens(media, qapp, name):
    img, size = loader.load(media / name, 256)
    assert max(img.size) <= 256 and img.mode in ("RGB", "RGBA") and min(size) > 0


@pytest.mark.parametrize("name", ["broken.jpg", "missing.png"])
def test_broken_files_raise_a_readable_error(media, name):
    with pytest.raises(loader.ImageError):
        loader.load(media / name)


def test_metadata(media):
    rows = {r["label"]: r["value"] for r in metadata.describe(media / "photo.jpg", (600, 800))}
    assert rows["Cámara"] == "Canon" and rows["Modelo"] == "EOS Prueba"
    assert rows["ISO"] == "200" and rows["Apertura"] == "f/2.8"
    assert rows["Obturación"] == "1/250 s" and rows["Distancia focal"] == "50 mm"
    assert rows["Capturado"].startswith("17/05/2024")
    assert metadata.describe(media / "broken.jpg")  # never raises


def test_edits_are_non_destructive_and_undoable(media, tmp_path):
    source = media / "photo.jpg"
    original = source.read_bytes()
    history = editing.EditHistory()
    history.push(rotation=1)
    history.push(grayscale=True)
    assert history.can_undo and not history.can_redo
    history.undo()
    assert not history.current.grayscale and history.current.rotation == 1
    history.redo()

    target = editing.suggested_copy(source)
    target = tmp_path / target.name
    editing.save_copy(source, history.current, target)
    assert source.read_bytes() == original
    with Image.open(target) as saved:
        assert saved.size == (800, 600)  # 600x800 turned a quarter
        r, g, b = saved.getpixel((10, 10))
        assert abs(r - g) < 4 and abs(g - b) < 4
        assert saved.getexif()[0x0112] == 1 and saved.getexif()[271] == "Canon"
    with pytest.raises(ValueError):
        editing.save_copy(source, history.current, target)
    with pytest.raises(ValueError):
        editing.save_copy(source, history.current, source)


def test_each_adjustment_changes_pixels():
    img = Image.linear_gradient("L").resize((64, 64))
    img = Image.blend(img, img.rotate(90), 0.3)  # asymmetric on both axes
    img = Image.merge("RGB", (img, img.point(lambda v: v // 2), img.point(lambda v: 255 - v)))
    for change in ({"exposure": .5}, {"brightness": .4}, {"contrast": .5}, {"highlights": -.8},
                   {"shadows": .8}, {"saturation": -.5}, {"temperature": .7}, {"sharpness": 1},
                   {"grayscale": True}, {"filter": "sepia"}, {"filter": "vivid"},
                   {"filter": "fade"}, {"filter": "noir"}, {"flip_h": True}, {"flip_v": True},
                   {"angle": 15}, {"crop": (0.1, 0.1, 0.5, 0.5)}):
        source = img if "sharpness" not in change else Image.effect_noise((64, 64), 60).convert("RGB")
        result = editing.apply(source, editing.EditParams(**change))
        assert result.tobytes() != source.tobytes(), change
    assert editing.apply(img, editing.EditParams()).tobytes() == img.tobytes()


def write_dng(path, width=256, height=192):
    """A minimal but valid camera RAW: a Bayer mosaic of a reddish flat colour."""
    mosaic = np.empty((height, width), "<u2")
    mosaic[0::2, 0::2] = 40000  # red
    mosaic[0::2, 1::2] = mosaic[1::2, 0::2] = 20000  # green
    mosaic[1::2, 1::2] = 10000  # blue
    data = mosaic.tobytes()
    xyz_to_srgb = (32405, -15371, -4985, -9693, 18760, 416, 556, -2040, 10572)
    matrix = struct.pack("<18i", *(v for n in xyz_to_srgb for v in (n, 10000)))
    short = lambda *v: (3, len(v), struct.pack(f"<{len(v)}H", *v))  # noqa: E731
    long = lambda v: (4, 1, struct.pack("<I", v))  # noqa: E731
    byte = lambda *v: (1, len(v), bytes(v))  # noqa: E731
    text = lambda s: (2, len(s) + 1, s.encode() + b"\0")  # noqa: E731
    tags = {254: long(0), 256: long(width), 257: long(height), 258: short(16), 259: short(1),
            262: short(32803), 271: text("Lumbre"), 272: text("Prueba"), 273: long(0),
            277: short(1), 278: long(height), 279: long(len(data)), 33421: short(2, 2),
            33422: byte(0, 1, 1, 2), 50706: byte(1, 4, 0, 0), 50708: text("Lumbre Prueba"),
            50721: (10, 9, matrix), 50728: (5, 3, struct.pack("<6I", 1, 1, 1, 1, 1, 1)),
            50778: short(21)}
    extra_at = 8 + 2 + 12 * len(tags) + 4
    extra_size = sum(len(v[2]) + len(v[2]) % 2 for v in tags.values() if len(v[2]) > 4)
    tags[273] = long(extra_at + extra_size)
    entries, extra = b"", b""
    for tag, (kind, count, value) in sorted(tags.items()):
        if len(value) > 4:
            entries += struct.pack("<HHII", tag, kind, count, extra_at + len(extra))
            extra += value + b"\0" * (len(value) % 2)
        else:
            entries += struct.pack("<HHI", tag, kind, count) + value.ljust(4, b"\0")
    path.write_bytes(b"II*\0" + struct.pack("<IH", 8, len(tags)) + entries + b"\0\0\0\0"
                     + extra + data)


def test_camera_raw_opens_and_saves_as_a_copy(tmp_path):
    source = tmp_path / "foto.dng"
    write_dng(source)
    before = source.read_bytes()
    img, size = loader.load(source)
    assert size == img.size == (256, 192)
    red, green, blue = img.getpixel((100, 100))
    assert red > green > blue
    assert max(loader.load(source, 64)[0].size) == 64
    target = editing.suggested_copy(source)
    assert target.name == "foto_editada.jpg"
    editing.save_copy(source, editing.EditParams(rotation=1), target)
    with Image.open(target) as copy:
        assert copy.size == (192, 256)
    assert source.read_bytes() == before
