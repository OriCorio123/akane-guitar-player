"""
core/settings.py – Persistent user settings via a JSON file.

Remembers last folder, transpose, speed, countdown, melody_only, window
position, and whether the mini overlay is visible.
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

_APP_ROOT = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).parent.parent.parent
)
_SETTINGS_PATH = _APP_ROOT / "settings.json"

DEFAULTS: dict[str, object] = {
    "last_folder": "",
    "transpose": 0,
    "bpm": 100,
    "speed": 1.0,
    "countdown": 3,
    "melody_only": False,
    "bpm_override": 0,
    "window_x": None,
    "window_y": None,
    "window_w": None,
    "window_h": None,
    "overlay_visible": False,
    "beeps_enabled": True,
}


def load_settings(path: Path | None = None) -> dict:
    """Load settings from *path* (or the default location).

    Returns a dict with all keys from :data:`DEFAULTS`, filled in with saved
    values where available.
    """
    if path is None:
        path = _SETTINGS_PATH
    result = dict(DEFAULTS)
    if path.exists():
        try:
            with open(path, encoding="utf-8") as fh:
                saved = json.load(fh)
            result.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load settings from %s: %s", path, exc)
    return result


def save_settings(settings: dict, path: Path | None = None) -> None:
    """Write *settings* to *path* (or the default location)."""
    if path is None:
        path = _SETTINGS_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(settings, fh, indent=2)
    except Exception as exc:  # noqa: BLE001
        logger.error("Could not save settings to %s: %s", path, exc)
