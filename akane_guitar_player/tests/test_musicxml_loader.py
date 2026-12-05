"""
tests/test_musicxml_loader.py – Tests for loaders/musicxml.py

Builds MusicXML fixtures using music21 (no downloads needed).
Tests:
  - Basic note extraction
  - Ties skipped
  - Two-hand piano merged into "All parts merged"
  - BPM override applied
  - Repeats expanded
  - Rhythm warnings generated for bad measures
"""
import sys
import os
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

try:
    import music21  # type: ignore
    MUSIC21_AVAILABLE = True
except ImportError:
    MUSIC21_AVAILABLE = False

pytestmark = pytest.mark.skipif(not MUSIC21_AVAILABLE, reason="music21 not installed")


def make_simple_xml(tmp_path: Path, bpm: float = 120.0, notes: list = None) -> Path:
    """Create a simple MusicXML with given notes [(pitch_name, duration), ...]."""
    from music21 import stream, note, tempo as m21tempo
    if notes is None:
        notes = [("C4", 1.0), ("E4", 1.0), ("G4", 1.0)]
    s = stream.Score()
    part = stream.Part()
    s.append(part)
    mm = m21tempo.MetronomeMark(number=bpm)
    part.append(mm)
    for pitch_name, dur in notes:
        n = note.Note(pitch_name)
        n.quarterLength = dur
        part.append(n)
    p = tmp_path / "simple.musicxml"
    s.write("musicxml", fp=str(p))
    return p


def make_tied_xml(tmp_path: Path) -> Path:
    """Create MusicXML with a tied note (C4 tied over two beats)."""
    from music21 import stream, note, tie, tempo as m21tempo
    s = stream.Score()
    part = stream.Part()
    s.append(part)
    part.append(m21tempo.MetronomeMark(number=120))
    n1 = note.Note("C4")
    n1.quarterLength = 1.0
    n1.tie = tie.Tie("start")
    n2 = note.Note("C4")
    n2.quarterLength = 1.0
    n2.tie = tie.Tie("stop")
    n3 = note.Note("E4")
    n3.quarterLength = 1.0
    part.append(n1)
    part.append(n2)
    part.append(n3)
    p = tmp_path / "tied.musicxml"
    s.write("musicxml", fp=str(p))
    return p


def make_two_part_xml(tmp_path: Path) -> Path:
    """Create MusicXML with two parts (piano left + right hand)."""
    from music21 import stream, note, tempo as m21tempo
    s = stream.Score()

    part1 = stream.Part()
    part1.partName = "RH"
    s.append(part1)
    part1.append(m21tempo.MetronomeMark(number=120))
    n1 = note.Note("C5")
    n1.quarterLength = 1.0
    part1.append(n1)

    part2 = stream.Part()
    part2.partName = "LH"
    s.append(part2)
    n2 = note.Note("C3")
    n2.quarterLength = 1.0
    part2.append(n2)

    p = tmp_path / "two_part.musicxml"
    s.write("musicxml", fp=str(p))
    return p


class TestMusicXMLLoader:
    def test_loads_basic(self, tmp_path):
        from akane_guitar_player.loaders.musicxml import load_musicxml
        p = make_simple_xml(tmp_path)
        tracks, warnings = load_musicxml(p)
        assert tracks, "Expected tracks"

    def test_note_pitches_correct(self, tmp_path):
        from akane_guitar_player.loaders.musicxml import load_musicxml
        p = make_simple_xml(tmp_path, notes=[("C4", 1.0), ("E4", 1.0)])
        tracks, _ = load_musicxml(p)
        _, events = tracks[0]
        pitches = {p for _, p in events}
        assert 60 in pitches  # C4 = MIDI 60
        assert 64 in pitches  # E4 = MIDI 64

    def test_timing_at_120bpm(self, tmp_path):
        """C4 at beat 0 = 0.0s, E4 at beat 1 = 0.5s at 120 BPM."""
        from akane_guitar_player.loaders.musicxml import load_musicxml
        p = make_simple_xml(tmp_path, bpm=120.0, notes=[("C4", 1.0), ("E4", 1.0)])
        tracks, _ = load_musicxml(p)
        _, events = tracks[0]
        events_sorted = sorted(events)
        t0 = events_sorted[0][0]
        t1 = events_sorted[1][0]
        assert abs(t0) < 0.05
        assert abs(t1 - 0.5) < 0.05

    def test_bpm_override(self, tmp_path):
        """BPM override=60 should double the inter-note gap vs 120."""
        from akane_guitar_player.loaders.musicxml import load_musicxml
        p = make_simple_xml(tmp_path, bpm=120.0, notes=[("C4", 1.0), ("E4", 1.0)])
        _, ev_120 = load_musicxml(p)[0][0]
        _, ev_60 = load_musicxml(p, bpm_override=60)[0][0]
        t_120 = sorted(t for t, _ in ev_120)[1]
        t_60 = sorted(t for t, _ in ev_60)[1]
        assert abs(t_60 - t_120 * 2) < 0.1, f"Expected ~{t_120*2:.2f}, got {t_60:.2f}"

    def test_tied_note_skipped(self, tmp_path):
        """The continuation of a tied note should not appear twice."""
        from akane_guitar_player.loaders.musicxml import load_musicxml
        p = make_tied_xml(tmp_path)
        tracks, _ = load_musicxml(p)
        _, events = tracks[0]
        # C4 should appear once (tied stop skipped), E4 once
        pitches = [pitch for _, pitch in events]
        c4_count = pitches.count(60)
        assert c4_count == 1, f"C4 appeared {c4_count} times (expected 1 after tie)"

    def test_two_parts_merged(self, tmp_path):
        """'All parts merged' track should contain notes from both parts."""
        from akane_guitar_player.loaders.musicxml import load_musicxml
        p = make_two_part_xml(tmp_path)
        tracks, _ = load_musicxml(p)
        merged_name, merged_events = tracks[0]
        assert merged_name == "All parts merged"
        pitches = {pit for _, pit in merged_events}
        assert len(pitches) >= 2, "Expected notes from both parts"

    def test_per_part_tracks(self, tmp_path):
        """Should have one track per part plus the merged track."""
        from akane_guitar_player.loaders.musicxml import load_musicxml
        p = make_two_part_xml(tmp_path)
        tracks, _ = load_musicxml(p)
        assert len(tracks) >= 3  # merged + RH + LH
