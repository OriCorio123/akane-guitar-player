"""
loaders/musicxml.py – Load MusicXML files via music21.

Returns:
  - "All parts merged" track (all pitched notes combined, repeats expanded,
    ties skipped) listed first.
  - One track per part.

Timing: music21's secondsMap gives absolute seconds for each note element.
BPM override: inject a MetronomeMark at the start of the stream before
              calling secondsMap.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import NamedTuple

logger = logging.getLogger(__name__)

TrackList = list[tuple[str, list[tuple[float, int]]]]


class RhythmWarning(NamedTuple):
    """A measure whose actual duration does not match the time signature."""
    part_name: str
    measure_number: int
    expected_beats: float
    actual_beats: float


def load_musicxml(
    path: str | Path,
    bpm_override: float = 0,
) -> tuple[TrackList, list[RhythmWarning]]:
    """Load a MusicXML / .mxl file.

    Returns
    -------
    tracks:
        List of ``(display_name, [(time_sec, midi_pitch)])`` sorted by time.
    warnings:
        List of :class:`RhythmWarning` for measures whose lengths mismatch.
    """
    try:
        import music21  # type: ignore  # noqa: F401
        from music21 import converter, stream, tempo as m21tempo, note as m21note, chord as m21chord  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "music21 is required to load MusicXML files: pip install music21"
        ) from exc

    score = converter.parse(str(path))

    # Expand repeats
    try:
        score = score.expandRepeats()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not expand repeats: %s", exc)

    # Apply BPM override
    if bpm_override > 0:
        try:
            mm = m21tempo.MetronomeMark(number=bpm_override)
            for part in score.parts:
                part.insert(0, mm)
        except Exception as exc:  # noqa: BLE001
            logger.warning("BPM override failed: %s", exc)

    all_notes: list[tuple[float, int]] = []
    per_part: list[tuple[str, list[tuple[float, int]]]] = []
    rhythm_warnings: list[RhythmWarning] = []

    for part in score.parts:
        part_name = part.partName or part.id or "Part"
        notes: list[tuple[float, int]] = []

        # Build seconds map
        try:
            smap = part.flatten().secondsMap
        except Exception as exc:  # noqa: BLE001
            logger.warning("secondsMap failed for part %s: %s", part_name, exc)
            continue

        # Collect tied-note IDs to skip
        tied_ids: set[int] = set()
        for n in part.flatten().notes:
            if isinstance(n, m21note.Note):
                if n.tie and n.tie.type in ("continue", "stop"):
                    tied_ids.add(id(n))
            elif isinstance(n, m21chord.Chord):
                for cn in n:
                    if cn.tie and cn.tie.type in ("continue", "stop"):
                        tied_ids.add(id(cn))

        for entry in smap:
            el = entry["element"]
            t: float = entry["offsetSeconds"]
            if isinstance(el, m21note.Note):
                if id(el) in tied_ids:
                    continue
                if el.isRest:
                    continue
                notes.append((t, el.pitch.midi))
            elif isinstance(el, m21chord.Chord):
                for cn in el:
                    if id(cn) in tied_ids:
                        continue
                    notes.append((t, cn.pitch.midi))

        # Rhythm sanity check
        rhythm_warnings.extend(_check_rhythm(part, part_name))

        if notes:
            per_part.append((part_name, sorted(notes)))
            all_notes.extend(notes)

    result: TrackList = []
    if all_notes:
        result.append(("All parts merged", sorted(all_notes)))
    result.extend(per_part)
    return result, rhythm_warnings


def _check_rhythm(part: "stream.Part", part_name: str) -> list[RhythmWarning]:  # type: ignore[name-defined]
    """Check each measure's total duration against the active time signature."""
    warnings: list[RhythmWarning] = []
    try:
        from music21 import meter  # type: ignore
    except ImportError:
        return warnings

    current_ts = meter.TimeSignature("4/4")
    for measure in part.getElementsByClass("Measure"):
        # Update time signature if present in this measure
        ts_list = measure.getElementsByClass(meter.TimeSignature)
        if ts_list:
            current_ts = ts_list[0]

        expected = float(current_ts.barDuration.quarterLength)
        actual = float(measure.duration.quarterLength)
        if abs(actual - expected) > 0.05:
            warnings.append(
                RhythmWarning(
                    part_name=part_name,
                    measure_number=measure.number,
                    expected_beats=expected,
                    actual_beats=actual,
                )
            )
    return warnings
