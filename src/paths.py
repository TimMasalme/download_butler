"""
Shared paths and config-loading helpers for Download Butler.

Both src/gui/config_gui.py and src/core/download_butler.py need to
agree on where config.toml, reload.flag, logs/ etc. live: always
next to the packaged .exe, or - when run from source - next to the
project root. Previously each script derived this from its own
__file__, which broke as soon as the two files lived in different
folders. Centralizing it here means there's exactly one place that
knows the layout.
"""

from pathlib import Path
import sys

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib


def _detect_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        # Packaged with PyInstaller: __file__ points into a temp
        # extraction folder, not where the .exe actually lives.
        return Path(sys.executable).parent

    # Running from source: this file sits directly in src/, right
    # next to config.toml.
    return Path(__file__).resolve().parent


BASE_DIR = _detect_base_dir()

CONFIG_FILE = BASE_DIR / "config.toml"
RELOAD_FLAG = BASE_DIR / "reload.flag"
LOG_DIR = BASE_DIR / "logs"
HISTORY_FILE = BASE_DIR / "move_history.json"

DUPLICATE_MODES = ["rename", "skip", "overwrite"]


def load_config() -> dict:
    with open(CONFIG_FILE, "rb") as f:
        return tomllib.load(f)
