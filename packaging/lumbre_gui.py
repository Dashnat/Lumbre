"""Entry point of the packaged application (no console window).

With LUMBRE_SELFTEST=<folder> it opens the test media in that folder, checks that
video, pictures, covers and saving really work, writes result.json there and exits. The build
uses it to verify the installed program.
"""
import json
import os
import sys
from pathlib import Path


def _log_to_file() -> None:
    """A windowed program has nowhere to print: keep the messages for diagnosis."""
    if sys.stderr is not None:
        return
    from lumbre.core import paths

    log = open(paths.data_dir() / "lumbre.log", "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log


def _self_test(folder: Path) -> int:
    from PySide6.QtCore import QEventLoop, QTimer

    from lumbre.app import Application, create_qt_app

    result: dict = {"ok": False}

    def wait(predicate, seconds=30) -> bool:
        for _ in range(seconds * 10):
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
            if predicate():
                return True
        return False

    try:
        import rawpy  # noqa: F401 - must be inside the package

        app = Application(create_qt_app([sys.argv[0]]))
        from lumbre.player.surface import VideoSurface
        from lumbre.services import updater

        app.settings.set("check_updates", False)  # this check does not use the network
        result["build"] = updater.current_build()
        app.start([str(folder / "video.mp4")])
        surfaces = app.window.findChildren(VideoSurface)
        state = app.player.state
        result["video"] = wait(lambda: state.value("position") > 1 and surfaces[0].frames > 10)
        result["video_error"] = state.value("error") or state.value("videoError")
        result["frames"] = surfaces[0].frames
        app.player.close()
        for name in ("photo.png", "photo.heic"):
            app.controller.openFiles([str(folder / name)])
            result[name] = wait(lambda: app.viewer.state.value("imageWidth") == 320
                                and not app.viewer.state.value("loading"))
            app.viewer.close()
        from lumbre.library import coverart
        from lumbre.services import videoexport

        info, cover = coverart.read_audio(folder / "song.mp3")
        result["song_cover"] = bool(cover) and info.get("title") == "Brisa"
        result["video_cover"] = coverart.video_attachment(folder / "cover.mkv") is not None
        videoexport.encode(folder / "video.mp4", folder / "copy.mp4",
                           {"brightness": 20, "rotation": 90})
        result["video_saved"] = (folder / "copy.mp4").stat().st_size > 1000
        from PIL import Image

        for name in ("song.mp3", "copy.mp4"):
            coverart.embed(folder / name, Image.new("RGB", (300, 300), (20, 20, 230)))
        result["cover_written"] = (coverart.read_audio(folder / "song.mp3")[1] is not None
                                   and coverart.video_attachment(folder / "copy.mp4") is not None)
        result["warnings"] = list(app.warnings)
        result["ok"] = (result["video"] and result["photo.png"] and result["photo.heic"]
                        and result["song_cover"] and result["video_cover"] and result["video_saved"]
                        and result["cover_written"]
                        and not result["warnings"])
        app.shutdown()
    except BaseException as exc:  # report whatever went wrong
        import traceback

        result["exception"] = "".join(traceback.format_exception(exc))[-3000:]
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--apply-update"]:  # no window: put this copy where the old one is
        from lumbre.services import updater

        sys.exit(updater.run_helper(sys.argv[2], int(sys.argv[3])))
    _log_to_file()
    if os.environ.get("LUMBRE_SELFTEST"):
        sys.exit(_self_test(Path(os.environ["LUMBRE_SELFTEST"])))
    from lumbre.app import main

    sys.exit(main())
