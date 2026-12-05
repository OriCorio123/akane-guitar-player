"""
loaders/audio.py – Transcribe audio to MIDI pitches using basic-pitch.

basic-pitch returns a pretty_midi.PrettyMIDI object (or saves to file).
We call it with return_midi=True, then iterate its notes.

An amplitude threshold filters out very quiet transcription noise.
Melody-only mode (take the highest pitch at each time slot) is applied
in the UI layer, not here—we return the full polyphonic result.

Return type: List[Tuple[str, List[Tuple[float, int]]]]
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

TrackList = list[tuple[str, list[tuple[float, int]]]]

# Minimum velocity (0-127) to include a note.
_MIN_VELOCITY = 30


def load_audio(path: str | Path) -> TrackList:
    """Transcribe audio *path* and return a single track of (time_sec, midi_pitch).

    Raises
    ------
    ImportError
        If basic-pitch is not installed.
    RuntimeError
        If transcription produces no notes.
    """
    try:
        from basic_pitch.inference import predict  # type: ignore
        from basic_pitch import ICASSP_2022_MODEL_PATH  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "basic-pitch is required for audio transcription:\n"
            "  pip install basic-pitch\n"
            "It has large dependencies (tensorflow); install separately."
        ) from exc

    logger.info("Transcribing audio: %s", path)
    model_output, midi_data, note_events = predict(str(path))

    notes: list[tuple[float, int]] = []
    for instrument in midi_data.instruments:
        if instrument.is_drum:
            continue
        for note in instrument.notes:
            if note.velocity >= _MIN_VELOCITY:
                notes.append((note.start, note.pitch))

    if not notes:
        raise RuntimeError(
            "Audio transcription produced no notes.\n"
            "Try isolating the melody first or lowering the amplitude threshold."
        )

    return [("Transcribed audio", sorted(notes))]
