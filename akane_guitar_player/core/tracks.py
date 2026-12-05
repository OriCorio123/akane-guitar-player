"""
core/tracks.py – Track display-name formatting for loaded songs.

Keeps raw loader contracts intact while presenting friendly names in the UI:
  - 2-hand scores (e.g. Piano + Piano):
      <sheet_name>, <sheet_name>_Melody (higher avg pitch), <sheet_name>_Chords (lower avg pitch)
  - 1-part scores:
      <sheet_name>
  - Multi-part (3+) scores:
      <sheet_name>, <sheet_name>_<part_name>, ...
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

TrackList = list[tuple[str, list[tuple[float, int]]]]

_MERGED_NAMES = frozenset({"all parts merged", "all tracks merged"})


def _avg_pitch(events: list[tuple[float, int]]) -> float:
    if not events:
        return 0.0
    return sum(pitch for _t, pitch in events) / len(events)


def format_track_names(path: str | Path, tracks: TrackList) -> TrackList:
    """Rename raw loader tracks using the sheet/file stem."""
    if not tracks:
        return []

    sheet = Path(path).stem or "Song"
    first_name, first_events = tracks[0]

    if first_name.strip().lower() in _MERGED_NAMES:
        sub_tracks = tracks[1:]
        if len(sub_tracks) == 0:
            return [(sheet, first_events)]
        if len(sub_tracks) == 1:
            return [(sheet, first_events)]
        if len(sub_tracks) == 2:
            (_n0, ev0), (_n1, ev1) = sub_tracks
            if _avg_pitch(ev0) >= _avg_pitch(ev1):
                melody_ev, chords_ev = ev0, ev1
            else:
                melody_ev, chords_ev = ev1, ev0
            return [
                (sheet, first_events),
                (f"{sheet}_Melody", melody_ev),
                (f"{sheet}_Chords", chords_ev),
            ]

        # 3+ sub-tracks
        out: TrackList = [(sheet, first_events)]
        counts: Counter[str] = Counter()
        for name, evs in sub_tracks:
            counts[name] += 1
            suffix = f"_{counts[name]}" if sum(1 for n, _ in sub_tracks if n == name) > 1 else ""
            out.append((f"{sheet}_{name}{suffix}", evs))
        return out

    if len(tracks) == 1:
        return [(sheet, first_events)]

    counts = Counter()
    out = []
    for name, evs in tracks:
        counts[name] += 1
        suffix = f"_{counts[name]}" if sum(1 for n, _ in tracks if n == name) > 1 else ""
        out.append((f"{sheet}_{name}{suffix}", evs))
    return out
