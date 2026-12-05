"""
tests/test_midi_loader.py – Tests for loaders/midi.py

Builds MIDI fixtures in-memory using mido (no downloads needed).
Tests:
  - Basic note extraction with correct timings
  - Tempo change mid-song changes timing
  - Drum channel (9) is skipped
  - Multiple tracks returned with merged track first
  - bpm_override ignores file tempo
"""
import io
import sys
import os
import struct
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


def _make_midi_bytes(tracks_data: list[list[tuple]], ticks_per_beat: int = 480,
                     file_type: int = 1) -> bytes:
    """
    Build a minimal MIDI file in memory.

    tracks_data: list of tracks, each a list of (delta_ticks, msg_type, **kwargs)
    msg_type: 'note_on', 'note_off', 'set_tempo', 'track_name'
    """
    import mido

    mid = mido.MidiFile(type=file_type, ticks_per_beat=ticks_per_beat)
    for track_events in tracks_data:
        track = mido.MidiTrack()
        mid.tracks.append(track)
        for event in track_events:
            delta = event[0]
            etype = event[1]
            kwargs = event[2] if len(event) > 2 else {}
            if etype == "set_tempo":
                track.append(mido.MetaMessage("set_tempo", tempo=kwargs["tempo"], time=delta))
            elif etype == "note_on":
                track.append(mido.Message(
                    "note_on", note=kwargs.get("note", 60),
                    velocity=kwargs.get("velocity", 80),
                    channel=kwargs.get("channel", 0),
                    time=delta
                ))
            elif etype == "note_off":
                track.append(mido.Message(
                    "note_off", note=kwargs.get("note", 60),
                    velocity=0, channel=kwargs.get("channel", 0),
                    time=delta
                ))
            elif etype == "end_track":
                track.append(mido.MetaMessage("end_of_track", time=delta))
    return mid


def _save_midi(mid, tmp_path: Path) -> Path:
    p = tmp_path / "test.mid"
    mid.save(str(p))
    return p


try:
    import mido  # type: ignore
    MIDO_AVAILABLE = True
except ImportError:
    MIDO_AVAILABLE = False

pytestmark = pytest.mark.skipif(not MIDO_AVAILABLE, reason="mido not installed")


@pytest.fixture
def simple_midi(tmp_path):
    """MIDI with two notes on channel 0 at tick 0 and 480."""
    import mido
    mid = mido.MidiFile(type=0, ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=500_000, time=0))  # 120 BPM
    track.append(mido.Message("note_on", note=60, velocity=80, channel=0, time=0))
    track.append(mido.Message("note_off", note=60, velocity=0, channel=0, time=240))
    track.append(mido.Message("note_on", note=64, velocity=80, channel=0, time=240))
    track.append(mido.Message("note_off", note=64, velocity=0, channel=0, time=240))
    track.append(mido.MetaMessage("end_of_track", time=0))
    p = tmp_path / "simple.mid"
    mid.save(str(p))
    return p


@pytest.fixture
def tempo_change_midi(tmp_path):
    """MIDI with a tempo change: first note at 120 BPM, second at 60 BPM.

    Layout (absolute ticks):
      tick 0:   set_tempo 120 BPM (500_000 µs/beat)
      tick 0:   note_on  pitch=60
      tick 480: note_off pitch=60      → first note ends at 0.5 s
      tick 480: set_tempo 60 BPM (1_000_000 µs/beat)
      tick 480: note_on  pitch=64      → second note starts at 0.5 s
      tick 960: note_off pitch=64      → second note ends at 0.5 + 1.0 = 1.5 s

    So t0=0.0s, t1=0.5s.  After the tempo change the *next* note would be at 1.5s.
    We test that t1 is *exactly* 0.5s (the tempo change happens *after* this note start).
    """
    import mido
    mid = mido.MidiFile(type=0, ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    # First tempo: 120 BPM = 500_000 µs/beat
    track.append(mido.MetaMessage("set_tempo", tempo=500_000, time=0))
    track.append(mido.Message("note_on", note=60, velocity=80, channel=0, time=0))
    track.append(mido.Message("note_off", note=60, velocity=0, channel=0, time=480))
    # Tempo change at tick 480: 60 BPM = 1_000_000 µs/beat
    track.append(mido.MetaMessage("set_tempo", tempo=1_000_000, time=0))
    # Second note at tick 480 → starts at 0.5 s (before tempo change takes effect for this tick)
    track.append(mido.Message("note_on", note=64, velocity=80, channel=0, time=0))
    track.append(mido.Message("note_off", note=64, velocity=0, channel=0, time=480))
    # Third note at tick 960 → 0.5s + 480ticks@60BPM = 0.5 + 1.0 = 1.5s
    track.append(mido.Message("note_on", note=67, velocity=80, channel=0, time=0))
    track.append(mido.Message("note_off", note=67, velocity=0, channel=0, time=480))
    track.append(mido.MetaMessage("end_of_track", time=0))
    p = tmp_path / "tempo_change.mid"
    mid.save(str(p))
    return p


@pytest.fixture
def drum_midi(tmp_path):
    """MIDI with notes on channel 9 (drums) and channel 0 (normal)."""
    import mido
    mid = mido.MidiFile(type=0, ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=500_000, time=0))
    # Normal note
    track.append(mido.Message("note_on", note=60, velocity=80, channel=0, time=0))
    track.append(mido.Message("note_off", note=60, velocity=0, channel=0, time=240))
    # Drum note (channel 9) – should be skipped
    track.append(mido.Message("note_on", note=36, velocity=80, channel=9, time=0))
    track.append(mido.Message("note_off", note=36, velocity=0, channel=9, time=240))
    track.append(mido.MetaMessage("end_of_track", time=0))
    p = tmp_path / "drums.mid"
    mid.save(str(p))
    return p


class TestMidiLoader:
    def test_simple_midi_loads(self, simple_midi):
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(simple_midi)
        assert tracks, "Expected at least one track"

    def test_simple_midi_note_count(self, simple_midi):
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(simple_midi)
        # Merged track + raw track
        merged_name, merged_events = tracks[0]
        assert len(merged_events) == 2

    def test_simple_midi_pitches(self, simple_midi):
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(simple_midi)
        _, events = tracks[0]
        pitches = [p for _, p in events]
        assert 60 in pitches
        assert 64 in pitches

    def test_simple_midi_timing_at_120bpm(self, simple_midi):
        """Note at tick 0 → 0.0s, note at tick 480 → 0.5s (120 BPM)."""
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(simple_midi)
        _, events = tracks[0]
        times = sorted(t for t, _ in events)
        assert abs(times[0]) < 0.01  # first note at ~0s
        assert abs(times[1] - 0.5) < 0.02  # second note at ~0.5s

    def test_tempo_change_timing(self, tempo_change_midi):
        """Tempo change at tick 480: third note (tick 960) should be at 1.5s.

        tick 0   → 0.0s   (120 BPM)
        tick 480 → 0.5s   (120 BPM; tempo changes here but this note already starts)
        tick 960 → 0.5 + 480 ticks @ 60 BPM = 0.5 + 1.0 = 1.5s
        """
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(tempo_change_midi)
        _, events = tracks[0]
        events_sorted = sorted(events)
        t0 = events_sorted[0][0]
        t1 = events_sorted[1][0]
        t2 = events_sorted[2][0]
        assert abs(t0) < 0.01          # first at 0s
        assert abs(t1 - 0.5) < 0.02   # second at 0.5s (120 BPM)
        assert abs(t2 - 1.5) < 0.02   # third at 1.5s (60 BPM after tick 480)

    def test_drum_channel_skipped(self, drum_midi):
        """Channel 9 notes should not appear in the output."""
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(drum_midi)
        _, events = tracks[0]
        pitches = [p for _, p in events]
        assert 36 not in pitches  # drum note excluded
        assert 60 in pitches      # normal note included

    def test_bpm_override(self, simple_midi):
        """bpm_override=60 should double the note time vs 120 BPM."""
        from akane_guitar_player.loaders.midi import load_midi
        tracks_120 = load_midi(simple_midi)
        tracks_60 = load_midi(simple_midi, bpm_override=60)
        _, ev_120 = tracks_120[0]
        _, ev_60 = tracks_60[0]
        t120 = sorted(t for t, _ in ev_120)[1]
        t60 = sorted(t for t, _ in ev_60)[1]
        assert abs(t60 - t120 * 2) < 0.05, f"Expected {t120*2:.3f} ≈ {t60:.3f}"

    def test_merged_track_first(self, drum_midi):
        """First track should be named 'All tracks merged'."""
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(drum_midi)
        assert tracks[0][0] == "All tracks merged"
