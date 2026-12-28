from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QKeySequence
from PySide6.QtQml import QQmlPropertyMap

from lumbre.core.settings import DEFAULT_SHORTCUTS, DEFAULTS, Settings

SHORTCUT_NAMES = {
    "play_pause": "Reproducir o pausar", "seek_forward": "Avanzar", "seek_backward": "Retroceder",
    "volume_up": "Subir volumen", "volume_down": "Bajar volumen", "fullscreen": "Pantalla completa",
    "mute": "Silenciar", "next": "Siguiente archivo", "previous": "Archivo anterior",
    "speed_up": "Más rápido", "speed_down": "Más lento", "speed_reset": "Velocidad normal",
    "subtitles": "Mostrar u ocultar subtítulos", "info": "Panel de información",
    "mini_player": "Minirreproductor", "search": "Buscar", "open_file": "Abrir archivo",
    "zoom_in": "Acercar", "zoom_out": "Alejar", "zoom_fit": "Ajustar a la ventana",
    "rotate": "Girar", "favorite": "Favorito", "slideshow": "Presentación",
}
RESERVED = {"Esc", "Tab", "Return", "Enter"}


class SettingsController(QObject):
    changed = Signal(str)
    shortcutsChanged = Signal()

    def __init__(self, settings: Settings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._values = QQmlPropertyMap(self)
        for key in DEFAULTS:
            self._values.insert(key, settings.get(key))
        # the player and the library also write settings: keep QML in step
        settings.listeners.append(lambda key: self._values.insert(key, settings.get(key)))

    def _get_values(self) -> QObject:
        return self._values

    values = Property(QObject, _get_values, constant=True)

    @Slot(str, "QVariant")
    def set(self, key: str, value: object) -> None:
        if key not in DEFAULTS:
            return
        if hasattr(value, "toVariant"):
            value = value.toVariant()
        try:
            self.settings.set(key, value)
        except (TypeError, ValueError):
            return
        if key == "shortcuts":
            self.shortcutsChanged.emit()
        self.changed.emit(key)

    @Slot(str)
    def reset(self, key: str) -> None:
        if key in DEFAULTS:
            default = DEFAULTS[key]
            self.set(key, list(default) if isinstance(default, list) else default)

    def _get_shortcuts(self) -> list:
        current = self.settings.get("shortcuts")
        return [{"action": a, "name": SHORTCUT_NAMES[a], "keys": current[a]}
                for a in DEFAULT_SHORTCUTS]

    shortcutList = Property("QVariantList", _get_shortcuts, notify=shortcutsChanged)

    @Slot(int, int, str, result=str)
    def keySequence(self, key: int, modifiers: int, text: str) -> str:
        """Portable name for a key press captured in the settings page."""
        from PySide6.QtCore import Qt

        if key in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Meta):
            return ""
        mods = modifiers & ~int(Qt.KeyboardModifier.KeypadModifier.value)
        if text and text.isprintable() and not text.isspace() and not text.isalnum():
            mods &= ~int(Qt.KeyboardModifier.ShiftModifier.value)  # "+" already implies it
        return QKeySequence(key | mods).toString()

    @Slot(str, str, result=str)
    def setShortcut(self, action: str, keys: str) -> str:
        """Assign keys. Returns an explanation when the assignment is refused."""
        current = self.settings.get("shortcuts")
        if action not in current or not keys:
            return "Combinación no válida."
        if keys in RESERVED:
            return f"{keys} está reservada."
        for other, value in current.items():
            if other != action and value == keys:
                return f"{keys} ya se usa en “{SHORTCUT_NAMES[other]}”."
        current[action] = keys
        self.set("shortcuts", current)
        return ""

    @Slot()
    def resetShortcuts(self) -> None:
        self.set("shortcuts", dict(DEFAULT_SHORTCUTS))
