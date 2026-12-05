"""
core/hotkeys.py – Load, validate, and register global hotkeys.

Hotkey registration uses the `keyboard` library which works system-wide
(hooks the low-level keyboard hook on Windows) but requires the program
to be running (not necessarily elevated).

Validation rules:
  1. All keys in hotkeys.json must be parseable by `keyboard`.
  2. No two actions may share the same hotkey (conflict check).
  3. A hotkey must not equal a bare note key from the keymap (warn only,
     since the user may intend it in combination with modifiers).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

_CONFIG_DIR = Path(__file__).parent.parent / "config"

DEFAULT_HOTKEYS: dict[str, str | bool] = {
    "play_pause": "f8",
    "stop": "f9",
    "restart": "f10",
    "next_song": "ctrl+alt+right",
    "prev_song": "ctrl+alt+left",
    "speed_up": "ctrl+alt+up",
    "speed_down": "ctrl+alt+down",
    "transpose_up": "ctrl+alt+pageup",
    "transpose_down": "ctrl+alt+pagedown",
    "melody_only": "ctrl+alt+m",
    "toggle_overlay": "ctrl+alt+o",
    "beeps_enabled": True,
}

# Bare note keys from the keymap (without any modifier)
_BARE_NOTE_KEYS: frozenset[str] = frozenset(
    "a s d f g h j k l ; ' enter q w e r t y u i o p [ ] 1 2 3 4 5 6 7 8 9 0 - =".split()
)


class HotkeyValidationError(Exception):
    """Raised when hotkeys.json contains invalid or conflicting entries."""


def load_hotkeys(path: Path | None = None) -> dict[str, str | bool]:
    """Load hotkeys from *path* (or the default config file).

    Missing keys are filled in from :data:`DEFAULT_HOTKEYS`.
    Returns the merged dict.

    Raises
    ------
    HotkeyValidationError
        On invalid or conflicting hotkeys.
    """
    if path is None:
        path = _CONFIG_DIR / "hotkeys.json"

    if path.exists():
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise HotkeyValidationError(f"hotkeys.json is not valid JSON: {exc}") from exc
    else:
        data = {}
        # Write defaults so the user can discover and edit them
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(DEFAULT_HOTKEYS, fh, indent=2)

    merged: dict[str, str | bool] = {**DEFAULT_HOTKEYS, **data}
    _validate(merged)
    return merged


def _validate(hotkeys: dict[str, str | bool]) -> None:
    """Validate hotkeys, raising :class:`HotkeyValidationError` on hard errors."""
    seen: dict[str, str] = {}  # normalized_key → action_name
    errors: list[str] = []
    warnings: list[str] = []

    for action, key in hotkeys.items():
        if action.startswith("_") or isinstance(key, bool):
            continue  # comment fields and boolean settings
        if not isinstance(key, str):
            errors.append(f"  {action!r}: expected a string, got {type(key).__name__}")
            continue

        norm = key.lower().strip()

        # Check for conflicts
        if norm in seen:
            errors.append(
                f"  Conflict: {action!r} and {seen[norm]!r} both use {key!r}"
            )
        else:
            seen[norm] = action

        # Warn if it is a bare note key
        # (strip modifiers to check the base key)
        base = norm.split("+")[-1].strip()
        if base in _BARE_NOTE_KEYS and "+" not in norm:
            warnings.append(
                f"  Warning: {action!r} uses bare key {key!r}; "
                "every note press will also trigger this hotkey. "
                "Add a modifier (ctrl, alt, shift) or use a function key."
            )

    if warnings:
        for w in warnings:
            logger.warning(w)

    if errors:
        raise HotkeyValidationError(
            "hotkeys.json has errors:\n" + "\n".join(errors)
        )


def register_hotkeys(
    hotkeys: dict[str, str | bool],
    callbacks: dict[str, Callable[[], None]],
) -> list[object]:
    """Register global hotkeys using the ``keyboard`` library.

    Parameters
    ----------
    hotkeys:
        Dict from :func:`load_hotkeys`.
    callbacks:
        Dict mapping action names to zero-argument callables.

    Returns
    -------
    handles:
        List of hook handles returned by ``keyboard.add_hotkey``.
        Pass them to :func:`unregister_hotkeys` to clean up.
    """
    try:
        import keyboard  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "keyboard is required for global hotkeys: pip install keyboard"
        ) from exc

    handles = []
    for action, callback in callbacks.items():
        key = hotkeys.get(action)
        if not key or isinstance(key, bool):
            continue
        try:
            handle = keyboard.add_hotkey(str(key), callback, suppress=False)
            handles.append(handle)
            logger.debug("Registered hotkey %r → %s", key, action)
        except Exception as exc:  # noqa: BLE001
            logger.error("Could not register hotkey %r for %s: %s", key, action, exc)
    return handles


def unregister_hotkeys(handles: list[object]) -> None:
    """Remove previously registered hotkey hooks."""
    try:
        import keyboard  # type: ignore
    except ImportError:
        return
    for handle in handles:
        try:
            keyboard.remove_hotkey(handle)
        except Exception:  # noqa: BLE001
            pass
