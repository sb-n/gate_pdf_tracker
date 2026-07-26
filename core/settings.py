"""
Small local settings blob for app-level preferences (not per-document
tracking data, which lives in SQLite via core/storage.py). Deliberately
just a JSON file -- there's only ever going to be a couple of booleans
here, a database would be overkill.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger("gate_pyq_viewer")

SETTINGS_DIR = Path.home() / ".gate_pdf_tracker"
SETTINGS_PATH = SETTINGS_DIR / "settings.json"

DEFAULTS = {
    # Off by default: this app makes no network calls unless you opt in
    # or click "Check for Updates" yourself.
    "auto_check_updates": False,
}


def load() -> dict:
    if SETTINGS_PATH.exists():
        try:
            data = json.loads(SETTINGS_PATH.read_text())
            return {**DEFAULTS, **data}
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("Couldn't read settings.json (%s), using defaults", e)
    return dict(DEFAULTS)


def save(settings: dict):
    SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2))


def get(key: str):
    return load().get(key, DEFAULTS.get(key))


def set(key: str, value):
    settings = load()
    settings[key] = value
    save(settings)
