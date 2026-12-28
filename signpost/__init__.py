"""Token Fund: rate projects that need help and point spare AI capacity at them."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
