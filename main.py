"""
main.py – Entry point for Game Piano Player.

Usage:
    python main.py

Logging is written to logs/app.log (created if absent).
"""
from __future__ import annotations

import logging
import os
import sys
import tkinter as tk
from pathlib import Path

# ---------------------------------------------------------------------------
# Guard stdio under PyInstaller --noconsole (where stdout/stderr are None)
# ---------------------------------------------------------------------------

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# ---------------------------------------------------------------------------
# Logging setup – must happen before any other import from the package
# ---------------------------------------------------------------------------

_BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
_LOG_DIR = _BASE_DIR / "logs"
_LOG_DIR.mkdir(exist_ok=True)

_handlers: list[logging.Handler] = [
    logging.FileHandler(_LOG_DIR / "app.log", encoding="utf-8"),
]
if not getattr(sys, "frozen", False):
    _handlers.append(logging.StreamHandler(sys.stdout))

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s  %(levelname)-8s  %(name)s: %(message)s",
    handlers=_handlers,
)
logger = logging.getLogger("main")


def main() -> None:
    logger.info("Akane Guitar Player starting")
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("akane.guitar.player")
        except Exception:  # noqa: BLE001
            pass
    try:
        from akane_guitar_player.ui.gui import App
    except Exception as exc:
        logging.critical("Failed to import GUI: %s", exc, exc_info=True)
        raise

    root = tk.Tk()
    app = App(root)
    root.mainloop()
    logger.info("Akane Guitar Player exited cleanly")


if __name__ == "__main__":
    main()
