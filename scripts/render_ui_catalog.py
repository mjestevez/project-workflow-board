"""Write a self-contained, offline component catalogue to stdout."""
import importlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/feature-board/skills/feature-board/scripts"))
portal = importlib.import_module("board-server")


def render():
    template = (ROOT / "docs/ui.html").read_text(encoding="utf-8")
    return template.replace("/* components */", portal.PORTAL_STYLE).replace("<!-- icons -->", portal.engine.ui_icons())


if __name__ == "__main__":
    print(render())
