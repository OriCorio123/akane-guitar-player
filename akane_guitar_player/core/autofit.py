"""
core/autofit.py – Suggest the best transpose that keeps the most notes in range.

"In range" means the pitch (after transposing) lies in [LOW, HIGH] without
any octave folding needed. We prefer the shortest transpose (closest to 0).
"""
from __future__ import annotations

from akane_guitar_player.core.mapping import LOW, HIGH


def suggest_transpose(midi_pitches: list[int]) -> int:
    """Return the semitone shift that maximises notes in [LOW, HIGH].

    Searches transpose values from -24 to +24 (inclusive).
    Among equal-scoring candidates, picks the one closest to 0.
    Returns 0 if the list is empty.
    """
    if not midi_pitches:
        return 0

    best_shift = 0
    best_count = -1

    for shift in range(-24, 25):
        count = sum(1 for p in midi_pitches if LOW <= p + shift <= HIGH)
        if count > best_count or (count == best_count and abs(shift) < abs(best_shift)):
            best_count = count
            best_shift = shift

    return best_shift
