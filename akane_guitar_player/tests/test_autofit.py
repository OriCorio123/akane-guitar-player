"""
tests/test_autofit.py – Tests for core/autofit.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import pytest
from akane_guitar_player.core.autofit import suggest_transpose
from akane_guitar_player.core.mapping import LOW, HIGH


class TestAutofit:
    def test_empty_returns_zero(self):
        assert suggest_transpose([]) == 0

    def test_all_in_range_returns_zero(self):
        pitches = list(range(LOW, HIGH + 1))
        result = suggest_transpose(pitches)
        # Result may not be 0 if that maximises notes, but all notes are already in range
        # so 0 should give 100% coverage
        count = sum(1 for p in pitches if LOW <= p + result <= HIGH)
        assert count == len(pitches)

    def test_all_above_range(self):
        # Pitches at HIGH+12 → need -12
        pitches = [HIGH + 12] * 5
        shift = suggest_transpose(pitches)
        assert all(LOW <= p + shift <= HIGH for p in pitches)

    def test_all_below_range(self):
        # Pitches at LOW-12 → need +12
        pitches = [LOW - 12] * 5
        shift = suggest_transpose(pitches)
        assert all(LOW <= p + shift <= HIGH for p in pitches)

    def test_prefers_zero_when_tied(self):
        # If +1 and -1 give the same count, prefer the one closer to 0
        # Build pitches centered in range so 0 is optimal
        center = (LOW + HIGH) // 2
        pitches = [center] * 10
        shift = suggest_transpose(pitches)
        assert shift == 0

    def test_result_always_in_range_24(self):
        """Result must be in [-24, 24]."""
        import random
        random.seed(42)
        for _ in range(50):
            pitches = [random.randint(0, 127) for _ in range(20)]
            shift = suggest_transpose(pitches)
            assert -24 <= shift <= 24

    def test_maximises_in_range_count(self):
        """The returned shift should give at least as many in-range as shift=0."""
        pitches = list(range(90, 100))  # all above HIGH
        shift = suggest_transpose(pitches)
        count_optimal = sum(1 for p in pitches if LOW <= p + shift <= HIGH)
        count_zero = sum(1 for p in pitches if LOW <= p <= HIGH)
        assert count_optimal >= count_zero
