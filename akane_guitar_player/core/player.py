"""
core/player.py – Playback engine.

Runs in a background thread.  UI commands (pause, stop, speed, transpose)
arrive via the public API.  Key presses go through pydirectinput.
Hotkey callbacks must post to the UI's event queue; they must NOT call
player methods directly from the hotkey thread (the player is already
thread-safe for its own API, but GUI updates must stay on the main thread).

Timing strategy:
  Absolute scheduling with time.perf_counter().  Each note's target_time is
  computed as  start_wall + note_time / speed  so that speed changes and
  pauses never cause cumulative drift.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

logger = logging.getLogger(__name__)

# How long to hold each key (seconds).  The game triggers sound on key-down.
KEY_HOLD_S: float = 0.020

# How far ahead we look when checking whether to press a key (seconds).
# If the player thread is a bit behind, we still press the key.
_AHEAD_TOL: float = 0.005

try:
    import pydirectinput as _pdi  # type: ignore

    _PDI_AVAILABLE = True
except ImportError:  # pragma: no cover
    _pdi = None  # type: ignore
    _PDI_AVAILABLE = False
    logger.warning("pydirectinput not found – key presses will be simulated only")


def _press_key(key: str) -> None:
    """Press *key* for KEY_HOLD_S seconds via pydirectinput (or log if unavailable)."""
    if key == "enter":
        key = "return"  # pydirectinput uses 'return' for Enter
    if _PDI_AVAILABLE and _pdi is not None:
        try:
            _pdi.keyDown(key)
            time.sleep(KEY_HOLD_S)
            _pdi.keyUp(key)
        except Exception as exc:  # noqa: BLE001
            logger.error("pydirectinput error on key %r: %s", key, exc)
    else:
        logger.debug("SIMULATED key press: %s", key)
        time.sleep(KEY_HOLD_S)


class Player:
    """Plays a list of ``(time_seconds, keys_list)`` events in a background thread.

    Parameters
    ----------
    events:
        Pre-grouped list of ``(t, [key, ...])`` sorted by *t*.
        Each entry can have multiple keys (chord).
    on_key_press:
        Optional callback ``(keys: list[str], t: float) -> None``
        called on the player thread just before the keys are pressed.
        Use to update the on-screen preview.
    on_finished:
        Called (on player thread) when playback ends naturally.
    """

    def __init__(
        self,
        events: list[tuple[float, list[str]]],
        *,
        on_key_press: Callable[[list[str], float], None] | None = None,
        on_finished: Callable[[], None] | None = None,
    ) -> None:
        self._events = events
        self._on_key_press = on_key_press
        self._on_finished = on_finished

        self._speed: float = 1.0
        self._transpose: int = 0  # semitone offset (not used by Player directly)

        # Playback state (protected by _lock)
        self._lock = threading.Lock()
        self._paused = False
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # starts un-paused

        # Wall time when playback started (adjusted on resume)
        self._start_wall: float = 0.0
        # Song position (seconds at current speed) when pause began
        self._pause_pos: float = 0.0

        self._thread: threading.Thread | None = None
        self._held_keys: set[str] = set()

    # ------------------------------------------------------------------
    # Public API (thread-safe)
    # ------------------------------------------------------------------

    @property
    def speed(self) -> float:
        with self._lock:
            return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        """Change speed mid-song without a position jump."""
        value = max(0.1, min(10.0, value))
        with self._lock:
            if not self._paused:
                # Rebase: keep the current song position but switch rate
                elapsed = time.perf_counter() - self._start_wall
                song_pos = elapsed * self._speed
                self._start_wall = time.perf_counter() - song_pos / value
            self._speed = value

    @property
    def paused(self) -> bool:
        with self._lock:
            return self._paused

    def pause(self) -> None:
        """Pause playback, remembering position."""
        with self._lock:
            if self._paused:
                return
            self._paused = True
            elapsed = time.perf_counter() - self._start_wall
            self._pause_pos = elapsed * self._speed
            self._pause_event.clear()

    def resume(self) -> None:
        """Resume from the paused position."""
        with self._lock:
            if not self._paused:
                return
            self._paused = False
            # Set new start wall so that song_pos == _pause_pos immediately
            self._start_wall = time.perf_counter() - self._pause_pos / self._speed
            self._pause_event.set()

    def stop(self) -> None:
        """Stop playback and release held keys."""
        self._stop_event.set()
        self._pause_event.set()  # unblock if paused
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._release_all_held()

    def start(self, speed: float = 1.0, start_index: int = 0) -> None:
        """Start a new playback thread from *start_index*."""
        self.stop()
        self._stop_event.clear()
        self._paused = False
        self._pause_event.set()
        self._speed = max(0.1, min(10.0, speed))
        self._start_wall = time.perf_counter()
        self._thread = threading.Thread(
            target=self._run,
            args=(start_index,),
            daemon=True,
            name="PlayerThread",
        )
        self._thread.start()

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _run(self, start_index: int) -> None:
        events = self._events[start_index:]
        try:
            for t, keys in events:
                if self._stop_event.is_set():
                    break

                # Wait for un-pause
                self._pause_event.wait()

                if self._stop_event.is_set():
                    break

                # Compute when this note should fire
                with self._lock:
                    spd = self._speed
                    sw = self._start_wall
                target_wall = sw + t / spd

                # Sleep until ~1 ms before target
                now = time.perf_counter()
                sleep_time = target_wall - now - 0.001
                if sleep_time > 0:
                    time.sleep(sleep_time)

                # Busy-wait the last millisecond for precision
                while time.perf_counter() < target_wall:
                    pass

                if self._stop_event.is_set():
                    break

                # Re-check in case speed changed while sleeping
                # (absolute schedule is already correct)
                if self._on_key_press:
                    try:
                        self._on_key_press(keys, t)
                    except Exception as exc:  # noqa: BLE001
                        logger.error("on_key_press callback error: %s", exc)

                for key in keys:
                    self._held_keys.add(key)
                    threading.Thread(
                        target=self._press_and_release,
                        args=(key,),
                        daemon=True,
                    ).start()

        except Exception as exc:  # noqa: BLE001
            logger.error("Player._run error: %s", exc)
        finally:
            self._release_all_held()
            if not self._stop_event.is_set() and self._on_finished:
                try:
                    self._on_finished()
                except Exception as exc:  # noqa: BLE001
                    logger.error("on_finished callback error: %s", exc)

    def _press_and_release(self, key: str) -> None:
        try:
            _press_key(key)
        finally:
            self._held_keys.discard(key)

    def _release_all_held(self) -> None:
        """Safety net: release any keys that may still be held."""
        keys = list(self._held_keys)
        self._held_keys.clear()
        for key in keys:
            k = "return" if key == "enter" else key
            if _PDI_AVAILABLE and _pdi is not None:
                try:
                    _pdi.keyUp(k)
                except Exception:  # noqa: BLE001
                    pass
            logger.debug("Released held key: %s", key)
