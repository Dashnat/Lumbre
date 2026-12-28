"""Song tags and the pictures that stand for songs and videos.

Audio tags and embedded covers are read and written with mutagen; covers attached to
video files are extracted by libmpv, which already understands the containers.
"""
from __future__ import annotations

import base64
import contextlib
import io
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path

from PIL import Image

from lumbre.services.fileops import FileOpError

log = logging.getLogger(__name__)
#: Pictures next to the files that stand in when a file carries none of its own.
FOLDER_COVERS = ("cover", "folder", "front", "album", "portada", "caratula")
MAX_COVER_BYTES = 32 * 1024 * 1024
#: Files a chosen cover can be written into.
EMBEDDABLE = (".mp3", ".m4a", ".mp4", ".m4v")
EMBED_SIDE = 1400


def read_audio(path: str | Path) -> tuple[dict, bytes | None]:
    """Return ({title, artist, duration}, embedded cover bytes or None)."""
    import mutagen

    info: dict = {}
    try:
        audio = mutagen.File(str(path))
    except Exception as exc:  # damaged tags must never stop the library
        log.info("unreadable tags in %s: %s", path, exc)
        return info, None
    if audio is None:
        return info, None
    length = getattr(audio.info, "length", 0)
    if length:
        info["duration"] = float(length)
    tags = audio.tags
    for key, names in (("title", ("TIT2", "\xa9nam", "title", "Title")),
                       ("artist", ("TPE1", "\xa9ART", "artist", "Author"))):
        value = _text(tags, names)
        if value:
            info[key] = value[:300]
    try:
        picture = _picture(audio)
    except Exception as exc:
        log.info("unreadable cover in %s: %s", path, exc)
        picture = None
    return info, picture if picture and len(picture) <= MAX_COVER_BYTES else None


def _text(tags, names: tuple[str, ...]) -> str:
    for name in names:
        try:
            value = tags[name] if tags is not None else None
        except (KeyError, ValueError):
            continue
        if value is None:
            continue
        value = getattr(value, "text", value)  # ID3 frames
        if isinstance(value, list):
            value = value[0] if value else ""
        value = str(getattr(value, "value", value)).strip()
        if value:
            return value
    return ""


def _picture(audio) -> bytes | None:
    pictures = getattr(audio, "pictures", None)  # FLAC
    if pictures:
        return bytes(sorted(pictures, key=lambda p: p.type != 3)[0].data)
    tags = audio.tags
    if tags is None:
        return None
    if hasattr(tags, "getall"):  # ID3: MP3, WAV, AIFF
        frames = sorted(tags.getall("APIC"), key=lambda f: f.type != 3)
        return bytes(frames[0].data) if frames else None
    if "covr" in tags and tags["covr"]:  # MP4
        return bytes(tags["covr"][0])
    if "metadata_block_picture" in tags:  # Ogg and Opus
        from mutagen.flac import Picture

        return bytes(Picture(base64.b64decode(tags["metadata_block_picture"][0])).data)
    if "WM/Picture" in tags:  # WMA: type, length, two UTF-16 strings, then the image
        raw = bytes(tags["WM/Picture"][0].value)
        size = int.from_bytes(raw[1:5], "little")
        return raw[-size:] if 0 < size < len(raw) else None
    return None


def folder_cover(path: str | Path) -> Path | None:
    """A cover.jpg (or similar) in the same folder."""
    try:
        with os.scandir(Path(path).parent) as entries:
            found = {}
            for entry in entries:
                stem, ext = os.path.splitext(entry.name.lower())
                if stem in FOLDER_COVERS and ext in (".jpg", ".jpeg", ".png", ".webp"):
                    found.setdefault(stem, Path(entry.path))
    except OSError:
        return None
    return next((found[name] for name in FOLDER_COVERS if name in found), None)


def video_attachment(path: str | Path) -> bytes | None:
    """The cover attached to an MP4 or MKV, if it has one."""
    import mpv

    from lumbre.library.thumbnails import SAFE_MPV_OPTIONS

    options = dict(SAFE_MPV_OPTIONS, cover_art_auto="no", ao="null", aid="no", sid="no",
                   hwdec="no")
    probe = mpv.MPV(vo="null", pause=True, **options)
    try:
        probe.play(str(path))
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and probe.time_pos is None:
            time.sleep(0.02)
        tracks = probe.track_list or []
    finally:
        probe.terminate()
    ids = [t["id"] for t in tracks if t.get("type") == "video" and t.get("albumart")]
    if not ids:
        return None
    with tempfile.TemporaryDirectory(prefix="lumbre-art-") as folder:
        writer = mpv.MPV(vo="image", vo_image_format="png", vo_image_outdir=folder, vid=ids[0],
                         frames=1, **options)
        try:
            writer.play(str(path))
            deadline = time.monotonic() + 5
            time.sleep(0.05)
            while time.monotonic() < deadline and not writer.idle_active:
                time.sleep(0.02)
        finally:
            writer.terminate()
        written = sorted(Path(folder).glob("*.png"))
        return written[0].read_bytes() if written else None


def full_cover(path: str | Path, kind: str) -> Image.Image | None:
    """The file's own picture at full size, to save it apart."""
    data = read_audio(path)[1] if kind == "audio" else video_attachment(path)
    if data:
        with Image.open(io.BytesIO(data)) as img:
            return img.convert("RGB")
    if kind == "audio":
        beside = folder_cover(path)
        if beside:
            with Image.open(beside) as img:
                return img.convert("RGB")
    return None


def can_embed(path: str | Path) -> bool:
    return Path(path).suffix.lower() in EMBEDDABLE


def embed(path: str | Path, picture: Image.Image) -> None:
    """Write the picture into the file itself. Sound and video are not re-encoded.

    A copy is tagged and checked first; only then does it take the original's place,
    so a full disk or an odd file leaves the original as it was.
    """
    source = Path(os.path.realpath(path))
    if not can_embed(source):
        raise FileOpError("Solo se puede guardar la carátula dentro de archivos MP3, M4A y MP4.")
    if not source.is_file():
        raise FileOpError(f"El archivo ya no existe: {source.name}")
    if not os.access(source, os.W_OK):
        raise FileOpError(f"“{source.name}” está protegido contra cambios.")
    small = picture.convert("RGB")
    small.thumbnail((EMBED_SIDE, EMBED_SIDE), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    small.save(buffer, "JPEG", quality=90)
    data = buffer.getvalue()

    temporary = None
    try:
        handle, temporary = tempfile.mkstemp(prefix=".lumbre-", suffix=source.suffix,
                                             dir=source.parent)
        os.close(handle)
        before = source.stat()
        shutil.copyfile(source, temporary)
        length = read_audio(temporary)[0].get("duration", 0.0)
        _write_picture(temporary, data)
        info, written = read_audio(temporary)
        if written != data or abs(info.get("duration", 0.0) - length) > 0.5:
            raise FileOpError(f"No se pudo guardar la carátula en “{source.name}”.")
        with contextlib.suppress(OSError):
            shutil.copymode(source, temporary)
        # Keep its place when sorted by date, yet let thumbnails see that it changed.
        os.utime(temporary, (before.st_atime, before.st_mtime + 2))
        for attempt in range(10):  # something else may be reading it for a moment
            try:
                os.replace(temporary, source)
                return
            except OSError:
                if attempt == 9:
                    raise
                time.sleep(0.3)
    except FileOpError:
        raise
    except Exception as exc:  # mutagen has its own errors for files it cannot handle
        log.warning("could not write the cover into %s: %s", source, exc)
        raise FileOpError(f"No se pudo guardar la carátula en “{source.name}”. "
                          "El archivo no se ha tocado.") from exc
    finally:
        if temporary:
            with contextlib.suppress(OSError):
                os.unlink(temporary)


def _write_picture(path: str, data: bytes) -> None:
    if path.lower().endswith(".mp3"):
        from mutagen.id3 import APIC, ID3, ID3NoHeaderError

        try:
            tags = ID3(path)
            version = 4 if tags.version >= (2, 4, 0) else 3
        except ID3NoHeaderError:
            tags, version = ID3(), 3  # the version Windows understands
        tags.delall("APIC")
        tags.add(APIC(encoding=0, mime="image/jpeg", type=3, desc="", data=data))
        if version == 3:
            tags.update_to_v23()
        tags.save(path, v2_version=version)
    else:
        from mutagen.mp4 import MP4, MP4Cover

        audio = MP4(path)
        if audio.tags is None:
            audio.add_tags()
        audio.tags["covr"] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_JPEG)]
        audio.save()
