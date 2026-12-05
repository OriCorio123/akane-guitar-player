"""
loaders/midi.py – Load MIDI files and return timed (time_sec, midi_pitch) pairs.

Uses mido to read MIDI.  Applies the full tempo map (every set_tempo message).
Skips drum channel (channel 9).  Returns one track per MIDI track, plus an
"All tracks merged" track.

Return type: List[Tuple[str, List[Tuple[float, int]]]]
  Each entry is (display_name, [(time_seconds, midi_pitch), ...])
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

TrackList = list[tuple[str, list[tuple[float, int]]]]


def load_midi(path: str | Path, bpm_override: float = 0) -> TrackList:
    """Load *path* (MIDI) and return a list of named tracks.

    Parameters
    ----------
    path:
        Path to the .mid / .midi file.
    bpm_override:
        If > 0, ignore all tempo messages in the file and use this BPM.
    """
    try:
        import mido  # type: ignore
    except ImportError as exc:
        raise ImportError("mido is required to load MIDI files: pip install mido") from exc

    mid = mido.MidiFile(str(path))
    ticks_per_beat: int = mid.ticks_per_beat or 480

    # Build tempo map from track 0 (or any track for type-0 files)
    # Map: list of (tick_absolute, microseconds_per_beat)
    tempo_map: list[tuple[int, int]] = [(0, 500_000)]  # default 120 BPM

    if bpm_override > 0:
        tempo_map = [(0, int(60_000_000 / bpm_override))]
    else:
        abs_tick = 0
        for track in mid.tracks:
            abs_tick = 0
            for msg in track:
                abs_tick += msg.time
                if msg.type == "set_tempo":
                    # Keep only the latest tempo for each tick
                    if tempo_map and tempo_map[-1][0] == abs_tick:
                        tempo_map[-1] = (abs_tick, msg.tempo)
                    else:
                        tempo_map.append((abs_tick, msg.tempo))

    def ticks_to_seconds(tick: int) -> float:
        """Convert absolute tick to wall-clock seconds using tempo_map."""
        seconds = 0.0
        prev_tick, prev_tempo = tempo_map[0]
        for i in range(1, len(tempo_map)):
            seg_tick, seg_tempo = tempo_map[i]
            if tick <= seg_tick:
                break
            seconds += (seg_tick - prev_tick) * prev_tempo / (ticks_per_beat * 1_000_000)
            prev_tick, prev_tempo = seg_tick, seg_tempo
        seconds += (tick - prev_tick) * prev_tempo / (ticks_per_beat * 1_000_000)
        return seconds

    all_notes: list[tuple[float, int]] = []
    per_track: list[tuple[str, list[tuple[float, int]]]] = []

    for track_idx, track in enumerate(mid.tracks):
        notes: list[tuple[float, int]] = []
        abs_tick = 0
        for msg in track:
            abs_tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                if getattr(msg, "channel", 0) == 9:
                    continue  # skip drums
                t = ticks_to_seconds(abs_tick)
                notes.append((t, msg.note))

        if notes:
            name = track.name.strip() if track.name.strip() else f"Track {track_idx}"
            per_track.append((name, sorted(notes)))
            all_notes.extend(notes)

    if not all_notes and not per_track:
        return []

    result: TrackList = []
    if all_notes:
        result.append(("All tracks merged", sorted(all_notes)))
    result.extend(per_track)
    return result
