"""
tests/test_hotkeys.py – Tests for core/hotkeys.py

Tests:
  - Valid hotkeys.json loads without error
  - Conflict detection raises HotkeyValidationError
  - Bare note key warns (but only errors on explicit conflicts)
  - Missing hotkeys.json is created with defaults
  - Invalid JSON raises HotkeyValidationError
"""
import sys, os, json, tempfile
from pathlib import Path
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from akane_guitar_player.core.hotkeys import (
    HotkeyValidationError,
    load_hotkeys,
    DEFAULT_HOTKEYS,
    _validate,
)


class TestHotkeyValidation:
    def test_defaults_valid(self):
        """DEFAULT_HOTKEYS should pass validation without errors."""
        _validate(DEFAULT_HOTKEYS)  # should not raise

    def test_conflict_raises(self):
        bad = {**DEFAULT_HOTKEYS, "stop": "f8"}  # play_pause and stop both f8
        with pytest.raises(HotkeyValidationError, match="Conflict"):
            _validate(bad)

    def test_valid_no_conflict(self):
        good = {
            "play_pause": "f8",
            "stop": "f9",
        }
        _validate(good)  # no raise

    def test_non_string_value_raises(self):
        bad = {"play_pause": 123}
        with pytest.raises(HotkeyValidationError):
            _validate(bad)

    def test_boolean_value_skipped(self):
        """Boolean values (like beeps_enabled) must not cause errors."""
        hk = {**DEFAULT_HOTKEYS, "beeps_enabled": True}
        _validate(hk)  # no raise


class TestLoadHotkeys:
    def test_load_from_valid_json(self, tmp_path):
        p = tmp_path / "hotkeys.json"
        p.write_text(json.dumps({"play_pause": "f8", "stop": "f9"}))
        result = load_hotkeys(p)
        assert result["play_pause"] == "f8"
        assert result["stop"] == "f9"

    def test_missing_keys_filled_from_defaults(self, tmp_path):
        p = tmp_path / "hotkeys.json"
        p.write_text(json.dumps({"play_pause": "f7"}))  # only override one key
        result = load_hotkeys(p)
        assert result["play_pause"] == "f7"
        # Other keys should come from defaults
        assert "stop" in result
        assert "restart" in result

    def test_missing_file_creates_defaults(self, tmp_path):
        p = tmp_path / "new_hotkeys.json"
        assert not p.exists()
        result = load_hotkeys(p)
        assert p.exists()  # was created
        for key in DEFAULT_HOTKEYS:
            assert key in result

    def test_invalid_json_raises(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text("{not valid json}")
        with pytest.raises(HotkeyValidationError, match="valid JSON"):
            load_hotkeys(p)

    def test_conflict_in_file_raises(self, tmp_path):
        p = tmp_path / "conflict.json"
        p.write_text(json.dumps({"play_pause": "f8", "stop": "f8"}))
        with pytest.raises(HotkeyValidationError, match="Conflict"):
            load_hotkeys(p)
