"""
loaders/export.py – Export processed notes back to MIDI or MusicXML.

Allows the user to save the output of the pipeline (after folding/transpose)
to a standard format so they can fix it in MuseScore and reload.
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

Event = tuple[float, int]  # (time_seconds, midi_pitch)


def export_midi(events: list[Event], path: str | Path, bpm: float = 120.0) -> None:
    """Write *events* to a MIDI file at *path*.

    Parameters
    ----------
    events:
        List of ``(time_seconds, midi_pitch)`` sorted by time.
    path:
        Destination .mid file path.
    bpm:
        Tempo for the MIDI file (beats per minute).
    """
    try:
        import mido  # type: ignore
    except ImportError as exc:
        raise ImportError("mido is required to export MIDI: pip install mido") from exc

    ticks_per_beat = 480
    tempo = int(60_000_000 / bpm)  # microseconds per beat
    seconds_per_tick = (tempo / 1_000_000) / ticks_per_beat

    mid = mido.MidiFile(ticks_per_beat=ticks_per_beat)
    track = mido.MidiTrack()
    mid.tracks.append(track)

    track.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))

    # Convert absolute seconds → delta ticks
    messages: list[tuple[int, mido.Message]] = []  # (abs_tick, msg)
    note_duration_ticks = max(1, int(0.25 / seconds_per_tick))  # 250 ms hold

    for t, pitch in sorted(events):
        abs_tick = int(t / seconds_per_tick)
        messages.append((abs_tick, mido.Message("note_on", note=pitch, velocity=80, time=0)))
        messages.append(
            (abs_tick + note_duration_ticks, mido.Message("note_off", note=pitch, velocity=0, time=0))
        )

    messages.sort(key=lambda x: x[0])

    prev_tick = 0
    for abs_tick, msg in messages:
        delta = abs_tick - prev_tick
        track.append(msg.copy(time=delta))
        prev_tick = abs_tick

    mid.save(str(path))
    logger.info("Exported %d notes to MIDI: %s", len(events), path)


def export_musicxml(events: list[Event], path: str | Path, bpm: float = 120.0) -> None:
    """Write *events* to a MusicXML file at *path*.

    Parameters
    ----------
    events:
        List of ``(time_seconds, midi_pitch)`` sorted by time.
    path:
        Destination .musicxml file path.
    bpm:
        Tempo for the output file.
    """
    try:
        from music21 import stream, note, tempo as m21tempo, pitch as m21pitch  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "music21 is required to export MusicXML: pip install music21"
        ) from exc

    s = stream.Score()
    part = stream.Part()
    s.append(part)

    mm = m21tempo.MetronomeMark(number=bpm)
    part.append(mm)

    quarter_duration = 60.0 / bpm  # seconds per quarter note

    for t, midi_pitch in sorted(events):
        # Create a note with 1 quarter-note duration
        n = note.Note()
        n.pitch.midi = midi_pitch
        n.quarterLength = 1.0
        # offset in quarter notes
        offset_quarters = t / quarter_duration
        part.insert(offset_quarters, n)

    s.write("musicxml", fp=str(path))
    logger.info("Exported %d notes to MusicXML: %s", len(events), path)
