"""
core/mapping.py – Key-mapping and pitch-folding logic.

Loads config/keymap.json and provides:
  fit_note(midi)     -> int   (fold any MIDI pitch into LOW..HIGH by octaves)
  midi_to_key(midi)  -> str   (key string to press, e.g. 'a', 'enter', '1')
  KEYS               -> list[str]  (the 36 keys in order)
  LOW, HIGH          -> int        (52, 87)
"""
from __future__ import annotations

import json
from pathlib import Path

# ---------------------------------------------------------------------------
# Load keymap configuration
# ---------------------------------------------------------------------------

_CONFIG_DIR = Path(__file__).parent.parent / "config"


def _load_keymap(path: Path | None = None) -> dict:
    """Load and return the raw keymap JSON dict."""
    if path is None:
        path = _CONFIG_DIR / "keymap.json"
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _build_keys(keymap: dict) -> tuple[int, int, list[str]]:
    """Return (low_midi, high_midi, keys_list) from a keymap dict."""
    low: int = keymap["low_midi"]
    high: int = keymap["high_midi"]
    rows: dict[str, list[str]] = keymap["rows"]
    order: list[str] = keymap["row_order"]
    keys: list[str] = []
    for row_name in order:
        keys.extend(rows[row_name])
    expected = high - low + 1
    if len(keys) != expected:
        raise ValueError(
            f"keymap has {len(keys)} keys but high_midi-low_midi+1={expected}"
        )
    return low, high, keys


_keymap_data = _load_keymap()
LOW: int
HIGH: int
KEYS: list[str]
LOW, HIGH, KEYS = _build_keys(_keymap_data)


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------


def fit_note(midi: int) -> int:
    """Fold *midi* into [LOW, HIGH] by shifting ±12 until it fits.

    >>> fit_note(52)
    52
    >>> fit_note(87)
    87
    >>> fit_note(40)   # below range → raise by 12 twice → 64, then 52? No: 40→52
    52
    >>> fit_note(100)  # above range → lower by 12 until ≤87 → 100-12=88→76
    76
    """
    note = midi
    # Raise if below range
    while note < LOW:
        note += 12
    # Lower if above range
    while note > HIGH:
        note -= 12
    return note


def midi_to_key(midi: int) -> str:
    """Return the game key string for *midi* (after folding).

    >>> midi_to_key(52)
    'a'
    >>> midi_to_key(87)
    '='
    >>> midi_to_key(64)
    'q'
    >>> midi_to_key(76)
    '1'
    """
    fitted = fit_note(midi)
    return KEYS[fitted - LOW]


def reload_keymap(path: Path | None = None) -> None:
    """Reload the keymap from *path* (or the default config file).

    Updates the module-level LOW, HIGH, and KEYS globals in-place.
    Useful for testing alternate layouts without restarting.
    """
    global LOW, HIGH, KEYS, _keymap_data
    _keymap_data = _load_keymap(path)
    LOW, HIGH, KEYS = _build_keys(_keymap_data)
