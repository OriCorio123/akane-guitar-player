"""
build.py – PyInstaller build script for Game Piano Player.

Usage:
    python build.py

Produces: dist/GamePianoPlayer/ (single-folder build with --uac-admin).

The --uac-admin flag embeds a Windows manifest that requests administrator
privileges at launch. This is required so the app can send keystrokes to
elevated game processes (see README section 8).

Optional dependencies (basic-pitch, homr) are intentionally excluded from
the base build to keep the exe small. The app detects them at runtime and
shows a helpful message if they are missing.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def build() -> None:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name", "GamePianoPlayer",
        "--onedir",          # single folder (not --onefile) so startup is fast
        "--noconsole",       # no console window (GUI app)
        "--noconfirm",       # overwrite previous dist output cleanly
        "--uac-admin",       # request admin at launch (needed for elevated games)
        "--icon", str(HERE / "akane_guitar_player" / "assets" / "guitar.ico"),
        # Data files
        "--add-data", f"{HERE / 'akane_guitar_player' / 'config'};akane_guitar_player/config",
        "--add-data", f"{HERE / 'akane_guitar_player' / 'assets'};akane_guitar_player/assets",
        # music21 hidden imports (music21 uses dynamic loading internally)
        "--hidden-import", "music21",
        "--hidden-import", "music21.stream",
        "--hidden-import", "music21.note",
        "--hidden-import", "music21.chord",
        "--hidden-import", "music21.tempo",
        "--hidden-import", "music21.pitch",
        "--hidden-import", "music21.converter",
        "--hidden-import", "music21.meter",
        "--hidden-import", "music21.tie",
        # mido
        "--hidden-import", "mido",
        "--hidden-import", "mido.backends.rtmidi",
        # pydirectinput / keyboard
        "--hidden-import", "pydirectinput",
        "--hidden-import", "keyboard",
        # pyguitarpro
        "--hidden-import", "guitarpro",
        # tkinterdnd2 (optional drag-and-drop)
        "--hidden-import", "tkinterdnd2",
        # OMR (homr + ONNX runtime + PDF support + RapidOCR)
        "--collect-all", "homr",
        "--collect-all", "onnxruntime",
        "--collect-all", "pypdfium2",
        "--collect-all", "rapidocr",
        "--collect-all", "omegaconf",
        "--hidden-import", "colorlog",
        # Entry point
        str(HERE / "main.py"),
    ]

    print("Running PyInstaller…")
    print(" ".join(cmd))
    result = subprocess.run(cmd, cwd=str(HERE))
    if result.returncode != 0:
        print("\nBuild FAILED")
        sys.exit(result.returncode)
    else:
        print(f"\nBuild succeeded → {HERE / 'dist' / 'GamePianoPlayer'}")


if __name__ == "__main__":
    build()
