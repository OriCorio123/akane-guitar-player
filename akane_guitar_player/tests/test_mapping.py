"""
tests/test_mapping.py – Tests for core/mapping.py

Tests:
  - Edge mappings: 52→a, 87→=, 64→q, 76→1
  - fit_note: 40→52, 100→76, all results in [52,87]
  - Every KEYS[i] is a non-empty string
"""
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from akane_guitar_player.core.mapping import fit_note, midi_to_key, KEYS, LOW, HIGH


class TestKeymapConstants:
    def test_low_is_52(self):
        assert LOW == 52

    def test_high_is_87(self):
        assert HIGH == 87

    def test_keys_length(self):
        assert len(KEYS) == 36  # HIGH - LOW + 1

    def test_all_keys_non_empty(self):
        for i, k in enumerate(KEYS):
            assert isinstance(k, str) and k, f"KEYS[{i}] is empty"


class TestEdgeMappings:
    """MIDI 52 → 'a', 87 → '=', 64 → 'q', 76 → '1'."""

    def test_52_maps_to_a(self):
        assert midi_to_key(52) == "a"

    def test_87_maps_to_eq(self):
        assert midi_to_key(87) == "="

    def test_64_maps_to_q(self):
        # MIDI 64 = E4 → first MID key = 'q'
        # MID starts at index 12 (after BASS), so KEYS[64-52] = KEYS[12] = 'q'
        assert midi_to_key(64) == "q"

    def test_76_maps_to_1(self):
        # MIDI 76 = E5 → first TRE key = '1'
        # TRE starts at index 24, so KEYS[76-52] = KEYS[24] = '1'
        assert midi_to_key(76) == "1"

    def test_bass_row_complete(self):
        """MIDI 52..63 (E3..D#4) → BASS keys."""
        expected = ["a","s","d","f","g","h","j","k","l",";","'","enter"]
        for i, exp in enumerate(expected):
            assert midi_to_key(52 + i) == exp, f"MIDI {52+i} should be {exp!r}"

    def test_mid_row_complete(self):
        """MIDI 64..75 (E4..D#5) → MID keys."""
        expected = ["q","w","e","r","t","y","u","i","o","p","[","]"]
        for i, exp in enumerate(expected):
            assert midi_to_key(64 + i) == exp, f"MIDI {64+i} should be {exp!r}"

    def test_tre_row_complete(self):
        """MIDI 76..87 (E5..D#6) → TRE keys."""
        expected = ["1","2","3","4","5","6","7","8","9","0","-","="]
        for i, exp in enumerate(expected):
            assert midi_to_key(76 + i) == exp, f"MIDI {76+i} should be {exp!r}"


class TestFitNote:
    def test_in_range_unchanged(self):
        for midi in range(52, 88):
            assert fit_note(midi) == midi

    def test_below_range_raised(self):
        # 40 → 40+12=52
        assert fit_note(40) == 52

    def test_above_range_lowered(self):
        # 100 → 100-12=88 → 88-12=76
        assert fit_note(100) == 76

    def test_all_folded_in_range(self):
        """All MIDI 0..127 fold into [LOW, HIGH]."""
        for midi in range(0, 128):
            result = fit_note(midi)
            assert LOW <= result <= HIGH, f"fit_note({midi}) = {result} out of range"

    def test_very_low(self):
        # MIDI 0 = C-1; fold up to range
        result = fit_note(0)
        assert LOW <= result <= HIGH

    def test_very_high(self):
        result = fit_note(127)
        assert LOW <= result <= HIGH

    def test_exact_low_boundary(self):
        assert fit_note(52) == 52

    def test_exact_high_boundary(self):
        assert fit_note(87) == 87

    def test_one_below_low(self):
        # 51 → 51+12=63 (still in range)
        assert fit_note(51) == 63

    def test_one_above_high(self):
        # 88 → 88-12=76
        assert fit_note(88) == 76
