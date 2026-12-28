"""Which files Lumbre treats as video, audio or image.

The lists only contain formats that the bundled engines can open; playback of a
particular codec is still confirmed by the engine when the file is loaded.
"""
from __future__ import annotations

from pathlib import Path

VIDEO_EXTENSIONS = frozenset(
    ".mp4 .m4v .mkv .avi .mov .webm .mpg .mpeg .ts .mts .m2ts .flv .wmv .ogv .3gp".split()
)
AUDIO_EXTENSIONS = frozenset(
    ".mp3 .m4a .aac .flac .ogg .opus .wav .wma .aiff .aif".split()
)
RAW_EXTENSIONS = frozenset(".dng .cr2 .cr3 .nef .arw .orf .rw2 .raf .pef .srw".split())
HEIF_EXTENSIONS = frozenset(".heic .heif .avif".split())
IMAGE_EXTENSIONS = frozenset(
    ".jpg .jpeg .png .webp .gif .bmp .tif .tiff .ico .svg".split()
) | RAW_EXTENSIONS | HEIF_EXTENSIONS
SUBTITLE_EXTENSIONS = frozenset(".srt .ass .ssa .vtt".split())


#: What the player can play, as opposed to what the viewer shows.
PLAYABLE = ("video", "audio")


def kind_of(path: str | Path) -> str | None:
    """Return "video", "audio", "image" or None for an unsupported file."""
    ext = Path(path).suffix.lower()
    if ext in VIDEO_EXTENSIONS:
        return "video"
    if ext in AUDIO_EXTENSIONS:
        return "audio"
    if ext in IMAGE_EXTENSIONS:
        return "image"
    return None
