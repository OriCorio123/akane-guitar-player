"""
tests/test_chord_grouping.py – Tests for the chord-grouping logic inside App._build_events.

We test the grouping in isolation (no Tkinter/GUI) by extracting the
grouping logic from the App class into a pure helper function.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import pytest
from collections import defaultdict
from akane_guitar_player.core import mapping


def build_events(
    track: list[tuple[float, int]],
    transpose: int = 0,
    melody_only: bool = False,
) -> list[tuple[float, list[str]]]:
    """Replicate App._build_events logic as a pure function for testing."""
    pitched: list[tuple[float, int]] = []
    for t, midi in track:
        midi_t = mapping.fit_note(midi + transpose)
        pitched.append((t, midi_t))

    groups: dict[float, list[int]] = defaultdict(list)
    for t, midi in pitched:
        groups[t].append(midi)

    events: list[tuple[float, list[str]]] = []
    for t in sorted(groups):
        pitches = groups[t]
        if melody_only:
            pitches = [max(pitches)]
        keys = [mapping.KEYS[p - mapping.LOW] for p in pitches]
        events.append((t, keys))
    return events


class TestChordGrouping:
    def test_single_note(self):
        track = [(0.0, 60)]
        events = build_events(track)
        assert len(events) == 1
        assert len(events[0][1]) == 1

    def test_chord_same_timestamp(self):
        """Two notes at the same time → one event with two keys."""
        track = [(0.0, 60), (0.0, 64), (1.0, 67)]
        events = build_events(track)
        t0_keys = [keys for t, keys in events if abs(t) < 0.001]
        assert len(t0_keys) == 1
        assert len(t0_keys[0]) == 2

    def test_melody_only_takes_highest(self):
        """With melody_only, only the highest pitch of a chord is kept."""
        track = [(0.0, 60), (0.0, 64), (0.0, 67)]
        events = build_events(track, melody_only=True)
        assert len(events) == 1
        assert len(events[0][1]) == 1
        # 67 = G4 → after fit → KEYS[67-52] = KEYS[15]
        expected_key = mapping.KEYS[mapping.fit_note(67) - mapping.LOW]
        assert events[0][1][0] == expected_key

    def test_separate_timestamps(self):
        """Notes at different times → separate events."""
        track = [(0.0, 60), (0.5, 64), (1.0, 67)]
        events = build_events(track)
        assert len(events) == 3
        for _, keys in events:
            assert len(keys) == 1

    def test_transpose_applied(self):
        """Transpose shifts all pitches before mapping."""
        track = [(0.0, 52)]  # E3 → key 'a'
        events_no_tr = build_events(track, transpose=0)
        events_tr = build_events(track, transpose=12)  # E3+12=E4 → 'q'
        assert events_no_tr[0][1][0] == "a"
        assert events_tr[0][1][0] == "q"

    def test_folding_applied(self):
        """Notes outside range are folded, not discarded."""
        track = [(0.0, 40)]  # below LOW → should fold to 52
        events = build_events(track)
        assert len(events) == 1
        assert events[0][1][0] == "a"  # 52 → 'a'

    def test_chord_three_notes(self):
        """Three notes at same time → one event, three keys."""
        track = [(0.0, 52), (0.0, 64), (0.0, 76)]
        events = build_events(track)
        assert len(events) == 1
        assert len(events[0][1]) == 3
        keys = events[0][1]
        assert "a" in keys   # 52
        assert "q" in keys   # 64
        assert "1" in keys   # 76
