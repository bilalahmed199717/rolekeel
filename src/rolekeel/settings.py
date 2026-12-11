"""Where this user keeps their data: one small file outside both the program and the data.

%APPDATA%\\Rolekeel\\settings.json on Windows, ~/.config/rolekeel/settings.json elsewhere; ROLEKEEL_CONFIG_DIR moves
it (tests use that, so they never read or write the real one). It holds folder names only.
"""
import json
import os
from pathlib import Path

from . import sandbox, storage

KEYS = ("workspace", "export_folder")


def _wanted():
    chosen = os.environ.get("ROLEKEEL_CONFIG_DIR")
    if chosen:
        return Path(chosen)
    if sandbox.active():
        return sandbox.root() / "config"
    if os.name == "nt" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "Rolekeel"
    return Path.home() / ".config" / "rolekeel"


def folder():
    path = _wanted()
    sandbox.check(path, "The settings folder")
    return path


def load():
    """-> the settings that are readable text; a damaged file counts as no settings."""
    path = folder() / "settings.json"  # outside the try: a refused folder is an error, not "no settings"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if k in KEYS and isinstance(v, str) and v}


def save(**values):
    data = load()
    for key, value in values.items():
        if key not in KEYS:
            raise ValueError(f"unknown setting {key}")
        if value:
            data[key] = str(value)
        else:
            data.pop(key, None)
    storage.write_json(folder() / "settings.json", data)
