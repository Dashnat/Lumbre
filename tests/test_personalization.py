"""Styles, accents, what is shown where, the phone look of a song, undo and forgiving search."""
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import HAS_DISPLAY
from lumbre.core.text import resembling
from test_app import COLOURS, SECTIONS, Driver, folder, originals, ui  # noqa: F401 (fixtures)

gui = pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display (xvfb-run)")


def test_the_search_forgives_a_slip_but_not_a_different_number():
    names = ["vacaciones playa 2024.mp4", "cumpleanos de ana.jpg", "manual_de_seguridad.mp4"]
    assert resembling("vacasiones", names) == [0]      # one wrong letter
    assert resembling("Cumpleaños anna", names) == [1]  # accents, and a letter too many
    assert resembling("segurdiad manual", names) == [2]  # two letters swapped, any order
    assert resembling("2023", names) == []
    assert resembling("pla", names) == [0]               # short words: only as written
    assert resembling("plz", names) == []
    assert resembling("", names) == []


def _luminance(colour) -> float:
    def channel(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return (0.2126 * channel(colour.redF()) + 0.7152 * channel(colour.greenF())
            + 0.0722 * channel(colour.blueF()))


def _contrast(a, b) -> float:
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


@gui
def test_every_style_and_accent_can_be_read(qapp):
    """WCAG 4.5:1 for every text colour on every background it is written on."""
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent, QQmlEngine

    import lumbre

    theme_dir = Path(lumbre.__file__).parent / "ui" / "qml" / "theme"
    engine = QQmlEngine()
    component = QQmlComponent(engine)
    component.setData(b'import QtQuick\nimport "."\nQtObject { property var theme: Theme }',
                      QUrl.fromLocalFile(str(theme_dir / "probe.qml")))
    probe = component.create()
    assert probe is not None, component.errorString()
    theme = probe.property("theme")
    styles = theme.property("styles").toVariant()
    accents = theme.property("accents").toVariant()
    assert len(styles) >= 3 and len(accents) >= 6

    weak = []
    for style in styles:
        for accent in accents:
            for mode in ("dark", "light"):
                for key, value in (("style", style), ("accentName", accent), ("mode", mode)):
                    theme.setProperty(key, value)
                tone = theme.property
                pairs = [(ink, ground) for ink in ("text", "muted", "accent")
                         for ground in ("bg", "side", "surface")]
                pairs += [("text", "raised"), ("muted", "raised"), ("accentInk", "accentFill"),
                          ("accentInk", "accentHover"), ("accentInk", "accentPress"),
                          ("danger", "bg"), ("danger", "surface")]
                weak += [f"{style}/{accent}/{mode}: {ink} on {ground} = "
                         f"{_contrast(tone(ink), tone(ground)):.2f}"
                         for ink, ground in pairs if _contrast(tone(ink), tone(ground)) < 4.5]
    assert weak == []


@gui
def test_every_screen_in_every_style_without_warnings(ui):
    c, prefs = ui.app.controller, ui.app.settings_ui
    for style, accent in (("carbon", "mint"), ("noche", "lavender"), ("cine", "lime")):
        prefs.set("style", style)
        prefs.set("accent", accent)
        for theme in ("light", "dark"):
            prefs.set("theme", theme)
            for section in SECTIONS:
                c.navigate(section, "")
                ui.wait(100)
    assert ui.app.warnings == []


@gui
def test_hidden_and_reordered_entries_leave_the_menu_and_the_home_page(ui):
    prefs = ui.app.settings_ui
    assert ui.until(lambda: ui.find(text="Historial") is not None)
    prefs.set("nav_hidden", ["history"])
    ui.wait(200)
    assert ui.find(text="Historial") is None
    prefs.set("nav_order", ["music", "videos"])
    ui.wait(200)

    def height_of(text):
        from PySide6.QtCore import QPointF

        return ui.find(text=text).mapToScene(QPointF(0, 0)).y()

    assert height_of("Música") < height_of("Vídeos") < height_of("Imágenes")

    ui.app.controller.navigate("home")
    ui.wait(300)
    assert height_of("Vídeos recientes") < height_of("Fotos recientes")
    prefs.set("home_order", ["images", "videos"])
    ui.wait(300)
    assert height_of("Fotos recientes") < height_of("Vídeos recientes")
    prefs.set("home_hidden", ["images"])
    ui.wait(200)
    assert ui.find(text="Fotos recientes") is None
    prefs.reset("home_hidden")
    ui.wait(200)
    assert ui.find(text="Fotos recientes") is not None


@gui
def test_removing_from_a_list_can_be_undone(ui):
    library = ui.app.library
    paths = [str(ui.folder / name) for name in ("azul.mp4", "rojo.mkv", "verde.webm")]
    number = library.createPlaylist("Prueba", paths)
    ui.app.controller.navigate("playlists", str(number))
    ui.wait(300)
    library.removeFromPlaylist(number, 1)
    assert library.db.playlist_paths(number) == [paths[0], paths[2]]
    ui.wait(400)
    ui.click_text("Deshacer")
    assert ui.until(lambda: library.db.playlist_paths(number) == paths)
    library.removePathsFromPlaylist(number, [paths[0], paths[2]])
    library.undoRemove()
    assert library.db.playlist_paths(number) == paths
    library.undoRemove()  # once only
    assert library.db.playlist_paths(number) == paths


@gui
def test_search_offers_what_looks_alike_when_nothing_matches(ui):
    library = ui.app.library
    ui.app.controller.navigate("search")
    library.setFilter("text", "vrede")
    ui.wait(200)
    assert [r["name"] for r in library.grid.rows()] == ["verde.webm"]
    assert library.view["similar"] is True
    library.setFilter("text", "verde")
    ui.wait(200)
    assert library.view["similar"] is False


@gui
def test_back_returns_to_the_same_place(ui):
    from PIL import Image

    for i in range(80):
        Image.new("RGB", (60, 40), (i * 3, 80, 90)).save(ui.folder / f"n{i:02}.jpg")
    ui.app.library.rescan()
    assert ui.until(lambda: not ui.app.library.scanning)
    c = ui.app.controller
    c.navigate("images")
    ui.wait(400)
    grid = ui.with_property("cellWidth")
    grid.setProperty("contentY", grid.property("originY") + 600)
    ui.wait(200)
    c.navigate("settings")
    ui.wait(300)
    c.back()
    ui.wait(500)
    grid = ui.with_property("cellWidth")
    assert abs(grid.property("contentY") - grid.property("originY") - 600) < 2
    c.navigate("videos")  # going forward starts at the top
    ui.wait(200)
    c.navigate("images")
    ui.wait(400)
    grid = ui.with_property("cellWidth")
    assert grid.property("contentY") == grid.property("originY")


@gui
def test_a_song_in_the_phone_look_keeps_every_control(ui):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is needed to generate a song")
    song = ui.folder / "tono.mp3"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=20", str(song)], check=True)
    ui.app.settings_ui.set("music_look", "phone")
    ui.app.library.rescan()
    assert ui.until(lambda: not ui.app.library.scanning)
    ui.app.controller.openFiles([str(song)])
    assert ui.until(lambda: ui.player.value("duration") > 0 and ui.player.value("kind") == "audio")
    ui.wait(500)
    for tip in ("Aleatorio", "Cola de reproducción", "Audio", "Detener", "Minirreproductor"):
        assert ui.find(tip=tip) is not None, tip

    ui.click(ui.find(tip="Cola de reproducción"))
    panel = ui.with_property("panelTab")
    assert panel.property("panelOpen") and panel.property("panelTab") == "queue"
    ui.click(ui.find(tip="Cola de reproducción"))
    speed = f"{ui.player.value('speed'):g}x"
    ui.click_text(speed)
    ui.click_text("1.5x")
    assert ui.until(lambda: abs(ui.player.value("speed") - 1.5) < 0.01)
    ui.window.setProperty("width", 780)
    ui.window.setProperty("height", 540)
    ui.wait(400)
    ui.app.settings_ui.set("music_look", "classic")
    ui.wait(300)
    assert ui.app.warnings == []


def test_only_the_offer_to_undo_waits_for_the_pointer(ui):
    """A message resting under the mouse must not stay over the mini player for ever."""
    from PySide6.QtCore import QPointF
    from PySide6.QtTest import QTest

    toast = next(i for i in ui.items() if i.metaObject().indexOfProperty("undo") >= 0
                 and i.metaObject().indexOfProperty("error") >= 0)

    def point_at_it():
        ui.wait(400)
        QTest.mouseMove(ui.window, toast.mapToScene(QPointF(20, toast.height() / 2)).toPoint())

    ui.app.controller.toast.emit("Hola.", False)
    point_at_it()
    assert ui.until(lambda: toast.property("opacity") == 0, 6)

    ui.app.library.removedFromList.emit("Quitado.")
    point_at_it()
    ui.wait(7600)  # longer than it lasts when nobody points at it
    assert toast.property("opacity") == 1


@gui
def test_a_tile_grows_into_the_player_and_shrinks_back(ui):
    c = ui.app.controller
    ui.app.settings.set("back_notice_seen", True)
    flight = next(i for i in ui.items() if i.metaObject().indexOfProperty("opening") >= 0)
    c.navigate("videos")

    def tile():
        assert ui.until(lambda: ui.find(name="azul.mp4") is not None, 5)
        ui.wait(500)  # the section finishes sliding in
        return ui.find(name="azul.mp4")

    ui.click(tile())
    assert flight.isVisible()
    assert ui.until(lambda: c.property("page") == "player", 4)
    assert ui.until(lambda: not flight.isVisible(), 4)
    assert ui.until(lambda: ui.shows(COLOURS["azul.mp4"]), 6)

    c.back()
    assert flight.isVisible()  # the picture on its way to the bar
    assert ui.until(lambda: not flight.isVisible(), 4)
    assert c.property("page") == "videos"

    ui.app.settings_ui.set("animations", False)
    ui.click(tile())
    assert not flight.isVisible()
    assert ui.until(lambda: c.property("page") == "player", 4)


@gui
def test_the_name_leads_home(ui):
    ui.app.controller.navigate("settings")
    ui.wait(400)
    ui.click(ui.find(named=True))
    assert ui.app.controller.property("page") == "home"


SONG_LOOKS = ("vinyl", "case", "bubble", "candy", "pocket", "paper", "moon", "cover")


@gui
def test_every_song_theme_keeps_every_control(ui):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is needed to generate a song")
    song = ui.folder / "tono.mp3"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=20", str(song)], check=True)
    ui.app.library.rescan()
    assert ui.until(lambda: not ui.app.library.scanning)
    ui.app.controller.openFiles([str(song)])
    assert ui.until(lambda: ui.player.value("duration") > 0 and ui.player.value("kind") == "audio")
    for look in SONG_LOOKS:
        ui.app.settings_ui.set("music_look", look)
        ui.wait(350)
        for tip in ("Aleatorio", "Anterior", "Siguiente", "Audio", "Cola de reproducción", "Detener",
                    "Minirreproductor", "Pantalla completa", "Favorito"):
            assert ui.find(tip=tip) is not None, (look, tip)
        was = ui.player.value("paused")
        ui.click(ui.find(tip="Reproducir" if was else "Pausar"))
        assert ui.until(lambda: ui.player.value("paused") != was), look
    ui.window.setProperty("width", 780)
    ui.window.setProperty("height", 540)
    ui.wait(400)
    ui.click(ui.find(tip="Cola de reproducción"))  # still on screen when the window is small
    panel = ui.with_property("panelTab")
    assert panel.property("panelOpen") and panel.property("panelTab") == "queue"
    assert ui.app.warnings == []


@gui
def test_a_theme_is_chosen_from_its_preview(ui):
    settings = ui.app.settings
    ui.app.controller.navigate("themes")
    ui.wait(600)

    def card(name):
        return next(i for i in ui.items() if i.metaObject().indexOfProperty("artHeight") >= 0
                    and i.property("name") == name)

    def press(name):
        item = card(name)
        ui.scroll_to(item)
        ui.wait(200)
        ui.click(item)

    press("Aurora boreal")
    assert ui.until(lambda: settings.get("ambient") == "aurora", 3)
    assert settings.get("accent") == "mint" and settings.get("theme") == "dark"
    ui.wait(600)  # the sweep of colour leaves the page
    press("Tocadiscos")
    assert ui.until(lambda: settings.get("music_look") == "vinyl", 3)
    press("Lumbre clásico")
    assert ui.until(lambda: settings.get("ambient") == "none", 3)
    assert settings.get("accent") == "amber" and settings.get("theme") == "system"
    assert settings.get("music_look") == "vinyl"  # the two choices are separate
    assert ui.app.warnings == []


@gui
def test_the_side_menu_never_piles_up_in_the_smallest_window(ui):
    from PySide6.QtCore import QPointF

    ui.window.setProperty("width", 760)
    ui.window.setProperty("height", 520)
    ui.wait(400)
    names = ("Inicio", "Vídeos", "Imágenes", "Música", "Favoritos", "Recientes", "Listas", "Historial",
             "Temas", "Configuración")
    def label(item):
        entry = item.property("entry")
        entry = entry.toVariant() if hasattr(entry, "toVariant") else entry
        return (entry or {}).get("label")

    boxes = []
    for name in names:
        item = next(i for i in ui.items() if i.metaObject().indexOfProperty("entry") >= 0
                    and i.isVisible() and label(i) == name)
        top = item.mapToScene(QPointF(0, 0)).y()
        boxes.append((top, top + item.height(), name))
    for (_, end, first), (start, _, second) in zip(boxes, boxes[1:]):
        assert end <= start + 0.5, f"{first} covers {second}"


@gui
def test_closing_a_photo_only_this_program_can_read_is_quiet(ui, tmp_path):
    """The picture that shrinks away must not be the file: QML cannot read HEIC."""
    from PIL import Image
    from pillow_heif import register_heif_opener

    register_heif_opener()
    photo = tmp_path / "foto.heic"
    Image.new("RGB", (320, 240), (200, 60, 40)).save(photo)
    viewer = ui.app.viewer
    ui.app.controller.openFiles([str(photo)])
    assert ui.until(lambda: viewer.state.value("imageWidth") == 320
                    and not viewer.state.value("loading"))
    viewer.close()
    ui.wait(700)  # the whole flight
    assert viewer.state.value("leftover").startswith("image://view/")
    assert ui.app.warnings == []