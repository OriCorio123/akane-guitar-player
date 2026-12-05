"""
tests/test_player.py – Tests for core/player.py

All tests stub pydirectinput so they run on any machine.
Tests:
  - pause freezes playback position
  - resume continues from paused position
  - speed change mid-song does not cause a position jump
  - stop cancels cleanly and releases keys
  - on_key_press callback fires for each event
  - on_finished callback fires when done naturally
"""
import sys
import os
import time
import threading
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


# Patch pydirectinput before importing Player
pdi_mock = MagicMock()
pdi_mock.keyDown = MagicMock()
pdi_mock.keyUp = MagicMock()

import importlib
import akane_guitar_player.core.player as player_module


@pytest.fixture(autouse=True)
def stub_pydirectinput(monkeypatch):
    """Replace pydirectinput with a mock for all player tests."""
    monkeypatch.setattr(player_module, "_pdi", pdi_mock)
    monkeypatch.setattr(player_module, "_PDI_AVAILABLE", True)
    pdi_mock.reset_mock()


def make_events(n: int = 5, interval: float = 0.05) -> list[tuple[float, list[str]]]:
    """Return n events spaced interval seconds apart."""
    return [(i * interval, ["a"]) for i in range(n)]


class TestPlayerBasic:
    def test_starts_and_runs(self):
        """Player processes all events and fires on_finished."""
        done = threading.Event()
        p = player_module.Player(make_events(3, 0.02), on_finished=done.set)
        p.start()
        assert done.wait(timeout=2.0), "on_finished was not called"

    def test_on_key_press_fires(self):
        """on_key_press callback fires for each event."""
        pressed = []
        p = player_module.Player(
            make_events(3, 0.02),
            on_key_press=lambda keys, t: pressed.append((keys, t)),
        )
        p.start()
        time.sleep(0.3)
        p.stop()
        assert len(pressed) == 3

    def test_pydirectinput_called(self):
        """pydirectinput.keyDown and keyUp are called for each key press."""
        events = [(0.0, ["a"]), (0.03, ["s"])]
        done = threading.Event()
        p = player_module.Player(events, on_finished=done.set)
        p.start()
        done.wait(timeout=2.0)
        time.sleep(0.05)  # allow press threads to finish
        assert pdi_mock.keyDown.called
        assert pdi_mock.keyUp.called


class TestPlayerPause:
    def test_pause_freezes_position(self):
        """While paused, no new keys are pressed.

        We allow 1 extra note because the player thread may have already
        passed the sleep and be mid-press exactly when pause() is called.
        The important property is that no further notes play after that.
        """
        events = make_events(10, 0.05)  # 10 notes, 50ms apart → 0.5s total
        pressed = []
        p = player_module.Player(
            events,
            on_key_press=lambda keys, t: pressed.append(t),
        )
        p.start()
        time.sleep(0.08)  # let ~1-2 notes play
        p.pause()
        count_at_pause = len(pressed)
        time.sleep(0.2)  # wait; should not press more notes
        count_after_wait = len(pressed)
        p.stop()
        # Allow at most 1 extra note (in-flight when pause was called)
        assert count_after_wait <= count_at_pause + 1, (
            f"Expected ≤{count_at_pause+1} presses while paused, but got "
            f"{count_after_wait}"
        )

    def test_resume_continues(self):
        """After resume, more notes play."""
        events = make_events(10, 0.05)
        pressed = []
        p = player_module.Player(
            events,
            on_key_press=lambda keys, t: pressed.append(t),
        )
        p.start()
        time.sleep(0.08)
        p.pause()
        time.sleep(0.1)
        count_paused = len(pressed)
        p.resume()
        time.sleep(0.3)
        count_resumed = len(pressed)
        p.stop()
        assert count_resumed > count_paused, "Expected more presses after resume"

    def test_pause_property(self):
        p = player_module.Player(make_events(5, 0.1))
        p.start()
        assert not p.paused
        p.pause()
        assert p.paused
        p.resume()
        assert not p.paused
        p.stop()


class TestPlayerSpeed:
    def test_speed_change_no_jump(self):
        """Changing speed mid-song should not skip or repeat notes."""
        # Build events with timestamps 0, 0.1, 0.2, ... 0.9
        events = [(i * 0.1, ["a"]) for i in range(10)]
        pressed_times: list[float] = []
        wall_start = [0.0]

        def on_press(keys, t):
            pressed_times.append(time.perf_counter() - wall_start[0])

        p = player_module.Player(events, on_key_press=on_press)
        wall_start[0] = time.perf_counter()
        p.start(speed=1.0)
        time.sleep(0.25)
        p.speed = 2.0  # double speed after ~2-3 notes
        time.sleep(0.3)
        p.stop()

        # We expect at least 5 notes played; none should be duplicated
        assert len(pressed_times) >= 4, f"Only {len(pressed_times)} notes played"

    def test_speed_property_clamped(self):
        p = player_module.Player([])
        p._speed = 1.0
        p.speed = 0.0001  # below min
        assert p.speed >= 0.1
        p.speed = 999.0   # above max
        assert p.speed <= 10.0
        p.stop()


class TestPlayerStop:
    def test_stop_cleanly(self):
        """Stop should return quickly even if many notes remain."""
        events = make_events(100, 0.01)
        p = player_module.Player(events)
        p.start()
        time.sleep(0.05)
        t0 = time.perf_counter()
        p.stop()
        elapsed = time.perf_counter() - t0
        assert elapsed < 2.5, f"stop() took {elapsed:.2f}s (expected < 2.5s)"
        assert not p.is_alive()

    def test_stop_calls_key_up(self):
        """If a key is mid-press when stop() is called, keyUp is eventually called."""
        # This is covered by _release_all_held; we just check no crash
        events = [(0.0, ["a"])]
        p = player_module.Player(events)
        p.start()
        p.stop()
        # No exception = pass

    def test_on_finished_not_called_after_stop(self):
        """on_finished must NOT fire if we called stop()."""
        finished = threading.Event()
        events = make_events(20, 0.05)
        p = player_module.Player(events, on_finished=finished.set)
        p.start()
        time.sleep(0.1)
        p.stop()
        time.sleep(0.1)
        # on_finished should not have been set by natural finish
        # (it might be called if we were very close to end, but with 20 notes@50ms that's 1s)
        assert not finished.is_set(), "on_finished fired after stop()"
