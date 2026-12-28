"""Typed user preferences stored in the database."""
from __future__ import annotations

import json
from typing import Any

from lumbre.db.database import Database

DEFAULT_SHORTCUTS: dict[str, str] = {
    "play_pause": "Space",
    "seek_forward": "Right",
    "seek_backward": "Left",
    "volume_up": "Up",
    "volume_down": "Down",
    "fullscreen": "F",
    "mute": "M",
    "next": "N",
    "previous": "P",
    "speed_up": "]",
    "speed_down": "[",
    "speed_reset": "Backspace",
    "subtitles": "V",
    "info": "I",
    "mini_player": "Ctrl+M",
    "search": "Ctrl+F",
    "open_file": "Ctrl+O",
    "zoom_in": "+",
    "zoom_out": "-",
    "zoom_fit": "0",
    "rotate": "R",
    "favorite": "D",
    "slideshow": "S",
}

DEFAULTS: dict[str, Any] = {
    "theme": "system",  # system | dark | light
    "style": "cine",  # cine | carbon | noche: colours of the background and corners
    "accent": "amber",  # amber | mint | sky | lavender | rose | lime
    "animations": True,
    "ambient": "none",  # none | aurora | synthwave | jade | nebula | solaris: the scene behind the app
    "music_look": "classic",  # classic | phone: the screen of a song
    "home_order": [],  # block ids in the order chosen; the ones missing go last
    "home_hidden": [],
    "nav_order": [],  # the same, for the side bar
    "nav_hidden": [],
    "ui_scale": 1.0,
    "volume": 80.0,
    "muted": False,
    "resume": True,
    "autoplay_next": True,  # replaced by end_action; read once to carry the choice over
    "end_action": "play",  # play | next_paused | stop
    "repeat": "off",  # off | one | all
    "keep_playing_on_back": False,  # otherwise leaving a video pauses it
    "back_notice_seen": False,
    "seek_step": 10,
    "hwdec": "auto-safe",  # auto-safe | no
    "scaler": "bilinear",  # bilinear | spline36 | ewa_lanczossharp
    "audio_channels": "auto-safe",  # auto-safe | stereo
    "audio_device": "auto",
    "normalize_all": False,  # for files that have no choice of their own
    "eq_shared_audio": False,  # one equalizer for all music, instead of one per file
    "eq_shared_video": False,  # the same, for videos
    "eq_audio": [0.0] * 10,
    "eq_video": [0.0] * 10,
    "audio_language": "",
    "subtitle_language": "spa,es",
    "sub_scale": 1.0,
    "sub_color": "#FFFFFF",
    "sub_font": "",
    "sub_position": 100,
    "sub_background": 0,  # 0-100 % opacity
    "sub_outline": 3.0,
    "thumbnail_size": 200,
    "thumbnail_background": True,
    "watch_folders": True,
    "slideshow_interval": 4,
    "slideshow_shuffle": False,
    "slideshow_loop": True,
    "slideshow_fill": False,
    "slideshow_transition": "fade",  # fade | none
    "slideshow_fullscreen": False,
    "sort_videos": "name",
    "sort_images": "date",
    "sort_music": "name",
    "sort_desc_videos": False,
    "sort_desc_images": True,
    "sort_desc_music": False,
    "view_videos": "large",  # large | small | image | text
    "view_images": "image",
    "view_music": "large",
    "view_other": "large",
    "view_lists": "large",
    "group_videos": True,  # show folders first
    "group_images": True,
    "group_music": False,
    "tile_large": 240,
    "tile_small": 140,
    "tile_image": 190,
    "window": [1280, 800],
    "check_updates": True,  # ask the downloads page for a newer version on opening
    "shortcuts": DEFAULT_SHORTCUTS,
}


class Settings:
    def __init__(self, db: Database) -> None:
        self._db = db
        self._cache: dict[str, Any] = {}
        self.listeners: list = []  # called with the key after every change
        for key, raw in db.all_settings().items():
            if key in DEFAULTS:
                try:
                    self._cache[key] = self._coerce(key, json.loads(raw))
                except (ValueError, TypeError):
                    continue  # a damaged value falls back to its default
        if "end_action" not in self._cache and self._cache.get("autoplay_next") is False:
            self._cache["end_action"] = "stop"

    @staticmethod
    def _coerce(key: str, value: Any) -> Any:
        default = DEFAULTS[key]
        if isinstance(default, bool):
            if not isinstance(value, bool):
                raise TypeError(key)
            return value
        if isinstance(default, (int, float)):
            return type(default)(value)
        if not isinstance(value, type(default)):
            raise TypeError(key)
        return value

    def get(self, key: str) -> Any:
        value = self._cache.get(key, DEFAULTS[key])
        if key == "shortcuts":
            return {**DEFAULT_SHORTCUTS, **value}
        return list(value) if isinstance(value, list) else value

    def set(self, key: str, value: Any) -> None:
        value = self._coerce(key, value)
        self._cache[key] = value
        self._db.set_setting(key, json.dumps(value))
        for listener in self.listeners:
            listener(key)

    def reset(self, key: str) -> None:
        self.set(key, DEFAULTS[key])
