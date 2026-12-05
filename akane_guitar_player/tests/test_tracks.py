"""Tests for core.tracks track display-name formatting."""
from akane_guitar_player.core.tracks import format_track_names


def test_empty_tracks():
    assert format_track_names("song.musicxml", []) == []


def test_two_hand_piano_names_melody_and_chords():
    merged = [(0.0, 48), (0.0, 72), (0.5, 52), (0.5, 76)]
    upper = [(0.0, 72), (0.5, 76)]
    lower = [(0.0, 48), (0.5, 52)]
    raw = [
        ("All parts merged", merged),
        ("Piano", upper),
        ("Piano", lower),
    ]
    out = format_track_names("C:/music/RiverFlows.musicxml", raw)
    assert out == [
        ("RiverFlows", merged),
        ("RiverFlows_Melody", upper),
        ("RiverFlows_Chords", lower),
    ]


def test_two_hand_reversed_order_detects_higher_pitch_as_melody():
    merged = [(0.0, 40), (0.0, 79)]
    lower = [(0.0, 40), (0.5, 43)]
    upper = [(0.0, 79), (0.5, 81)]
    raw = [
        ("All tracks merged", merged),
        ("Piano", lower),
        ("Piano", upper),
    ]
    out = format_track_names("canon.mid", raw)
    assert [name for name, _ in out] == ["canon", "canon_Melody", "canon_Chords"]
    assert out[1][1] == upper
    assert out[2][1] == lower


def test_single_part_with_merged_header_collapses_to_sheet_name():
    events = [(0.0, 60), (0.5, 62)]
    raw = [("All parts merged", events), ("Piano", events)]
    out = format_track_names("FurElise.pdf", raw)
    assert out == [("FurElise", events)]


def test_single_non_merged_track_uses_sheet_name():
    events = [(0.0, 60)]
    out = format_track_names("solo.wav", [("Audio", events)])
    assert out == [("solo", events)]


def test_three_or_more_parts_disambiguates_duplicate_names():
    merged = [(0.0, 60)]
    p1 = [(0.0, 72)]
    p2 = [(0.0, 60)]
    p3 = [(0.0, 48)]
    raw = [
        ("All parts merged", merged),
        ("Piano", p1),
        ("Piano", p2),
        ("Violin", p3),
    ]
    out = format_track_names("trio.mid", raw)
    assert [name for name, _ in out] == [
        "trio",
        "trio_Piano_1",
        "trio_Piano_2",
        "trio_Violin",
    ]


def test_non_merged_multi_tracks_keeps_sheet_prefix():
    t1 = [(0.0, 70)]
    t2 = [(0.0, 50)]
    out = format_track_names("duet.gp5", [("Lead", t1), ("Bass", t2)])
    assert out == [("duet_Lead", t1), ("duet_Bass", t2)]
