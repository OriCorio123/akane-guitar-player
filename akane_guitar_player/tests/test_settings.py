"""
tests/test_settings.py – Tests for core/settings.py
"""
import sys, os, json
from pathlib import Path
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from akane_guitar_player.core.settings import load_settings, save_settings, DEFAULTS


class TestSettings:
    def test_defaults_returned_when_no_file(self, tmp_path):
        p = tmp_path / "settings.json"
        result = load_settings(p)
        for k, v in DEFAULTS.items():
            assert k in result

    def test_saved_values_loaded(self, tmp_path):
        p = tmp_path / "settings.json"
        custom = {"transpose": 5, "speed": 1.5, "melody_only": True}
        save_settings(custom, p)
        result = load_settings(p)
        assert result["transpose"] == 5
        assert result["speed"] == 1.5
        assert result["melody_only"] is True

    def test_unknown_keys_ignored(self, tmp_path):
        p = tmp_path / "settings.json"
        p.write_text(json.dumps({"unknown_key": "value", "transpose": 3}))
        result = load_settings(p)
        assert "unknown_key" not in result
        assert result["transpose"] == 3

    def test_corrupt_file_returns_defaults(self, tmp_path):
        p = tmp_path / "settings.json"
        p.write_text("{corrupt}")
        result = load_settings(p)
        # Should return defaults, not crash
        for k in DEFAULTS:
            assert k in result

    def test_save_creates_parent_dirs(self, tmp_path):
        p = tmp_path / "nested" / "dir" / "settings.json"
        save_settings({"transpose": 0}, p)
        assert p.exists()
