"""
loaders/guitarpro.py – Load Guitar Pro files (.gp3, .gp4, .gp5) via pyguitarpro.

Pitch = string_tuning[string_index] + fret + capo_offset.
Ties and percussion tracks are skipped.
Per-measure tempo map is used to convert beat positions to seconds.

Return type: List[Tuple[str, List[Tuple[float, int]]]]
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

TrackList = list[tuple[str, list[tuple[float, int]]]]

# Guitar Pro tick resolution (ticks per quarter note)
_GP_TPB = 960


def load_guitarpro(path: str | Path) -> TrackList:
    """Load *path* (Guitar Pro) and return a list of named tracks."""
    try:
        import guitarpro  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "pyguitarpro is required to load Guitar Pro files: pip install pyguitarpro"
        ) from exc

    song = guitarpro.parse(str(path))
    result: TrackList = []

    for gp_track in song.tracks:
        if gp_track.isPercussionTrack:
            continue

        # Standard tuning per string (MIDI pitch of open string)
        tuning: list[int] = [gs.value for gs in gp_track.strings]
        capo: int = gp_track.capo

        notes: list[tuple[float, int]] = []
        current_time_s: float = 0.0  # wall-clock position in seconds
        current_tempo: float = song.tempo  # BPM, updated per measure

        for measure in gp_track.measures:
            # Some versions expose measureHeader; fall back gracefully
            header = measure.header if hasattr(measure, "header") else None
            if header and hasattr(header, "tempo") and header.tempo:
                current_tempo = float(header.tempo.value)

            beat_duration_s = 60.0 / current_tempo  # duration of one quarter note in seconds
            measure_start_s = current_time_s
            ticks_elapsed: int = 0

            for beat in measure.voices[0].beats:
                beat_start_s = measure_start_s + (ticks_elapsed / _GP_TPB) * beat_duration_s

                if not beat.status == guitarpro.models.BeatStatus.empty:
                    for gp_note in beat.notes:
                        if gp_note.type == guitarpro.models.NoteType.tie:
                            continue  # tied note → skip
                        string_idx = gp_note.string - 1  # 1-based → 0-based
                        if 0 <= string_idx < len(tuning):
                            midi_pitch = tuning[string_idx] + gp_note.value + capo
                            notes.append((beat_start_s, midi_pitch))

                ticks_elapsed += beat.duration.time if hasattr(beat.duration, "time") else 0

            # Advance wall clock by the measure duration
            measure_ticks = sum(
                b.duration.time if hasattr(b.duration, "time") else 0
                for b in measure.voices[0].beats
            )
            current_time_s += (measure_ticks / _GP_TPB) * beat_duration_s

        if notes:
            name = gp_track.name.strip() or f"Track {gp_track.number}"
            result.append((name, sorted(notes)))

    return result
