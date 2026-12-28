# python-mpv looks for libmpv on PATH; the packaged program carries its own.
import os
import sys

os.environ["PATH"] = sys._MEIPASS + os.pathsep + os.environ.get("PATH", "")
