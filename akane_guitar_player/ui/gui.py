"""
ui/gui.py – Main Tkinter application window.

Thread safety rule:
  Hotkey callbacks post to self._queue; App._poll() drains it on the main
  thread every 50 ms.  Worker threads (file loading, etc.) also post to
  self._queue or use self._root.after() to trigger UI updates.
"""
from __future__ import annotations

import logging
import os
import queue
import threading
import time
import tkinter as tk
import tkinter.filedialog as tkfiledialog
import tkinter.messagebox as tkmessagebox
import tkinter.ttk as ttk
from pathlib import Path
from typing import Any

from akane_guitar_player.core import mapping
from akane_guitar_player.core.autofit import suggest_transpose
from akane_guitar_player.core.hotkeys import (
    HotkeyValidationError,
    load_hotkeys,
    register_hotkeys,
    unregister_hotkeys,
)
from akane_guitar_player.core.player import Player
from akane_guitar_player.core.settings import load_settings, save_settings
from akane_guitar_player.core.tracks import format_track_names
from akane_guitar_player.ui.theme import (
    FONT_MONO,
    FONT_PIXEL,
    FONT_TITLE,
    FONT_UI,
    FONT_UI_BOLD,
    PALETTE,
    AkaneMascotCard,
    BackdropCanvas,
    BackdropProvider,
    PastelSlider,
    PixelRadioList,
    RoundedBox,
    ThemeAssets,
    apply_titlebar_tint,
    apply_window_icon,
    configure_ttk_styles,
    get_asset_path,
    make_heart_checkbutton,
    make_keycap_images,
    make_retro_button,
)

logger = logging.getLogger(__name__)

TrackList = list[tuple[str, list[tuple[float, int]]]]

# Supported file extensions → loader key
_EXT_MAP = {
    ".mid": "midi",
    ".midi": "midi",
    ".mxl": "musicxml",
    ".musicxml": "musicxml",
    ".xml": "musicxml",
    ".gp3": "guitarpro",
    ".gp4": "guitarpro",
    ".gp5": "guitarpro",
    ".mp3": "audio",
    ".wav": "audio",
    ".flac": "audio",
    ".ogg": "audio",
    ".m4a": "audio",
    ".pdf": "omr",
    ".png": "omr",
    ".jpg": "omr",
    ".jpeg": "omr",
}

_BPM_MIN = 40
_BPM_MAX = 200
_BPM_DEFAULT = 100
_BPM_STEP = 5
_TRANSPOSE_MIN = -24
_TRANSPOSE_MAX = 24
_COUNTDOWN_DEFAULT = 3

# How often the UI queue is polled (ms)
_POLL_MS = 50


def _beep(enabled: bool) -> None:
    """Play a short system beep (Windows) if enabled."""
    if not enabled:
        return
    try:
        import winsound  # type: ignore
        winsound.Beep(880, 80)
    except Exception:  # noqa: BLE001
        pass


class App:
    """Main application window."""

    def __init__(self, root: tk.Tk) -> None:
        self._root = root
        self._root.title("Akane Guitar Player")
        self._root.minsize(1060, 740)

        configure_ttk_styles(self._root)
        self._assets = ThemeAssets()
        apply_window_icon(self._root, self._assets)

        self._settings = load_settings()
        self._queue: queue.Queue[tuple[str, Any]] = queue.Queue()

        # State
        self._tracks: TrackList = []
        self._current_track: list[tuple[float, int]] = []
        self._current_track_name: str = ""
        self._queue_list: list[tuple[str, list[tuple[float, int]]]] = []  # song queue
        self._queue_index: int = 0
        self._play_source: str = "track"  # "track" | "queue"
        self._player: Player | None = None
        self._hotkey_handles: list[object] = []
        self._rhythm_warnings: list[Any] = []

        # Settings variables (tk)
        self._var_transpose = tk.IntVar(value=self._settings.get("transpose", 0))
        try:
            init_bpm = int(round(float(self._settings.get("bpm", _BPM_DEFAULT))))
        except (TypeError, ValueError):
            init_bpm = _BPM_DEFAULT
        init_bpm = max(_BPM_MIN, min(_BPM_MAX, init_bpm))
        self._var_bpm = tk.IntVar(value=init_bpm)
        self._var_countdown = tk.IntVar(value=self._settings.get("countdown", _COUNTDOWN_DEFAULT))
        self._var_melody_only = tk.BooleanVar(value=self._settings.get("melody_only", False))
        self._var_beeps = tk.BooleanVar(value=self._settings.get("beeps_enabled", True))
        self._var_status = tk.StringVar(value="Ready")
        self._var_live_readout = tk.StringVar(value="")
        self._var_tracks_badge = tk.StringVar(value="TRACK LIST")
        self._var_queue_badge = tk.StringVar(value="QUEUE LIST")

        self._build_ui()
        self._update_live_readout()
        self._update_source_badges()
        self._var_bpm.trace_add("write", lambda *_a: self._update_live_readout())
        self._var_transpose.trace_add("write", lambda *_a: self._update_live_readout())

        self._load_hotkeys_safe()
        self._restore_window()
        apply_titlebar_tint(self._root)
        apply_window_icon(self._root, self._assets)
        self._root.after(40, self._backdrop._notify_all)

        self._root.after(_POLL_MS, self._poll)
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Drag-and-drop (best-effort, no crash if not available)
        self._setup_drag_drop()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """Construct all widgets matching the UI_Target.html app window layout."""
        p = PALETTE
        self._backdrop = BackdropProvider(self._root, opacity=0.80)
        self._root.columnconfigure(0, weight=1)
        self._root.rowconfigure(2, weight=1)

        # ── 1. Top toolbar (pink file/queue + blue playback + pink export) ──
        toolbar = BackdropCanvas(self._root, self._backdrop, bg_hex=p["win_bg"], height=44)
        toolbar.grid(row=0, column=0, sticky="ew")

        make_retro_button(
            toolbar, "Load File", self._on_load_file, self._assets,
            icon=self._assets.get("folder"), variant="pink", parent_bg=p["win_bg"],
        ).pack(side="left", padx=(12, 5), pady=8)
        make_retro_button(
            toolbar, "Add to Queue", self._on_add_to_queue, self._assets,
            icon=self._assets.get("plus"), variant="pink", parent_bg=p["win_bg"],
        ).pack(side="left", padx=5, pady=8)
        make_retro_button(
            toolbar, "Clear Queue", self._on_clear_queue, self._assets,
            icon=self._assets.get("clear"), variant="pink", parent_bg=p["win_bg"],
        ).pack(side="left", padx=5, pady=8)

        tk.Frame(toolbar, width=2, height=22, bg="#b8c4f0").pack(side="left", padx=8, pady=8)

        make_retro_button(
            toolbar, "Play", self._toggle_play_pause, self._assets,
            icon=self._assets.get("play"), variant="blue", parent_bg=p["win_bg"],
        ).pack(side="left", padx=5, pady=8)
        make_retro_button(
            toolbar, "Pause", self._toggle_play_pause, self._assets,
            icon=self._assets.get("pause"), variant="blue", parent_bg=p["win_bg"],
        ).pack(side="left", padx=5, pady=8)
        make_retro_button(
            toolbar, "Stop", self._stop_playback, self._assets,
            icon=self._assets.get("stop"), variant="blue", parent_bg=p["win_bg"],
        ).pack(side="left", padx=5, pady=8)
        make_retro_button(
            toolbar, "Restart", self._restart_playback, self._assets,
            icon=self._assets.get("restart"), variant="blue", parent_bg=p["win_bg"],
        ).pack(side="left", padx=5, pady=8)

        tk.Frame(toolbar, width=2, height=22, bg="#b8c4f0").pack(side="left", padx=8, pady=8)

        make_retro_button(
            toolbar, "Export MIDI", self._on_export_midi, self._assets,
            icon=self._assets.get("export_midi"), variant="pink", parent_bg=p["win_bg"],
        ).pack(side="left", padx=5, pady=8)
        make_retro_button(
            toolbar, "Export MusicXML", self._on_export_xml, self._assets,
            icon=self._assets.get("export_xml"), variant="pink", parent_bg=p["win_bg"],
        ).pack(side="left", padx=(5, 12), pady=8)

        # Divider below toolbar
        tk.Frame(self._root, height=1, bg=p["toolbar_div"]).grid(row=1, column=0, sticky="ew")

        # ── 2. Window body ──────────────────────────────────────────────────
        body = BackdropCanvas(self._root, self._backdrop, bg_hex=p["win_bg"], width=1040, height=580)
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)

        # ── 2A. Middle-top split: Options (left) + Key Preview & Mascot (right) ──
        top_split = BackdropCanvas(body, self._backdrop, bg_hex=p["win_bg"], width=1010, height=186)
        top_split.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 10))
        top_split.columnconfigure(0, weight=1)
        top_split.columnconfigure(1, weight=0)

        # Left: Options (2x2 gradient sliders + heart checkboxes + Auto-fit)
        opts_col = tk.Frame(top_split, bg=p["win_bg"])
        opts_col.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        opts_col.columnconfigure(0, weight=1)
        opts_col.columnconfigure(1, weight=1)

        opts_hdr = tk.Frame(opts_col, bg=p["win_bg"])
        opts_hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        tk.Label(opts_hdr, text="Options", bg=p["win_bg"], fg=p["text"], font=FONT_TITLE).pack(side="left")
        tk.Label(
            opts_hdr, text="PIXEL SYNTH TUNING", bg=p["win_bg"], fg=p["text_soft"], font=FONT_PIXEL
        ).pack(side="right")

        PastelSlider(
            opts_col,
            "Transpose (st):",
            self._var_transpose,
            from_=_TRANSPOSE_MIN,
            to=_TRANSPOSE_MAX,
            step=1,
            thumb_glyph="★",
            fmt=lambda v: f"{int(round(v)):+d}",
        ).grid(row=1, column=0, sticky="ew", padx=(0, 12), pady=(0, 8))

        PastelSlider(
            opts_col,
            "BPM:",
            self._var_bpm,
            from_=_BPM_MIN,
            to=_BPM_MAX,
            step=_BPM_STEP,
            thumb_glyph="♥",
            fmt=lambda v: f"{int(round(v))}",
            on_change=self._on_bpm_slider,
        ).grid(row=1, column=1, sticky="ew", pady=(0, 8))

        PastelSlider(
            opts_col,
            "Countdown (s):",
            self._var_countdown,
            from_=0,
            to=10,
            step=1,
            thumb_glyph="♪",
            fmt=lambda v: f"{int(round(v))}s",
        ).grid(row=2, column=0, sticky="ew", padx=(0, 12), pady=(0, 8))

        autofit_row = tk.Frame(opts_col, bg=p["win_bg"])
        autofit_row.grid(row=2, column=1, sticky="sw", pady=(0, 10))
        make_retro_button(
            autofit_row, "Auto-fit Transpose", self._on_autofit, self._assets,
            icon=self._assets.get("target"), variant="pink", parent_bg=p["win_bg"],
        ).pack(side="left")

        chk_row = tk.Frame(opts_col, bg=p["win_bg"])
        chk_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 2))
        make_heart_checkbutton(
            chk_row, "Melody only (highest note)", self._var_melody_only, self._assets
        ).pack(side="left", padx=(0, 16))
        make_heart_checkbutton(
            chk_row, "Audio beeps on hotkeys", self._var_beeps, self._assets
        ).pack(side="left")

        # Right: Key Preview (3x12 real game keys) + static PixelArtAkane Avatar Card
        kp_col = BackdropCanvas(top_split, self._backdrop, bg_hex=p["win_bg"], width=558, height=154)
        kp_col.grid(row=0, column=1, sticky="n")

        kp_hdr = BackdropCanvas(kp_col, self._backdrop, bg_hex=p["win_bg"], width=558, height=22)
        kp_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(kp_hdr, text="Key Preview", bg=p["win_bg"], fg=p["text"], font=FONT_TITLE).pack(side="left")

        kp_well = RoundedBox(
            kp_col,
            fill_stops=[(0.0, p["key_well_top"]), (1.0, p["key_well_bot"])],
            border_color=p["win_border"],
            inner_hi=p["key_well_hi"],
            inner_lo=p["key_well_lo"],
            outer_bg=p["win_bg"],
            radius=10,
            border_width=2,
            pad_x=12,
            pad_y=10,
            width=558,
            height=126,
            backdrop=self._backdrop,
            backdrop_inside=False,
        )
        kp_well.pack()

        self._key_preview = KeyPreview(kp_well.body)
        self._key_preview.pack(side="left", padx=(0, 10))

        self._mascot = AkaneMascotCard(kp_well.body)
        self._mascot.pack(side="right", anchor="center")

        # ── 2B. Full-width Tracks scrollbox ──────────────────────────────────
        tracks_section = BackdropCanvas(body, self._backdrop, bg_hex=p["win_bg"], width=1010, height=152)
        tracks_section.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 10))
        tracks_section.columnconfigure(0, weight=1)

        tracks_hdr = BackdropCanvas(tracks_section, self._backdrop, bg_hex=p["win_bg"], width=1010, height=22)
        tracks_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        tk.Label(tracks_hdr, text="Tracks", bg=p["win_bg"], fg=p["text"], font=FONT_TITLE).pack(side="left")
        self._tracks_badge_lbl = tk.Label(
            tracks_hdr,
            textvariable=self._var_tracks_badge,
            bg=p["win_bg"],
            fg=p["text_soft"],
            font=FONT_PIXEL,
        )
        self._tracks_badge_lbl.pack(side="right")

        tracks_box = RoundedBox(
            tracks_section,
            fill_stops=[(0.0, p["cream"]), (1.0, p["cream"])],
            border_color=p["win_border"],
            inner_hi="#ffffff",
            inner_lo="#c5d0f2",
            outer_bg=p["win_bg"],
            radius=7,
            border_width=2,
            pad_x=7,
            pad_y=6,
            height=124,
            backdrop=self._backdrop,
            backdrop_inside=True,
        )
        tracks_box.grid(row=1, column=0, sticky="ew")
        tracks_box.body.columnconfigure(0, weight=1)
        tracks_box.body.rowconfigure(0, weight=1)

        self._track_listbox = PixelRadioList(
            tracks_box.body,
            self._assets,
            mode="track",
            height_px=110,
            empty_text="No tracks loaded yet — click Load File to import! 🎀",
            backdrop=self._backdrop,
        )
        self._track_listbox.grid(row=0, column=0, sticky="nsew")
        self._track_listbox.bind("<<ListboxSelect>>", self._on_track_select)

        # Rhythm warnings (hidden until MusicXML/OMR warnings exist, row 2)
        self._warn_frame = RoundedBox(
            body,
            fill_stops=[(0.0, p["warn_bg"]), (1.0, p["warn_bg"])],
            border_color=p["pink_border"],
            glow_color=p["pink_ring"],
            outer_bg=p["win_bg"],
            radius=7,
            border_width=2,
            pad_x=9,
            pad_y=6,
            height=88,
            backdrop=self._backdrop,
            backdrop_inside=False,
        )
        self._warn_frame.body.columnconfigure(0, weight=1)
        tk.Label(
            self._warn_frame.body,
            text="⚠ Rhythm warnings",
            bg=p["warn_bg"],
            fg=p["pink_deep"],
            font=FONT_UI_BOLD,
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 2))
        self._warn_text = tk.Text(
            self._warn_frame.body,
            height=3,
            state="disabled",
            font=FONT_MONO,
            wrap="none",
            bg=p["warn_bg"],
            fg=p["text"],
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        self._warn_text.grid(row=1, column=0, sticky="ew")
        sb2 = ttk.Scrollbar(self._warn_frame.body, orient="vertical", command=self._warn_text.yview)
        sb2.grid(row=1, column=1, sticky="ns", padx=(4, 0))
        self._warn_text.configure(yscrollcommand=sb2.set)

        # ── 2C. Bottom Song Queue (rounded pink-accent inset scrollbox) ──────
        q_section = BackdropCanvas(body, self._backdrop, bg_hex=p["win_bg"], width=1010, height=168)
        q_section.grid(row=3, column=0, sticky="nsew", padx=14)
        q_section.columnconfigure(0, weight=1)
        q_section.rowconfigure(1, weight=1)

        q_hdr = BackdropCanvas(q_section, self._backdrop, bg_hex=p["win_bg"], width=1010, height=22)
        q_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        tk.Label(q_hdr, text="Song Queue", bg=p["win_bg"], fg=p["text"], font=FONT_TITLE).pack(side="left")
        self._queue_badge_lbl = tk.Label(
            q_hdr,
            textvariable=self._var_queue_badge,
            bg=p["win_bg"],
            fg=p["text_soft"],
            font=FONT_PIXEL,
        )
        self._queue_badge_lbl.pack(side="right")

        q_box = RoundedBox(
            q_section,
            fill_stops=[(0.0, p["cream"]), (1.0, p["cream"])],
            border_color=p["pink_border"],
            glow_color=p["pink_ring"],
            inner_lo="#e6cbe0",
            outer_bg=p["win_bg"],
            radius=7,
            border_width=2,
            pad_x=8,
            pad_y=7,
            height=140,
            backdrop=self._backdrop,
            backdrop_inside=True,
        )
        q_box.grid(row=1, column=0, sticky="nsew")
        q_box.body.columnconfigure(0, weight=1)
        q_box.body.rowconfigure(0, weight=1)

        self._queue_listbox = PixelRadioList(
            q_box.body,
            self._assets,
            mode="queue",
            height_px=124,
            empty_text="Queue is empty — select a track & click Add to Queue ♡",
            default_tag="QUEUED",
            backdrop=self._backdrop,
        )
        self._queue_listbox.grid(row=0, column=0, sticky="nsew")
        self._queue_listbox.bind("<<ListboxSelect>>", self._on_queue_select)

        # ── 2D. Queue reorder buttons + live status readout ──────────────────
        btn_row = BackdropCanvas(body, self._backdrop, bg_hex=p["win_bg"], width=1010, height=30)
        btn_row.grid(row=4, column=0, sticky="ew", padx=14, pady=(8, 10))

        make_retro_button(
            btn_row, "Up", self._queue_move_up, self._assets,
            icon=self._assets.get("up"), variant="pink", parent_bg=p["win_bg"], padx=9, height=26,
        ).pack(side="left", padx=(0, 6))
        make_retro_button(
            btn_row, "Down", self._queue_move_down, self._assets,
            icon=self._assets.get("down"), variant="pink", parent_bg=p["win_bg"], padx=9, height=26,
        ).pack(side="left", padx=(0, 6))
        make_retro_button(
            btn_row, "Remove", self._queue_remove, self._assets,
            icon=self._assets.get("remove"), variant="pink", parent_bg=p["win_bg"], padx=9, height=26,
        ).pack(side="left")

        tk.Label(
            btn_row,
            textvariable=self._var_live_readout,
            bg=p["win_bg"],
            fg=p["text_soft"],
            font=FONT_UI_BOLD,
        ).pack(side="right")

        # ── 3. Bottom rounded recessed status bar with pixel star ────────────
        status_wrap = BackdropCanvas(self._root, self._backdrop, bg_hex=p["win_bg"], height=44)
        status_wrap.grid(row=3, column=0, sticky="ew")
        status_wrap.columnconfigure(0, weight=1)

        status_bar = RoundedBox(
            status_wrap,
            fill_stops=[(0.0, p["status_bg"]), (1.0, p["status_bg"])],
            border_color=p["border_mid"],
            inner_hi="#ffffff",
            inner_lo="#b6c2ed",
            outer_bg=p["win_bg"],
            radius=6,
            border_width=1,
            pad_x=10,
            pad_y=5,
            height=30,
            backdrop=self._backdrop,
            backdrop_inside=True,
        )
        status_bar.grid(row=0, column=0, sticky="ew", padx=10, pady=7)

        tk.Label(
            status_bar.body,
            textvariable=self._var_status,
            bg=p["status_bg"],
            fg=p["text"],
            font=FONT_UI,
            anchor="w",
        ).pack(side="left")

        star_icon = self._assets.get("star")
        if star_icon is not None:
            tk.Label(status_bar.body, image=star_icon, bg=p["status_bg"]).pack(side="left", padx=(6, 0))

        # Pixel resize grip dots on right
        grip = tk.Canvas(status_bar.body, width=12, height=12, bg=p["status_bg"], highlightthickness=0)
        grip.pack(side="right", padx=(8, 0))
        for gx, gy in ((8, 2), (5, 5), (8, 5), (2, 8), (5, 8), (8, 8)):
            grip.create_rectangle(gx, gy, gx + 2, gy + 2, fill=p["border_mid"], outline="")

        tk.Label(
            status_bar.body,
            textvariable=self._var_live_readout,
            bg=p["status_bg"],
            fg=p["text_soft"],
            font=FONT_PIXEL,
        ).pack(side="right")

        # ── Mini overlay (always-on-top, optional) ────────────────────
        self._overlay: MiniOverlay | None = None

    def _on_bpm_slider(self, val: float) -> None:
        """Apply live BPM changes from the slider while playing."""
        if self._player and self._player.is_alive():
            self._player.speed = val / float(_BPM_DEFAULT)

    def _update_live_readout(self) -> None:
        try:
            bpm = int(round(float(self._var_bpm.get())))
        except Exception:
            bpm = _BPM_DEFAULT
        try:
            tr = int(self._var_transpose.get())
        except Exception:
            tr = 0
        self._var_live_readout.set(f"{bpm} BPM  •  {tr:+d} st ♪")

    def _update_source_badges(self) -> None:
        """Update header badges so it is clear whether Track or Queue will play."""
        p = PALETTE
        has_track = bool(self._tracks and self._track_listbox.curselection())
        has_queue = bool(self._queue_list and self._queue_listbox.curselection())
        if self._play_source == "queue" and has_queue:
            self._var_tracks_badge.set("TRACK LIST")
            self._tracks_badge_lbl.configure(fg=p["text_soft"])
            self._var_queue_badge.set("★ ACTIVE • QUEUE")
            self._queue_badge_lbl.configure(fg=p["pink_deep"])
        elif has_track:
            self._var_tracks_badge.set("★ ACTIVE • TRACK")
            self._tracks_badge_lbl.configure(fg=p["pink_deep"])
            self._var_queue_badge.set("QUEUE LIST")
            self._queue_badge_lbl.configure(fg=p["text_soft"])
        else:
            self._var_tracks_badge.set("TRACK LIST")
            self._tracks_badge_lbl.configure(fg=p["text_soft"])
            self._var_queue_badge.set("QUEUE LIST")
            self._queue_badge_lbl.configure(fg=p["text_soft"])

    # ------------------------------------------------------------------
    # Hotkeys
    # ------------------------------------------------------------------

    def _load_hotkeys_safe(self) -> None:
        """Load hotkeys.json and register them; show a friendly error on failure."""
        try:
            self._hotkeys = load_hotkeys()
        except HotkeyValidationError as exc:
            tkmessagebox.showwarning(
                "Hotkey Configuration Error",
                f"hotkeys.json has problems:\n\n{exc}\n\n"
                "Default hotkeys will be used.",
            )
            from akane_guitar_player.core.hotkeys import DEFAULT_HOTKEYS
            self._hotkeys = dict(DEFAULT_HOTKEYS)

        callbacks = {
            "play_pause": lambda: self._post("play_pause"),
            "stop": lambda: self._post("stop"),
            "restart": lambda: self._post("restart"),
            "next_song": lambda: self._post("next_song"),
            "prev_song": lambda: self._post("prev_song"),
            "speed_up": lambda: self._post("speed_up"),
            "speed_down": lambda: self._post("speed_down"),
            "transpose_up": lambda: self._post("transpose_up"),
            "transpose_down": lambda: self._post("transpose_down"),
            "melody_only": lambda: self._post("melody_only"),
            "toggle_overlay": lambda: self._post("toggle_overlay"),
        }
        try:
            self._hotkey_handles = register_hotkeys(self._hotkeys, callbacks)
        except ImportError as exc:
            tkmessagebox.showwarning("Global hotkeys unavailable", str(exc))
            self._hotkey_handles = []

    # ------------------------------------------------------------------
    # Queue (thread-safe posting from hotkey / worker threads)
    # ------------------------------------------------------------------

    def _post(self, action: str, data: Any = None) -> None:
        """Post an action to the main-thread queue."""
        self._queue.put((action, data))

    def _poll(self) -> None:
        """Drain the queue on the main thread."""
        try:
            while True:
                action, data = self._queue.get_nowait()
                self._handle_action(action, data)
        except queue.Empty:
            pass
        self._root.after(_POLL_MS, self._poll)

    def _handle_action(self, action: str, data: Any) -> None:  # noqa: C901
        """Dispatch a queued action on the main thread."""
        beep = bool(self._hotkeys.get("beeps_enabled", True)) and self._var_beeps.get()
        if action == "play_pause":
            _beep(beep)
            self._toggle_play_pause()
        elif action == "stop":
            _beep(beep)
            self._stop_playback()
        elif action == "restart":
            _beep(beep)
            self._restart_playback()
        elif action == "next_song":
            _beep(beep)
            self._next_song()
        elif action == "prev_song":
            _beep(beep)
            self._prev_song()
        elif action == "speed_up":
            _beep(beep)
            self._adjust_bpm(_BPM_STEP)
        elif action == "speed_down":
            _beep(beep)
            self._adjust_bpm(-_BPM_STEP)
        elif action == "transpose_up":
            _beep(beep)
            self._adjust_transpose(1)
        elif action == "transpose_down":
            _beep(beep)
            self._adjust_transpose(-1)
        elif action == "melody_only":
            _beep(beep)
            self._var_melody_only.set(not self._var_melody_only.get())
        elif action == "toggle_overlay":
            _beep(beep)
            self._toggle_overlay()
        elif action == "set_status":
            self._var_status.set(str(data))
        elif action == "load_done":
            self._on_load_done(data)
        elif action == "load_error":
            self._on_load_error(str(data))
        elif action == "playback_finished":
            self._on_playback_finished()
        elif action == "key_press":
            keys, t = data
            self._key_preview.highlight(keys)

    # ------------------------------------------------------------------
    # File loading
    # ------------------------------------------------------------------

    def _on_load_file(self) -> None:
        last_folder = self._settings.get("last_folder", "")
        path = tkfiledialog.askopenfilename(
            title="Load song file",
            initialdir=last_folder or os.path.expanduser("~"),
            filetypes=[
                ("All supported", "*.mid *.midi *.mxl *.musicxml *.xml *.gp3 *.gp4 *.gp5 "
                 "*.mp3 *.wav *.flac *.ogg *.m4a *.pdf *.png *.jpg *.jpeg"),
                ("MIDI", "*.mid *.midi"),
                ("MusicXML", "*.mxl *.musicxml *.xml"),
                ("Guitar Pro", "*.gp3 *.gp4 *.gp5"),
                ("Audio", "*.mp3 *.wav *.flac *.ogg *.m4a"),
                ("Sheet image / PDF", "*.pdf *.png *.jpg *.jpeg"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        self._settings["last_folder"] = str(Path(path).parent)
        self._var_status.set(f"Loading {Path(path).name}…")
        threading.Thread(target=self._load_worker, args=(path,), daemon=True).start()

    def _load_worker(self, path: str) -> None:
        """Run in a worker thread; posts result back to main thread."""
        try:
            tracks, warnings = _load_file(path, bpm_override=float(_BPM_DEFAULT))
            tracks = format_track_names(path, tracks)
            self._post("load_done", (path, tracks, warnings))
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to load %s", path)
            self._post("load_error", f"Could not load file:\n{exc}")

    def _on_load_done(self, payload: tuple) -> None:
        path, tracks, warnings = payload
        if not tracks:
            tkmessagebox.showwarning("No notes found", f"No notes were found in:\n{path}")
            self._var_status.set("No notes found")
            return

        self._tracks = tracks
        self._rhythm_warnings = warnings
        self._track_listbox.delete(0, "end")
        for idx, (name, evs) in enumerate(tracks):
            tag = "ALL" if idx == 0 and len(tracks) > 1 else f"{len(evs)} ♪"
            self._track_listbox.insert("end", name, tag=tag)
        self._track_listbox.selection_set(0)
        self._on_track_select()

        # Show rhythm warnings
        self._show_rhythm_warnings(warnings)
        self._var_status.set(f"Loaded: {Path(path).name}  ({len(tracks)} track(s))")

    def _on_load_error(self, msg: str) -> None:
        tkmessagebox.showerror("Load error", msg)
        self._var_status.set("Load failed")

    def _show_rhythm_warnings(self, warnings: list) -> None:
        """Display rhythm warnings if any."""
        self._warn_text.configure(state="normal")
        self._warn_text.delete("1.0", "end")
        if warnings:
            for w in warnings:
                self._warn_text.insert(
                    "end",
                    f"Part: {w.part_name}  Measure {w.measure_number}: "
                    f"expected {w.expected_beats:.2g}♩, got {w.actual_beats:.2g}♩\n",
                )
            self._warn_frame.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        else:
            self._warn_frame.grid_remove()
        self._warn_text.configure(state="disabled")

    # ------------------------------------------------------------------
    # Track selection
    # ------------------------------------------------------------------

    def _on_track_select(self, _event: Any = None) -> None:
        sel = self._track_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self._tracks):
            name, events = self._tracks[idx]
            self._current_track = events
            self._current_track_name = name
            self._play_source = "track"
            self._queue_listbox.clear_selection()
            self._update_source_badges()

    def _on_queue_select(self, _event: Any = None) -> None:
        sel = self._queue_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self._queue_list):
            self._queue_index = idx
            self._play_source = "queue"
            self._track_listbox.clear_selection()
            self._update_source_badges()

    # ------------------------------------------------------------------
    # Queue management
    # ------------------------------------------------------------------

    def _on_add_to_queue(self) -> None:
        sel = self._track_listbox.curselection()
        if not sel:
            tkmessagebox.showinfo("No track selected", "Select a track first.")
            return
        name, events = self._tracks[sel[0]]
        self._queue_list.append((name, events))
        self._queue_listbox.insert("end", name, tag=f"{len(events)} ♪")
        self._var_status.set(f"Added '{name}' to queue ({len(self._queue_list)} items)")

    def _on_clear_queue(self) -> None:
        self._queue_list.clear()
        self._queue_index = 0
        self._queue_listbox.delete(0, "end")
        self._play_source = "track"
        if self._tracks:
            self._track_listbox.selection_set(0)
            self._on_track_select()
        else:
            self._update_source_badges()
        self._var_status.set("Queue cleared")

    def _queue_move_up(self) -> None:
        sel = self._queue_listbox.curselection()
        if not sel or sel[0] == 0:
            return
        i = sel[0]
        self._queue_list[i - 1], self._queue_list[i] = self._queue_list[i], self._queue_list[i - 1]
        self._queue_index = i - 1
        self._play_source = "queue"
        self._track_listbox.clear_selection()
        self._refresh_queue_listbox(i - 1)
        self._update_source_badges()

    def _queue_move_down(self) -> None:
        sel = self._queue_listbox.curselection()
        if not sel or sel[0] >= len(self._queue_list) - 1:
            return
        i = sel[0]
        self._queue_list[i], self._queue_list[i + 1] = self._queue_list[i + 1], self._queue_list[i]
        self._queue_index = i + 1
        self._play_source = "queue"
        self._track_listbox.clear_selection()
        self._refresh_queue_listbox(i + 1)
        self._update_source_badges()

    def _queue_remove(self) -> None:
        sel = self._queue_listbox.curselection()
        if not sel:
            return
        i = sel[0]
        self._queue_list.pop(i)
        if self._queue_list:
            new_idx = min(i, len(self._queue_list) - 1)
            self._queue_index = new_idx
            self._play_source = "queue"
            self._track_listbox.clear_selection()
            self._refresh_queue_listbox(new_idx)
        else:
            self._queue_index = 0
            self._refresh_queue_listbox(None)
            self._play_source = "track"
            if self._tracks:
                self._track_listbox.selection_set(0)
                self._on_track_select()
                return
        self._update_source_badges()

    def _refresh_queue_listbox(self, select_idx: int | None = None) -> None:
        self._queue_listbox.delete(0, "end")
        for name, evs in self._queue_list:
            self._queue_listbox.insert("end", name, tag=f"{len(evs)} ♪")
        if select_idx is not None and 0 <= select_idx < len(self._queue_list):
            self._queue_listbox.selection_set(select_idx)

    # ------------------------------------------------------------------
    # Playback
    # ------------------------------------------------------------------

    def _build_events(
        self, track: list[tuple[float, int]]
    ) -> list[tuple[float, list[str]]]:
        """Convert raw (time, midi) pairs to (time, [key, ...]) grouped events.

        Applies: transpose, octave folding, melody-only, chord grouping.
        """
        transpose = self._var_transpose.get()
        melody_only = self._var_melody_only.get()

        # Transpose + fold
        pitched: list[tuple[float, int]] = []
        for t, midi in track:
            midi_t = mapping.fit_note(midi + transpose)
            pitched.append((t, midi_t))

        # Group by timestamp (chord = same time)
        from collections import defaultdict
        groups: dict[float, list[int]] = defaultdict(list)
        for t, midi in pitched:
            groups[t].append(midi)

        events: list[tuple[float, list[str]]] = []
        for t in sorted(groups):
            pitches = groups[t]
            if melody_only:
                pitches = [max(pitches)]
            keys = [mapping.KEYS[p - mapping.LOW] for p in pitches]
            events.append((t, keys))

        return events

    def _toggle_play_pause(self) -> None:
        if self._player and self._player.is_alive():
            if self._player.paused:
                self._player.resume()
                self._var_status.set("▶ Playing…")
            else:
                self._player.pause()
                self._var_status.set("⏸ Paused")
        else:
            self._start_playback()

    def _on_stop(self) -> None:
        self._stop_playback()

    def _on_restart(self) -> None:
        self._restart_playback()

    def _start_playback(self) -> None:
        events = self._get_active_events()
        if not events:
            tkmessagebox.showinfo("No track", "Load a file and select a track first.")
            return

        countdown = self._var_countdown.get()
        speed = float(self._var_bpm.get()) / float(_BPM_DEFAULT)

        def _launch() -> None:
            if countdown > 0:
                for i in range(countdown, 0, -1):
                    self._post("set_status", f"Starting in {i}…")
                    _beep(self._var_beeps.get())
                    time.sleep(1)

            built = self._build_events(events)
            if not built:
                self._post("set_status", "No notes after processing")
                return

            self._player = Player(
                built,
                on_key_press=lambda keys, t: self._post("key_press", (keys, t)),
                on_finished=lambda: self._post("playback_finished"),
            )
            self._player.start(speed=speed)
            self._post("set_status", "▶ Playing…")

        threading.Thread(target=_launch, daemon=True).start()

    def _get_active_events(self) -> list[tuple[float, int]]:
        """Return the current track events (from active radio source: Track or Queue)."""
        if self._play_source == "queue":
            if self._queue_list:
                idx = max(0, min(self._queue_index, len(self._queue_list) - 1))
                self._queue_index = idx
                _name, events = self._queue_list[idx]
                return events
            return []
        return self._current_track

    def _stop_playback(self) -> None:
        if self._player:
            self._player.stop()
        self._var_status.set("⏹ Stopped")

    def _restart_playback(self) -> None:
        self._stop_playback()
        self._start_playback()

    def _on_playback_finished(self) -> None:
        """Called when player finishes naturally → auto-advance queue if playing from queue."""
        if (
            self._play_source == "queue"
            and self._queue_list
            and self._queue_index < len(self._queue_list) - 1
        ):
            self._queue_index += 1
            self._queue_listbox.selection_set(self._queue_index)
            self._track_listbox.clear_selection()
            self._update_source_badges()
            self._start_playback()
        else:
            self._var_status.set("✓ Done")

    def _next_song(self) -> None:
        if not self._queue_list:
            return
        self._stop_playback()
        self._play_source = "queue"
        self._queue_index = min(self._queue_index + 1, len(self._queue_list) - 1)
        self._queue_listbox.selection_set(self._queue_index)
        self._track_listbox.clear_selection()
        self._update_source_badges()
        self._start_playback()

    def _prev_song(self) -> None:
        if not self._queue_list:
            return
        self._stop_playback()
        self._play_source = "queue"
        self._queue_index = max(self._queue_index - 1, 0)
        self._queue_listbox.selection_set(self._queue_index)
        self._track_listbox.clear_selection()
        self._update_source_badges()
        self._start_playback()

    def _adjust_bpm(self, delta: int) -> None:
        new = max(_BPM_MIN, min(_BPM_MAX, int(round(self._var_bpm.get())) + delta))
        self._var_bpm.set(new)
        if self._player and self._player.is_alive():
            self._player.speed = new / float(_BPM_DEFAULT)
        self._var_status.set(f"BPM: {new}")

    def _adjust_transpose(self, delta: int) -> None:
        new = max(_TRANSPOSE_MIN, min(_TRANSPOSE_MAX, self._var_transpose.get() + delta))
        self._var_transpose.set(new)
        self._var_status.set(f"Transpose: {new:+d} st")

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def _on_export_midi(self) -> None:
        self._export("midi")

    def _on_export_xml(self) -> None:
        self._export("musicxml")

    def _export(self, fmt: str) -> None:
        events = self._get_active_events()
        if not events:
            tkmessagebox.showinfo("Nothing to export", "Load a track first.")
            return

        ext = ".mid" if fmt == "midi" else ".musicxml"
        path = tkfiledialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[("MIDI", "*.mid")] if fmt == "midi" else [("MusicXML", "*.musicxml")],
        )
        if not path:
            return

        # Apply transpose + folding + active BPM scaling
        transpose = self._var_transpose.get()
        bpm = float(self._var_bpm.get())
        time_scale = float(_BPM_DEFAULT) / bpm
        processed: list[tuple[float, int]] = [
            (t * time_scale, mapping.fit_note(midi + transpose)) for t, midi in events
        ]

        try:
            from akane_guitar_player.loaders.export import export_midi, export_musicxml
            if fmt == "midi":
                export_midi(processed, path, bpm=bpm)
            else:
                export_musicxml(processed, path, bpm=bpm)
            self._var_status.set(f"Exported → {Path(path).name}")
        except ImportError as exc:
            tkmessagebox.showerror("Export error", str(exc))
        except Exception as exc:  # noqa: BLE001
            logger.exception("Export failed")
            tkmessagebox.showerror("Export error", str(exc))

    # ------------------------------------------------------------------
    # Auto-fit transpose
    # ------------------------------------------------------------------

    def _on_autofit(self) -> None:
        events = self._get_active_events()
        if not events:
            tkmessagebox.showinfo("No track", "Load a track first.")
            return
        pitches = [midi for _t, midi in events]
        best = suggest_transpose(pitches)
        msg = (
            f"Best transpose: {best:+d} semitones\n"
            f"({sum(1 for p in pitches if mapping.LOW <= p + best <= mapping.HIGH)} / "
            f"{len(pitches)} notes in range without folding)\n\n"
            "Apply this transpose?"
        )
        if tkmessagebox.askyesno("Auto-fit Transpose", msg):
            self._var_transpose.set(best)

    # ------------------------------------------------------------------
    # Mini overlay
    # ------------------------------------------------------------------

    def _toggle_overlay(self) -> None:
        if self._overlay and self._overlay.winfo_exists():
            self._overlay.destroy()
            self._overlay = None
        else:
            self._overlay = MiniOverlay(self._root, self)

    def update_overlay(self) -> None:
        """Call periodically to push state to the overlay."""
        if self._overlay and self._overlay.winfo_exists():
            if self._play_source == "queue" and self._queue_list:
                idx = max(0, min(self._queue_index, len(self._queue_list) - 1))
                song = self._queue_list[idx][0]
            else:
                song = self._current_track_name or "—"
            self._overlay.update_state(
                song=song,
                state="Paused" if (self._player and self._player.paused) else
                      "Playing" if (self._player and self._player.is_alive()) else "Stopped",
                bpm=int(round(self._var_bpm.get())),
                transpose=self._var_transpose.get(),
            )

    # ------------------------------------------------------------------
    # Drag and drop
    # ------------------------------------------------------------------

    def _setup_drag_drop(self) -> None:
        """Try to set up TkDnD drag-and-drop (best-effort)."""
        try:
            from tkinterdnd2 import DND_FILES, TkDnD  # type: ignore  # noqa: F401
            self._root.drop_target_register(DND_FILES)
            self._root.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass  # TkDnD not installed; drag-and-drop silently disabled

    def _on_drop(self, event: Any) -> None:
        path = event.data.strip("{}")
        if path:
            self._settings["last_folder"] = str(Path(path).parent)
            self._var_status.set(f"Loading {Path(path).name}…")
            threading.Thread(target=self._load_worker, args=(path,), daemon=True).start()

    # ------------------------------------------------------------------
    # Window / lifecycle
    # ------------------------------------------------------------------

    def _restore_window(self) -> None:
        x = self._settings.get("window_x")
        y = self._settings.get("window_y")
        w = self._settings.get("window_w")
        h = self._settings.get("window_h")
        if w and h:
            w = max(int(w), 1060)
            h = max(int(h), 740)
            self._root.geometry(f"{w}x{h}")
        if x is not None and y is not None:
            self._root.geometry(f"+{x}+{y}")

    def _on_close(self) -> None:
        # Save window state
        try:
            geo = self._root.geometry()  # e.g. "800x600+100+200"
            parts = geo.replace("x", "+").split("+")
            if len(parts) == 4:
                self._settings["window_w"] = int(parts[0])
                self._settings["window_h"] = int(parts[1])
                self._settings["window_x"] = int(parts[2])
                self._settings["window_y"] = int(parts[3])
        except Exception:  # noqa: BLE001
            pass

        self._settings["transpose"] = self._var_transpose.get()
        self._settings["bpm"] = int(round(self._var_bpm.get()))
        self._settings["countdown"] = self._var_countdown.get()
        self._settings["melody_only"] = self._var_melody_only.get()
        self._settings["beeps_enabled"] = self._var_beeps.get()
        save_settings(self._settings)

        self._stop_playback()
        unregister_hotkeys(self._hotkey_handles)
        self._root.destroy()


# ---------------------------------------------------------------------------
# Key Preview widget
# ---------------------------------------------------------------------------

class KeyPreview(tk.Frame):
    """A 3-row on-screen keyboard matching the game's 36-key layout.

    Keys use smooth rounded gradient caps and flash pastel pink/gold when pressed.
    """

    _ROWS = [
        ("TRE", ["1","2","3","4","5","6","7","8","9","0","-","="]),
        ("MID", ["q","w","e","r","t","y","u","i","o","p","[","]"]),
        ("BAS", ["a","s","d","f","g","h","j","k","l",";","'","enter"]),
    ]
    _KEY_W = 30
    _KEY_H = 28
    _PAD = 4
    _CANVAS_PAD = 2
    _LABEL_W = 34

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent, bg=PALETTE["key_well_top"])
        canvas_w = self._CANVAS_PAD * 2 + self._LABEL_W + (self._KEY_W + self._PAD) * 12 - self._PAD
        canvas_h = self._CANVAS_PAD * 2 + (self._KEY_H + self._PAD) * 3 - self._PAD

        self._canvas = tk.Canvas(
            self,
            width=canvas_w,
            height=canvas_h,
            bg=PALETTE["key_well_top"],
            highlightthickness=0,
        )
        self._canvas.pack()
        self._key_items: dict[str, int] = {}
        self._active: set[str] = set()
        self._cap_idle: Any = None
        self._cap_active: Any = None
        try:
            self._cap_idle, self._cap_active = make_keycap_images(
                self._KEY_W, self._KEY_H, PALETTE["key_well_top"]
            )
        except Exception:  # noqa: BLE001
            pass
        self._draw_keys()
        self._decay_after: str | None = None

    def _draw_keys(self) -> None:
        canvas = self._canvas
        for row_idx, (row_label, keys) in enumerate(self._ROWS):
            y = self._CANVAS_PAD + row_idx * (self._KEY_H + self._PAD)
            canvas.create_text(
                self._CANVAS_PAD + 2,
                y + self._KEY_H // 2,
                text=row_label,
                fill="#ffffff",
                font=FONT_PIXEL,
                anchor="w",
            )
            for col_idx, key in enumerate(keys):
                x = self._CANVAS_PAD + self._LABEL_W + col_idx * (self._KEY_W + self._PAD)
                if self._cap_idle is not None:
                    item_id = canvas.create_image(x, y, image=self._cap_idle, anchor="nw")
                else:
                    item_id = canvas.create_rectangle(
                        x, y, x + self._KEY_W, y + self._KEY_H,
                        fill=PALETTE["key_cap_top"], outline=PALETTE["key_cap_border"], width=1,
                    )
                label_text = key if key != "enter" else "↵"
                canvas.create_text(
                    x + self._KEY_W // 2,
                    y + self._KEY_H // 2,
                    text=label_text,
                    font=FONT_UI_BOLD,
                    fill=PALETTE["text"],
                )
                self._key_items[key] = item_id

    def highlight(self, keys: list[str]) -> None:
        """Light up *keys* on the preview and fade after a short delay."""
        self._set_keys_state(self._active, active=False)
        self._active.clear()
        for k in keys:
            if k in self._key_items:
                self._active.add(k)
        self._set_keys_state(self._active, active=True)

        if self._decay_after:
            self._canvas.after_cancel(self._decay_after)
        self._decay_after = self._canvas.after(200, self._fade)

    def _set_keys_state(self, keys: set[str], *, active: bool) -> None:
        for k in keys:
            item_id = self._key_items.get(k)
            if item_id is None:
                continue
            if self._cap_idle is not None:
                img = self._cap_active if active else self._cap_idle
                self._canvas.itemconfigure(item_id, image=img)
            else:
                fill = PALETTE["key_active"] if active else PALETTE["key_cap_top"]
                outline = PALETTE["key_active_border"] if active else PALETTE["key_cap_border"]
                self._canvas.itemconfigure(item_id, fill=fill, outline=outline)

    def _fade(self) -> None:
        self._set_keys_state(self._active, active=False)
        self._active.clear()


# ---------------------------------------------------------------------------
# Mini overlay
# ---------------------------------------------------------------------------

class MiniOverlay(tk.Toplevel):
    """Small always-on-top window showing playback state."""

    def __init__(self, parent: tk.Widget, app: "App") -> None:
        super().__init__(parent)
        self.title("")
        self.attributes("-topmost", True)
        self.overrideredirect(True)  # frameless
        self.attributes("-alpha", 0.92)
        self.geometry("270x84+10+10")
        self.configure(
            bg=PALETTE["win_bg"],
            highlightbackground=PALETTE["win_border"],
            highlightthickness=2,
        )

        self._app = app
        self._var_text = tk.StringVar(value="Akane Guitar Player")
        lbl = tk.Label(
            self,
            textvariable=self._var_text,
            bg=PALETTE["status_bg"],
            fg=PALETTE["text"],
            font=FONT_MONO,
            justify="left",
            padx=10,
            pady=8,
        )
        lbl.pack(fill="both", expand=True)

        # Allow dragging the overlay
        lbl.bind("<ButtonPress-1>", self._start_drag)
        lbl.bind("<B1-Motion>", self._do_drag)
        self._drag_x = 0
        self._drag_y = 0

        self._poll()

    def _start_drag(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._drag_x = event.x
        self._drag_y = event.y

    def _do_drag(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        x = self.winfo_x() + event.x - self._drag_x
        y = self.winfo_y() + event.y - self._drag_y
        self.geometry(f"+{x}+{y}")

    def update_state(self, song: str, state: str, bpm: int, transpose: int) -> None:
        self._var_text.set(
            f"♪ {song[:30]}\n"
            f"{state}  BPM: {bpm}  Tr: {transpose:+d}st"
        )

    def _poll(self) -> None:
        try:
            self._app.update_overlay()
        except Exception:  # noqa: BLE001
            pass
        if self.winfo_exists():
            self.after(500, self._poll)


# ---------------------------------------------------------------------------
# File dispatcher
# ---------------------------------------------------------------------------

def _load_file(
    path: str, bpm_override: float = 0
) -> tuple[TrackList, list]:
    """Dispatch to the right loader based on file extension.

    Returns (tracks, rhythm_warnings).
    rhythm_warnings is non-empty only for MusicXML files.
    """
    ext = Path(path).suffix.lower()
    loader_key = _EXT_MAP.get(ext)

    if loader_key is None:
        raise ValueError(
            f"Unsupported file type: {ext}\n"
            "Supported: MIDI, MusicXML, Guitar Pro (.gp3/.gp4/.gp5), "
            "audio (mp3/wav/flac/ogg/m4a), PDF/PNG/JPG"
        )

    if loader_key == "midi":
        from akane_guitar_player.loaders.midi import load_midi
        tracks = load_midi(path, bpm_override=bpm_override)
        return tracks, []

    if loader_key == "musicxml":
        from akane_guitar_player.loaders.musicxml import load_musicxml
        tracks, warnings = load_musicxml(path, bpm_override=bpm_override)
        return tracks, warnings

    if loader_key == "guitarpro":
        from akane_guitar_player.loaders.guitarpro import load_guitarpro
        tracks = load_guitarpro(path)
        return tracks, []

    if loader_key == "audio":
        from akane_guitar_player.loaders.audio import load_audio
        tracks = load_audio(path)
        return tracks, []

    if loader_key == "omr":
        from akane_guitar_player.loaders.omr import load_sheet_image
        tracks = load_sheet_image(path, bpm_override=bpm_override)
        return tracks, []

    raise ValueError(f"Unhandled loader key: {loader_key}")
