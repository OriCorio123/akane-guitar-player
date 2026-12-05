"""
ui/theme.py – Retro-Kawaii pastel pixel theme matching UI_Target.html.

Provides smooth 2x-supersampled Pillow rounded corners, gradients, pixel-art
sprites, heart radio lists, gradient sliders, PixelArtAkane avatar card, and
a right-half transparent background.webp BackdropProvider.
"""
from __future__ import annotations

import logging
import sys
import tkinter as tk
import tkinter.font as tkfont
import tkinter.ttk as ttk
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

_ASSETS_DIR = Path(__file__).parent.parent / "assets"


def get_asset_path(filename: str) -> Path:
    """Return the path to a bundled file in akane_guitar_player/assets/."""
    return _ASSETS_DIR / filename

# ---------------------------------------------------------------------------
# Color tokens (from UI_Target.html)
# ---------------------------------------------------------------------------

PALETTE = {
    "win_bg": "#eef2ff",         # --win-bg
    "win_inner": "#e3eaff",      # --win-inner
    "panel_bg": "#eef2ff",
    "frame_top": "#f3f5ff",
    "frame_bot": "#e7ecff",
    "win_border": "#5b5282",     # --win-border
    "border_mid": "#8b98cf",
    "border_soft": "#b7c3f0",
    "toolbar_div": "#cfd8fa",
    "pink_hi": "#ffd6ec",        # --pink-hi
    "pink_mid": "#ff9ecd",       # --pink-mid
    "pink_deep": "#f45d9c",      # --pink-deep
    "pink_ring": "#f6c4e1",
    "pink_border": "#a9699b",
    "peri_hi": "#dbe6ff",        # --peri-hi
    "peri_mid": "#9db8f9",       # --peri-mid
    "peri_deep": "#6b88d9",      # --peri-deep
    "butter": "#ffe77a",         # --butter
    "cream": "#fffdf9",          # --cream
    "text": "#3c335c",           # --text-ink
    "text_soft": "#665b8c",      # --text-soft
    "select_bg": "#ffe7f4",
    "select_fg": "#3c335c",
    "status_bg": "#e3ebff",
    "key_well_top": "#8da9ec",
    "key_well_bot": "#7d9be0",
    "key_well_hi": "#b8ccff",
    "key_well_lo": "#5f79bd",
    "key_cap_top": "#f7f9ff",
    "key_cap_bot": "#dce6ff",
    "key_cap_border": "#4d5c94",
    "key_cap_shadow": "#a9bce8",
    "key_active": "#ffb2db",
    "key_active_border": "#f45d9c",
    "warn_bg": "#fff3f8",
}

FONT_UI = ("Segoe UI", 9)
FONT_UI_BOLD = ("Segoe UI", 9, "bold")
FONT_TITLE = ("Segoe UI", 10, "bold")
FONT_PIXEL = ("Consolas", 8, "bold")
FONT_MONO = ("Consolas", 9)


# ---------------------------------------------------------------------------
# Windows 11 native title bar tinting
# ---------------------------------------------------------------------------

def _hex_to_colorref(hex_color: str) -> int:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_titlebar_tint(window: tk.Tk | tk.Toplevel) -> None:
    """Tint the native Windows 11 title bar to pastel pink-lavender."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        dwmapi = ctypes.windll.dwmapi
        for attr, color in (
            (35, _hex_to_colorref("#e8c8f7")),
            (36, _hex_to_colorref(PALETTE["text"])),
            (34, _hex_to_colorref(PALETTE["win_border"])),
        ):
            val = ctypes.c_int(color)
            dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)
            )
    except Exception:  # noqa: BLE001
        pass


def apply_window_icon(
    window: tk.Tk | tk.Toplevel,
    assets: "ThemeAssets",
    ico_filename: str = "guitar.ico",
) -> None:
    """Apply the guitar app icon to both the title bar and Windows taskbar."""
    app_icons = [
        ico
        for ico in (
            assets.get("app_icon_64"),
            assets.get("app_icon_32"),
            assets.get("app_icon_16"),
        )
        if ico is not None
    ]
    if app_icons:
        try:
            window.iconphoto(True, *app_icons)
        except Exception:  # noqa: BLE001
            pass

    ico_path = get_asset_path(ico_filename)
    if not ico_path.is_file():
        return

    try:
        window.iconbitmap(str(ico_path))
    except Exception:  # noqa: BLE001
        pass

    if sys.platform != "win32":
        return

    try:
        import ctypes
        from ctypes import wintypes

        window.update_idletasks()
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(window.winfo_id()) or window.winfo_id()
        if not hwnd:
            return

        user32.LoadImageW.restype = wintypes.HANDLE
        user32.LoadImageW.argtypes = [
            wintypes.HINSTANCE,
            wintypes.LPCWSTR,
            wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        user32.SendMessageW.argtypes = [
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            ctypes.c_ssize_t,
        ]
        user32.SetClassLongPtrW.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_ssize_t,
        ]

        _image_icon = 1
        _lr_loadfromfile = 0x0010
        _wm_seticon = 0x0080
        _icon_small = 0
        _icon_big = 1
        _sm_cxicon = 11
        _sm_cyicon = 12
        _sm_cxsmicon = 49
        _sm_cysmicon = 50
        _gclp_hicon = -14
        _gclp_hiconsm = -34

        sm_w = max(16, user32.GetSystemMetrics(_sm_cxsmicon))
        sm_h = max(16, user32.GetSystemMetrics(_sm_cysmicon))
        big_w = max(32, user32.GetSystemMetrics(_sm_cxicon))
        big_h = max(32, user32.GetSystemMetrics(_sm_cyicon))

        h_sm = user32.LoadImageW(None, str(ico_path), _image_icon, sm_w, sm_h, _lr_loadfromfile)
        h_big = user32.LoadImageW(None, str(ico_path), _image_icon, big_w, big_h, _lr_loadfromfile)
        hicons: list[Any] = []
        if h_sm:
            h_sm_val = int(h_sm)
            user32.SendMessageW(hwnd, _wm_seticon, _icon_small, h_sm_val)
            try:
                user32.SetClassLongPtrW(hwnd, _gclp_hiconsm, h_sm_val)
            except Exception:  # noqa: BLE001
                pass
            hicons.append(h_sm)
        if h_big:
            h_big_val = int(h_big)
            user32.SendMessageW(hwnd, _wm_seticon, _icon_big, h_big_val)
            try:
                user32.SetClassLongPtrW(hwnd, _gclp_hicon, h_big_val)
            except Exception:  # noqa: BLE001
                pass
            hicons.append(h_big)
        window._win32_hicons = hicons  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# ttk Styles
# ---------------------------------------------------------------------------

def configure_ttk_styles(root: tk.Tk) -> None:
    """Configure ttk 'clam' theme with UI_Target.html palette."""
    p = PALETTE
    root.configure(bg=p["win_bg"])
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        ".",
        background=p["win_bg"],
        foreground=p["text"],
        font=FONT_UI,
        bordercolor=p["win_border"],
        lightcolor="#ffffff",
        darkcolor=p["border_soft"],
    )
    style.configure("TFrame", background=p["win_bg"])
    style.configure("TLabel", background=p["win_bg"], foreground=p["text"], font=FONT_UI)
    style.configure("Title.TLabel", background=p["win_bg"], foreground=p["text"], font=FONT_TITLE)
    style.configure("Hint.TLabel", background=p["win_bg"], foreground=p["text_soft"], font=("Segoe UI", 8))

    style.configure(
        "Vertical.TScrollbar",
        background="#a8c3f7",
        troughcolor="#e8efff",
        bordercolor=p["win_border"],
        arrowcolor=p["win_border"],
        lightcolor="#ffffff",
        darkcolor="#8ea6e0",
        width=15,
    )
    style.map("Vertical.TScrollbar", background=[("active", "#ffd9ee")])
    style.configure("TSeparator", background="#b8c4f0")


# ---------------------------------------------------------------------------
# Supersampled Pillow rendering helpers
# ---------------------------------------------------------------------------

def _hex_rgb(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _gradient_image(width: int, height: int, stops: list[tuple[float, str]]) -> Any:
    """Create a fast vertical linear-gradient RGBA Image."""
    from PIL import Image  # type: ignore

    col_strip = Image.new("RGBA", (1, height))
    px = col_strip.load()
    parsed = [(pos, _hex_rgb(col)) for pos, col in stops]
    for y in range(height):
        t = y / max(1, height - 1)
        col = parsed[-1][1]
        for i in range(len(parsed) - 1):
            p0, c0 = parsed[i]
            p1, c1 = parsed[i + 1]
            if p0 <= t <= p1:
                local_t = (t - p0) / max(1e-6, p1 - p0)
                col = _lerp_color(c0, c1, local_t)
                break
        px[0, y] = (*col, 255)
    return col_strip.resize((width, height), Image.Resampling.NEAREST)


# ---------------------------------------------------------------------------
# Right-half transparent backdrop provider (background.webp)
# ---------------------------------------------------------------------------

class BackdropProvider:
    """Renders assets/background.(png|webp) on the right half of the window at 80% visibility."""

    def __init__(self, root: tk.Tk, opacity: float = 0.80) -> None:
        """*opacity* = 0.80 gives 80% visible (20% transparent)."""
        self._root = root
        self._opacity = max(0.0, min(1.0, opacity))
        self._source: Any = None
        self._layer: Any = None
        self._layer_size = (0, 0)
        self._listeners: list[Callable[[], None]] = []
        self._debounce_id: str | None = None

        bg_path = next(
            (_ASSETS_DIR / name for name in ("background.png", "background.webp") if (_ASSETS_DIR / name).exists()),
            None,
        )
        if bg_path is not None:
            try:
                from PIL import Image  # type: ignore

                im = Image.open(bg_path).convert("RGBA")
                bbox = im.getbbox()
                if bbox:
                    im = im.crop(bbox)
                # Pre-scale alpha channel to configured visibility
                r, g, b, a = im.split()
                a = a.point(lambda px: int(px * self._opacity))
                self._source = Image.merge("RGBA", (r, g, b, a))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not load %s: %s", bg_path.name, exc)
                self._source = None

        self._root.bind("<Configure>", self._on_root_configure, add="+")

    @property
    def active(self) -> bool:
        return self._source is not None

    def register(self, callback: Callable[[], None]) -> None:
        self._listeners.append(callback)

    def _on_root_configure(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if event.widget is not self._root or not self.active:
            return
        if self._debounce_id:
            self._root.after_cancel(self._debounce_id)
        self._debounce_id = self._root.after(25, self._notify_all)

    def _notify_all(self) -> None:
        self._debounce_id = None
        self._ensure_layer()
        for cb in self._listeners:
            try:
                cb()
            except Exception:  # noqa: BLE001
                pass

    def _ensure_layer(self) -> Any:
        if self._source is None:
            return None
        from PIL import Image, ImageOps  # type: ignore

        w = max(self._root.winfo_width(), 1060)
        h = max(self._root.winfo_height(), 740)
        if (w, h) == self._layer_size and self._layer is not None:
            return self._layer

        half_w = max(1, w // 2)
        fitted = ImageOps.contain(self._source, (half_w, h), method=Image.Resampling.LANCZOS)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        # Position on the right half, anchored right & bottom
        paste_x = w - fitted.width
        paste_y = h - fitted.height
        layer.paste(fitted, (paste_x, paste_y), fitted)
        self._layer = layer
        self._layer_size = (w, h)
        return self._layer

    def overlay_onto(self, base_pil: Any, widget: tk.Widget) -> Any:
        """Alpha-composite the aligned right-half backdrop onto *base_pil* (RGBA)."""
        layer = self._ensure_layer()
        if layer is None:
            return base_pil
        try:
            rx = widget.winfo_rootx() - self._root.winfo_rootx()
            ry = widget.winfo_rooty() - self._root.winfo_rooty()
        except Exception:
            return base_pil

        w, h = base_pil.size
        lw, lh = layer.size
        if rx >= lw or ry >= lh or rx + w <= 0 or ry + h <= 0:
            return base_pil

        from PIL import Image  # type: ignore

        sx0 = max(0, rx)
        sy0 = max(0, ry)
        sx1 = min(lw, rx + w)
        sy1 = min(lh, ry + h)
        if sx1 <= sx0 or sy1 <= sy0:
            return base_pil

        crop = layer.crop((sx0, sy0, sx1, sy1))
        dx0 = sx0 - rx
        dy0 = sy0 - ry
        patch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        patch.paste(crop, (dx0, dy0))
        return Image.alpha_composite(base_pil, patch)

    def make_slice_photo(self, widget: tk.Widget, bg_hex: str, w: int, h: int) -> Any:
        """Return a Tkinter PhotoImage of solid *bg_hex* + aligned backdrop slice."""
        from PIL import Image, ImageTk  # type: ignore

        base = Image.new("RGBA", (max(1, w), max(1, h)), (*_hex_rgb(bg_hex), 255))
        out = self.overlay_onto(base, widget)
        return ImageTk.PhotoImage(out)


def make_rounded_panel_image(
    width: int,
    height: int,
    *,
    fill_stops: list[tuple[float, str]],
    border_color: str,
    inner_hi: str | None = None,
    inner_lo: str | None = None,
    outer_bg: str = PALETTE["win_bg"],
    glow_color: str | None = None,
    radius: int = 8,
    border_width: int = 2,
    backdrop: BackdropProvider | None = None,
    widget: tk.Widget | None = None,
    include_outer_backdrop: bool = True,
) -> Any:
    """Render an anti-aliased rounded container with optional backdrop, glow & bevel."""
    from PIL import Image, ImageDraw, ImageTk  # type: ignore

    ss = 2
    w2, h2 = max(8, width * ss), max(8, height * ss)
    r2 = radius * ss
    bw2 = max(2, border_width * ss)
    pad = (2 * ss) if glow_color else 0

    if backdrop is not None and widget is not None and include_outer_backdrop:
        outer_1x = Image.new("RGBA", (max(1, width), max(1, height)), (*_hex_rgb(outer_bg), 255))
        outer_1x = backdrop.overlay_onto(outer_1x, widget)
        img = outer_1x.resize((w2, h2), Image.Resampling.BILINEAR)
    else:
        img = Image.new("RGBA", (w2, h2), (*_hex_rgb(outer_bg), 255))

    draw = ImageDraw.Draw(img)

    if glow_color:
        draw.rounded_rectangle(
            [0, 0, w2 - 1, h2 - 1],
            radius=r2 + pad,
            fill=(*_hex_rgb(glow_color), 255),
        )

    bx0, by0, bx1, by1 = pad, pad, w2 - 1 - pad, h2 - 1 - pad
    inner_w2 = bx1 - bx0 + 1
    inner_h2 = by1 - by0 + 1
    grad = _gradient_image(inner_w2, inner_h2, fill_stops)

    if backdrop is not None and widget is not None:
        # Composite aligned backdrop onto the interior gradient as well
        full_1x = Image.new("RGBA", (max(1, width), max(1, height)), (0, 0, 0, 0))
        # Build 1x interior fill then overlay backdrop
        grad_1x = _gradient_image(max(1, width), max(1, height), fill_stops)
        grad_1x = backdrop.overlay_onto(grad_1x, widget)
        grad_full = grad_1x.resize((w2, h2), Image.Resampling.BILINEAR)
        grad = grad_full.crop((bx0, by0, bx1 + 1, by1 + 1))

    mask = Image.new("L", (inner_w2, inner_h2), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, inner_w2 - 1, inner_h2 - 1], radius=r2, fill=255
    )
    img.paste(grad, (bx0, by0), mask)

    if inner_lo:
        draw.rounded_rectangle(
            [bx0 + bw2, by0 + bw2, bx1 - bw2, by1 - bw2],
            radius=max(2, r2 - bw2),
            outline=(*_hex_rgb(inner_lo), 255),
            width=ss,
        )
    if inner_hi:
        draw.line(
            [(bx0 + r2, by0 + bw2), (bx1 - r2, by0 + bw2)],
            fill=(*_hex_rgb(inner_hi), 255),
            width=ss,
        )
        draw.line(
            [(bx0 + bw2, by0 + r2), (bx0 + bw2, by1 - r2)],
            fill=(*_hex_rgb(inner_hi), 255),
            width=ss,
        )

    draw.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=r2,
        outline=(*_hex_rgb(border_color), 255),
        width=bw2,
    )

    out = img.resize((width, height), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(out)


def make_keycap_images(width: int, height: int, well_bg: str) -> tuple[Any, Any]:
    """Return (idle_photo, active_photo) for smooth rounded 3D piano keycaps."""
    idle = make_rounded_panel_image(
        width,
        height,
        fill_stops=[(0.0, "#f7f9ff"), (1.0, "#dce6ff")],
        border_color=PALETTE["key_cap_border"],
        inner_hi="#ffffff",
        inner_lo=PALETTE["key_cap_shadow"],
        outer_bg=well_bg,
        radius=5,
        border_width=1,
    )
    active = make_rounded_panel_image(
        width,
        height,
        fill_stops=[(0.0, "#ffe77a"), (1.0, "#ff9ecd")],
        border_color=PALETTE["key_active_border"],
        inner_hi="#fff7c2",
        inner_lo="#d978a8",
        outer_bg=well_bg,
        radius=5,
        border_width=2,
    )
    return idle, active


def _sprite_from_grid(grid: list[str], cmap: dict[str, str], scale: int = 1) -> Any:
    from PIL import Image, ImageTk  # type: ignore

    h = len(grid)
    w = len(grid[0]) if h else 0
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in cmap:
                r, g, b = _hex_rgb(cmap[ch])
                px[x, y] = (r, g, b, 255)
    if scale > 1:
        img = img.resize((w * scale, h * scale), Image.Resampling.NEAREST)
    return ImageTk.PhotoImage(img)


_SPRITE_GRIDS: dict[str, tuple[list[str], dict[str, str]]] = {
    "ribbon": (
        [
            "............",
            ".bbbb..bbbb.",
            ".bppb..bppb.",
            ".bppbbbbppb.",
            ".bppywwyppb.",
            ".bppywwyppb.",
            ".bppbbbbppb.",
            ".bppb..bppb.",
            ".bbbb..bbbb.",
            "............",
        ],
        {"b": "#5b5282", "p": "#ff85c0", "y": "#ffe77a", "w": "#fff7b8"},
    ),
    "folder": (
        [
            "..............",
            ".oooo.........",
            ".oyyyo........",
            ".oyyyyooooooo.",
            ".oywwwwwwwwwyo",
            ".oyyyyyyyyyyyo",
            ".oyyppppppppyo",
            ".oyyyyyyyyyyyo",
            ".oyyyyyyyyyyyo",
            "..ooooooooooo.",
        ],
        {"o": "#5b5282", "y": "#ffe77a", "w": "#fff9d6", "p": "#ff9ecd"},
    ),
    "plus": (
        [
            "............",
            "....bbbb....",
            "....bllb....",
            ".bbbbllbbbb.",
            ".bllllllllb.",
            ".bllllllllb.",
            ".bbbbllbbbb.",
            "....bllb....",
            "....bbbb....",
            "............",
        ],
        {"b": "#5b5282", "l": "#8ec5ff"},
    ),
    "clear": (
        [
            "....bbbb....",
            "..bbppppbb..",
            ".bppppppppb.",
            ".bbbbbbbbbb.",
            "..bwwllwwb..",
            "..bwwllwwb..",
            "..bwwllwwb..",
            "..bwwllwwb..",
            "...bbbbbb...",
        ],
        {"b": "#5b5282", "p": "#ff9ecd", "l": "#dbe6ff", "w": "#ffffff"},
    ),
    "play": (
        [
            "..bb........",
            "..blb.......",
            "..bllb......",
            "..blllb.....",
            "..bllllb....",
            "..blllb.....",
            "..bllb......",
            "..blb.......",
            "..bb........",
        ],
        {"b": "#5b5282", "l": "#7ea8ff"},
    ),
    "pause": (
        [
            ".bbbb..bbbb.",
            ".bllb..bllb.",
            ".bllb..bllb.",
            ".bllb..bllb.",
            ".bllb..bllb.",
            ".bllb..bllb.",
            ".bllb..bllb.",
            ".bllb..bllb.",
            ".bbbb..bbbb.",
        ],
        {"b": "#5b5282", "l": "#7ea8ff"},
    ),
    "stop": (
        [
            ".bbbbbbbbbb.",
            ".bppppppppb.",
            ".bpwwwwwwpb.",
            ".bpwwwwwwpb.",
            ".bpwwwwwwpb.",
            ".bpwwwwwwpb.",
            ".bpwwwwwwpb.",
            ".bppppppppb.",
            ".bbbbbbbbbb.",
        ],
        {"b": "#5b5282", "p": "#f45d9c", "w": "#ff9ecd"},
    ),
    "restart": (
        [
            "...bbbbbb...",
            ".bbllllllbb.",
            ".bllbbbbllb.",
            ".blb....blb.",
            ".blb...bbllb",
            ".blb....blb.",
            ".bllb.......",
            "..bllbbbb...",
            "...bbbbbb...",
        ],
        {"b": "#5b5282", "l": "#7ea8ff"},
    ),
    "doc": (
        [
            ".bbbbbbb....",
            ".bwwwwwbb...",
            ".bwwbbwwbb..",
            ".bwwwwwwwb..",
            ".bwwpppwwb..",
            ".bwwwwwwwb..",
            ".bwwbbbwwb..",
            ".bwwwwwwwb..",
            ".bbbbbbbbb..",
        ],
        {"b": "#5b5282", "w": "#ffffff", "p": "#ff9ecd"},
    ),
    "target": (
        [
            "...bbbbbb...",
            ".bbwwwwwwbb.",
            ".bwwppppwwb.",
            ".bwpwwwwpwb.",
            ".bwpwbbwpwb.",
            ".bwpwwwwpwb.",
            ".bwwppppwwb.",
            ".bbwwwwwwbb.",
            "...bbbbbb...",
        ],
        {"b": "#5b5282", "w": "#ffffff", "p": "#ff85c0"},
    ),
    "up": (
        [
            ".....bb.....",
            "....bllb....",
            "...bllllb...",
            "..bllllllb..",
            ".bbbbllbbbb.",
            ".....bllb...",
            ".....bllb...",
            ".....bbbb...",
        ],
        {"b": "#5b5282", "l": "#7ea8ff"},
    ),
    "down": (
        [
            ".....bbbb...",
            ".....bllb...",
            ".....bllb...",
            ".bbbbllbbbb.",
            "..bllllllb..",
            "...bllllb...",
            "....bllb....",
            ".....bb.....",
        ],
        {"b": "#5b5282", "l": "#f45d9c"},
    ),
    "remove": (
        [
            ".bb......bb.",
            ".bpb....bpb.",
            "..bpb..bpb..",
            "...bppppb...",
            "....bppb....",
            "...bppppb...",
            "..bpb..bpb..",
            ".bpb....bpb.",
            ".bb......bb.",
        ],
        {"b": "#5b5282", "p": "#d98cb8"},
    ),
    "star": (
        [
            ".....bb.....",
            "....byyb....",
            "....byyb....",
            ".bbbbyyybbbb",
            ".bywwyyyyyyb",
            "..byyyyyyyb.",
            "...byyyyyb..",
            "..byybbyyb..",
            ".byyb..byyb.",
            ".bbb....bbb.",
        ],
        {"b": "#5b5282", "y": "#ffe77a", "w": "#ffffff"},
    ),
    "note_sm": (
        [
            ".....bbbb...",
            ".....bllb...",
            ".....bllb...",
            ".....bllb...",
            "..bbbbllb...",
            ".bllllllb...",
            ".bllllllb...",
            "..bbbbbb....",
        ],
        {"b": "#665b8c", "l": "#9db8f9"},
    ),
    "heart_off": (
        [
            ".bbbbbbbbbb.",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            ".bbbbbbbbbb.",
        ],
        {"b": "#5b5282", "w": "#ffffff"},
    ),
    "heart_on": (
        [
            ".bbbbbbbbbb.",
            "bppppppppppb",
            "bpphhpphhppb",
            "bphhhhhhhhpb",
            "bphhhhhhhhpb",
            "bpphhhhhhppb",
            "bppphhhhpppb",
            "bpppphhppppb",
            "bppppphppppb",
            "bppppppppppb",
            "bppppppppppb",
            ".bbbbbbbbbb.",
        ],
        {"b": "#5b5282", "p": "#ffe6f3", "h": "#ff7eb9"},
    ),
    "heart_radio_off": (
        [
            ".bbbbbbbbbb.",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            "bwwwwwwwwwwb",
            ".bbbbbbbbbb.",
        ],
        {"b": "#8b98cf", "w": "#ffffff"},
    ),
    "heart_radio_on": (
        [
            ".bbbbbbbbbb.",
            "bppppppppppb",
            "bpphhpphhppb",
            "bphhhhhhhhpb",
            "bphhhhhhhhpb",
            "bpphhhhhhppb",
            "bppphhhhpppb",
            "bpppphhppppb",
            "bppppphppppb",
            "bppppppppppb",
            "bppppppppppb",
            ".bbbbbbbbbb.",
        ],
        {"b": "#5b5282", "p": "#ffe6f3", "h": "#f45d9c"},
    ),
}


_PNG_ICON_SPECS: dict[str, tuple[str, int]] = {
    "folder": ("loadFile.png", 18),
    "plus": ("addToQueue.png", 18),
    "clear": ("clearQueue.png", 18),
    "play": ("play.png", 18),
    "pause": ("pause.png", 18),
    "stop": ("stop.png", 18),
    "restart": ("restart.png", 18),
    "export_midi": ("exportMIDI.png", 18),
    "export_xml": ("exportXML.png", 18),
    "up": ("up.png", 16),
    "down": ("down.png", 16),
    "ribbon": ("bow.png", 16),
    "ribbon_lg": ("bow.png", 32),
    "app_icon_64": ("guitar.png", 64),
    "app_icon_32": ("guitar.png", 32),
    "app_icon_16": ("guitar.png", 16),
    "note_sm": ("musicNote.png", 16),
    "heart_off": ("heartEmpty.png", 16),
    "heart_on": ("heartFilled.png", 16),
    "heart_radio_off": ("heartEmpty.png", 16),
    "heart_radio_on": ("heartFilled.png", 16),
}


def _load_png_icon(filename: str, size: int) -> Any:
    """Load an icon PNG from assets/, trim transparent margins, and fit into size×size."""
    from PIL import Image, ImageTk  # type: ignore

    path = _ASSETS_DIR / filename
    if not path.is_file():
        return None
    img = Image.open(path).convert("RGBA")
    bbox = img.getbbox()
    if bbox is not None:
        img = img.crop(bbox)
    w, h = img.size
    if w > 0 and h > 0:
        scale = min(size / w, size / h)
        nw = max(1, int(round(w * scale)))
        nh = max(1, int(round(h * scale)))
        img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
    return ImageTk.PhotoImage(canvas)


class ThemeAssets:
    """Holds references to loaded PNG and fallback pixel PhotoImages so they aren't GC'd."""

    def __init__(self) -> None:
        self.icons: dict[str, Any] = {}
        self.button_images: list[Any] = []
        try:
            for name, (grid, cmap) in _SPRITE_GRIDS.items():
                self.icons[name] = _sprite_from_grid(grid, cmap, scale=1)
            rib_grid, rib_cmap = _SPRITE_GRIDS["ribbon"]
            self.icons["ribbon_lg"] = _sprite_from_grid(rib_grid, rib_cmap, scale=3)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Could not generate fallback pixel icons: %s", exc)
            self.icons.clear()

        for name, (filename, size) in _PNG_ICON_SPECS.items():
            try:
                photo = _load_png_icon(filename, size)
                if photo is not None:
                    self.icons[name] = photo
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not load icon %s: %s", filename, exc)

    def get(self, name: str) -> Any:
        return self.icons.get(name)


# ---------------------------------------------------------------------------
# BackdropCanvas & RoundedBox
# ---------------------------------------------------------------------------

class BackdropCanvas(tk.Canvas):
    """Canvas container that paints the aligned right-half backdrop behind children."""

    def __init__(
        self,
        parent: tk.Widget,
        backdrop: BackdropProvider | None = None,
        bg_hex: str = PALETTE["win_bg"],
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, bg=bg_hex, highlightthickness=0, bd=0, **kwargs)
        self._backdrop = backdrop
        self._bg_hex = bg_hex
        self._bg_photo: Any = None
        self._bg_id = self.create_image(0, 0, anchor="nw")
        self.tag_lower(self._bg_id)
        self._last_size = (0, 0)
        self.bind("<Configure>", self._refresh)
        if backdrop is not None:
            backdrop.register(self._force_refresh)

    def _force_refresh(self) -> None:
        self._last_size = (0, 0)
        w, h = self.winfo_width(), self.winfo_height()
        if w > 4 and h > 4:
            self._paint(w, h)

    def _refresh(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if event.widget is not self:
            return
        w, h = event.width, event.height
        if w > 4 and h > 4 and (w, h) != self._last_size:
            self._paint(w, h)

    def _paint(self, w: int, h: int) -> None:
        if self._backdrop is None or not self._backdrop.active:
            return
        self._last_size = (w, h)
        try:
            self._bg_photo = self._backdrop.make_slice_photo(self, self._bg_hex, w, h)
            self.itemconfigure(self._bg_id, image=self._bg_photo)
            self.tag_lower(self._bg_id)
        except Exception:  # noqa: BLE001
            pass


class RoundedBox(tk.Canvas):
    """Anti-aliased rounded container with optional glow ring, bevel & backdrop."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        fill_stops: list[tuple[float, str]],
        border_color: str = PALETTE["win_border"],
        inner_hi: str | None = None,
        inner_lo: str | None = None,
        outer_bg: str = PALETTE["win_bg"],
        glow_color: str | None = None,
        radius: int = 8,
        border_width: int = 2,
        pad_x: int = 6,
        pad_y: int = 6,
        width: int | None = None,
        height: int | None = None,
        backdrop: BackdropProvider | None = None,
        backdrop_inside: bool = False,
    ) -> None:
        self._cfg = dict(
            fill_stops=fill_stops,
            border_color=border_color,
            inner_hi=inner_hi,
            inner_lo=inner_lo,
            outer_bg=outer_bg,
            glow_color=glow_color,
            radius=radius,
            border_width=border_width,
        )
        self._backdrop = backdrop
        self._backdrop_inside = backdrop_inside
        self._pad_x = pad_x
        self._pad_y = pad_y
        self._fixed_w = width
        self._fixed_h = height
        self._bg_photo: Any = None
        self._last_size = (0, 0)

        canvas_kw: dict[str, Any] = {
            "bg": outer_bg,
            "highlightthickness": 0,
            "bd": 0,
            "height": height or 60,
        }
        if width is not None:
            canvas_kw["width"] = width

        super().__init__(parent, **canvas_kw)
        inner_bg = fill_stops[0][1]
        self.body = tk.Frame(self, bg=inner_bg, bd=0, highlightthickness=0)
        self._win_id = self.create_window(pad_x, pad_y, window=self.body, anchor="nw")
        self._bg_id = self.create_image(0, 0, anchor="nw")
        self.tag_lower(self._bg_id)

        self.bind("<Configure>", self._on_configure)
        self.body.bind("<Configure>", self._on_body_configure)
        if backdrop is not None:
            backdrop.register(self._force_refresh)

    def _force_refresh(self) -> None:
        self._last_size = (0, 0)
        w, h = self.winfo_width(), self.winfo_height()
        if w > 12 and h > 12:
            self._paint(w, h)

    def _on_body_configure(self, _e: Any = None) -> None:
        if self._fixed_h is None:
            req_h = self.body.winfo_reqheight() + self._pad_y * 2
            if abs(self.winfo_reqheight() - req_h) > 1:
                self.configure(height=req_h)

    def _on_configure(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if event.widget is not self:
            return
        w, h = event.width, event.height
        if w < 12 or h < 12:
            return
        inner_w = max(4, w - self._pad_x * 2)
        inner_h = max(4, h - self._pad_y * 2)
        self.itemconfigure(self._win_id, width=inner_w, height=inner_h)
        if (w, h) != self._last_size:
            self._paint(w, h)

    def _paint(self, w: int, h: int) -> None:
        self._last_size = (w, h)
        try:
            self._bg_photo = make_rounded_panel_image(
                w,
                h,
                backdrop=self._backdrop,
                widget=self if self._backdrop_inside else self,
                include_outer_backdrop=True,
                **self._cfg,
            ) if self._backdrop_inside else make_rounded_panel_image(
                w,
                h,
                backdrop=None,
                **self._cfg,
            )
            # If backdrop is active outside only (like kp_well), still paint outer corners
            if not self._backdrop_inside and self._backdrop is not None and self._backdrop.active:
                from PIL import Image, ImageDraw, ImageTk  # type: ignore
                # Paint outer bg with backdrop, paste solid rounded box inside
                ss = 2
                w2, h2 = w * ss, h * ss
                outer = Image.new("RGBA", (w, h), (*_hex_rgb(self._cfg["outer_bg"]), 255))
                outer = self._backdrop.overlay_onto(outer, self)
                outer = outer.resize((w2, h2), Image.Resampling.BILINEAR)
                r2 = self._cfg["radius"] * ss
                bw2 = max(2, self._cfg["border_width"] * ss)
                grad = _gradient_image(w2, h2, self._cfg["fill_stops"])
                mask = Image.new("L", (w2, h2), 0)
                ImageDraw.Draw(mask).rounded_rectangle([0, 0, w2 - 1, h2 - 1], radius=r2, fill=255)
                outer.paste(grad, (0, 0), mask)
                draw = ImageDraw.Draw(outer)
                if self._cfg["inner_lo"]:
                    draw.rounded_rectangle(
                        [bw2, bw2, w2 - 1 - bw2, h2 - 1 - bw2],
                        radius=max(2, r2 - bw2),
                        outline=(*_hex_rgb(self._cfg["inner_lo"]), 255),
                        width=ss,
                    )
                if self._cfg["inner_hi"]:
                    draw.line([(r2, bw2), (w2 - 1 - r2, bw2)], fill=(*_hex_rgb(self._cfg["inner_hi"]), 255), width=ss)
                    draw.line([(bw2, r2), (bw2, h2 - 1 - r2)], fill=(*_hex_rgb(self._cfg["inner_hi"]), 255), width=ss)
                draw.rounded_rectangle([0, 0, w2 - 1, h2 - 1], radius=r2, outline=(*_hex_rgb(self._cfg["border_color"]), 255), width=bw2)
                self._bg_photo = ImageTk.PhotoImage(outer.resize((w, h), Image.Resampling.LANCZOS))
            self.itemconfigure(self._bg_id, image=self._bg_photo)
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------------------
# Retro Rounded Gradient Buttons & Heart Checkbuttons
# ---------------------------------------------------------------------------

def make_retro_button(
    parent: tk.Widget,
    text: str,
    command: Any,
    assets: ThemeAssets,
    *,
    icon: Any = None,
    variant: str = "pink",
    parent_bg: str | None = None,
    padx: int = 11,
    height: int = 28,
) -> tk.Widget:
    """Create a smooth rounded beveled gradient button matching .retro-btn / .retro-btn-blue."""
    p = PALETTE
    bg = parent_bg or p["win_bg"]
    font_obj = tkfont.Font(family=FONT_UI_BOLD[0], size=FONT_UI_BOLD[1], weight="bold")
    text_w = font_obj.measure(text)
    icon_w = (icon.width() + 5) if icon is not None else 0
    width = max(50, text_w + icon_w + padx * 2)

    if variant == "blue":
        stops_idle = [(0.0, "#f2f7ff"), (0.52, "#d4e4ff"), (1.0, "#b5ceff")]
        stops_hover = [(0.0, "#ffffff"), (0.52, "#e3eeff"), (1.0, "#c8dcff")]
        stops_active = [(0.0, "#b5ceff"), (1.0, "#e3eeff")]
        inner_lo = "#88a4e0"
    else:
        stops_idle = [(0.0, "#fff5fb"), (0.52, "#ffd9ee"), (1.0, "#e6c6ff")]
        stops_hover = [(0.0, "#ffffff"), (0.52, "#ffe3f3"), (1.0, "#ebd4ff")]
        stops_active = [(0.0, "#e5c4ff"), (1.0, "#ffd2ea")]
        inner_lo = "#b99ad9"

    try:
        img_idle = make_rounded_panel_image(
            width, height, fill_stops=stops_idle, border_color=p["win_border"],
            inner_hi="#ffffff", inner_lo=inner_lo, outer_bg=bg, radius=6, border_width=1,
        )
        img_hover = make_rounded_panel_image(
            width, height, fill_stops=stops_hover, border_color=p["win_border"],
            inner_hi="#ffffff", inner_lo=inner_lo, outer_bg=bg, radius=6, border_width=1,
        )
        img_active = make_rounded_panel_image(
            width, height, fill_stops=stops_active, border_color=p["win_border"],
            inner_hi=inner_lo, inner_lo="#ffffff", outer_bg=bg, radius=6, border_width=1,
        )
    except Exception:
        return tk.Button(
            parent, text=text, command=command, font=FONT_UI_BOLD,
            bg=p["pink_hi"] if variant == "pink" else p["peri_hi"],
            fg=p["text"], relief="raised", bd=2, padx=padx, cursor="hand2",
        )

    assets.button_images.extend([img_idle, img_hover, img_active])

    canvas = tk.Canvas(
        parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0, cursor="hand2",
    )
    bg_item = canvas.create_image(0, 0, image=img_idle, anchor="nw")
    content_w = icon_w + text_w
    start_x = (width - content_w) // 2
    cy = height // 2
    if icon is not None:
        canvas.create_image(start_x, cy, image=icon, anchor="w")
    canvas.create_text(
        start_x + icon_w, cy, text=text, fill=p["text"], font=FONT_UI_BOLD, anchor="w",
    )

    state = {"inside": False}

    def on_enter(_e: Any) -> None:
        state["inside"] = True
        canvas.itemconfigure(bg_item, image=img_hover)

    def on_leave(_e: Any) -> None:
        state["inside"] = False
        canvas.itemconfigure(bg_item, image=img_idle)

    def on_press(_e: Any) -> None:
        canvas.itemconfigure(bg_item, image=img_active)

    def on_release(_e: Any) -> None:
        canvas.itemconfigure(bg_item, image=img_hover if state["inside"] else img_idle)
        if state["inside"]:
            command()

    canvas.bind("<Enter>", on_enter)
    canvas.bind("<Leave>", on_leave)
    canvas.bind("<ButtonPress-1>", on_press)
    canvas.bind("<ButtonRelease-1>", on_release)
    return canvas


def make_heart_checkbutton(
    parent: tk.Widget,
    text: str,
    variable: tk.BooleanVar,
    assets: ThemeAssets,
) -> tk.Checkbutton:
    """Create a Checkbutton with pixel-heart checkbox sprites matching UI_Target.html."""
    p = PALETTE
    heart_off = assets.get("heart_off")
    heart_on = assets.get("heart_on")
    kwargs: dict[str, Any] = {
        "text": f" {text}",
        "variable": variable,
        "font": FONT_UI,
        "bg": p["win_bg"],
        "fg": p["text"],
        "activebackground": p["win_bg"],
        "activeforeground": p["text"],
        "selectcolor": p["win_bg"],
        "anchor": "w",
        "cursor": "hand2",
        "bd": 0,
        "highlightthickness": 0,
    }
    if heart_off is not None and heart_on is not None:
        kwargs["image"] = heart_off
        kwargs["selectimage"] = heart_on
        kwargs["indicatoron"] = False
        kwargs["compound"] = "left"
        kwargs["relief"] = "flat"
        kwargs["padx"] = 2
        kwargs["pady"] = 2
    return tk.Checkbutton(parent, **kwargs)


# ---------------------------------------------------------------------------
# Pixel Radio Scroll List (Canvas-drawn rows so backdrop shows through cleanly!)
# ---------------------------------------------------------------------------

class PixelRadioList(tk.Frame):
    """Scrollable cream list with rounded pastel rows & pixel icons.

    Draws rows directly on a tk.Canvas so the aligned right-half backdrop
    (background.webp) shines cleanly through unselected rows.

    Drop-in replacement for tk.Listbox supporting:
      delete(0, 'end'), insert('end', text, tag=''), selection_set(idx),
      curselection(), and '<<ListboxSelect>>' virtual event.
    """

    _ROW_H = 29
    _ROW_GAP = 3

    def __init__(
        self,
        parent: tk.Widget,
        assets: ThemeAssets,
        *,
        mode: str = "track",
        height_px: int = 110,
        empty_text: str = "No items",
        default_tag: str = "",
        backdrop: BackdropProvider | None = None,
    ) -> None:
        p = PALETTE
        super().__init__(parent, bg=p["cream"])
        self._assets = assets
        self._mode = mode
        self._empty_text = empty_text
        self._default_tag = default_tag
        self._backdrop = backdrop
        self._items: list[tuple[str, str]] = []
        self._selected: int | None = None
        self._hovered: int | None = None
        self._bg_photo: Any = None
        self._bg_id: int | None = None
        self._last_size = (0, 0)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(
            self,
            bg=p["cream"],
            height=height_px,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._canvas.grid(row=0, column=0, sticky="nsew")

        self._sb = ttk.Scrollbar(self, orient="vertical", command=self._on_scroll)
        self._sb.grid(row=0, column=1, sticky="ns", padx=(4, 0))
        self._canvas.configure(yscrollcommand=self._sb.set)

        self._canvas.bind("<Configure>", self._on_configure)
        self._canvas.bind("<MouseWheel>", self._on_wheel)
        self._canvas.bind("<Motion>", self._on_motion)
        self._canvas.bind("<Leave>", self._on_leave)
        self._canvas.bind("<Button-1>", self._on_click)

        if backdrop is not None:
            backdrop.register(self._force_refresh_bg)

        self._render()

    def _on_scroll(self, *args: Any) -> None:
        self._canvas.yview(*args)
        self._sync_bg_pos()

    def _on_wheel(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        total_h = max(1, len(self._items) * (self._ROW_H + self._ROW_GAP))
        if total_h > self._canvas.winfo_height():
            self._canvas.yview_scroll(int(-event.delta / 120), "units")
            self._sync_bg_pos()

    def _sync_bg_pos(self) -> None:
        if self._bg_id is not None:
            self._canvas.coords(self._bg_id, 0, self._canvas.canvasy(0))
            self._canvas.tag_lower(self._bg_id)

    def _force_refresh_bg(self) -> None:
        self._last_size = (0, 0)
        w, h = self._canvas.winfo_width(), self._canvas.winfo_height()
        if w > 8 and h > 8:
            self._paint_bg(w, h)

    def _on_configure(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        w, h = event.width, event.height
        if w > 8 and h > 8 and (w, h) != self._last_size:
            self._paint_bg(w, h)
            self._render()

    def _paint_bg(self, w: int, h: int) -> None:
        self._last_size = (w, h)
        if self._backdrop is not None and self._backdrop.active:
            try:
                self._bg_photo = self._backdrop.make_slice_photo(self._canvas, PALETTE["cream"], w, h)
                if self._bg_id is None:
                    self._bg_id = self._canvas.create_image(0, self._canvas.canvasy(0), image=self._bg_photo, anchor="nw")
                else:
                    self._canvas.itemconfigure(self._bg_id, image=self._bg_photo)
                self._sync_bg_pos()
            except Exception:  # noqa: BLE001
                pass

    def _row_at_y(self, y_canvas: float) -> int | None:
        if not self._items:
            return None
        idx = int(y_canvas // (self._ROW_H + self._ROW_GAP))
        if 0 <= idx < len(self._items):
            return idx
        return None

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        idx = self._row_at_y(self._canvas.canvasy(event.y))
        if idx != self._hovered:
            self._hovered = idx
            self._render()

    def _on_leave(self, _e: Any) -> None:
        if self._hovered is not None:
            self._hovered = None
            self._render()

    def _on_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        idx = self._row_at_y(self._canvas.canvasy(event.y))
        if idx is not None:
            self._select_row(idx)

    # Public Listbox-compatible API
    def delete(self, first: int | str, last: int | str | None = None) -> None:
        if first == 0 and last in ("end", tk.END):
            self._items.clear()
            self._selected = None
            self._hovered = None
        elif isinstance(first, int) and 0 <= first < len(self._items):
            self._items.pop(first)
            if self._selected == first:
                self._selected = None
            elif self._selected is not None and self._selected > first:
                self._selected -= 1
        self._render()

    def insert(self, index: int | str, text: str, tag: str = "") -> None:
        badge = tag or self._default_tag
        if index in ("end", tk.END):
            self._items.append((text, badge))
        else:
            self._items.insert(int(index), (text, badge))
        self._render()

    def selection_set(self, index: int) -> None:
        if 0 <= index < len(self._items):
            self._selected = index
            self._render()

    def clear_selection(self) -> None:
        if self._selected is not None:
            self._selected = None
            self._render()

    def curselection(self) -> tuple[int, ...]:
        if self._selected is not None and 0 <= self._selected < len(self._items):
            return (self._selected,)
        return ()

    def _select_row(self, idx: int) -> None:
        self._selected = idx
        self._render()
        self.event_generate("<<ListboxSelect>>")

    def _render(self) -> None:
        p = PALETTE
        c = self._canvas
        # Delete only row items (keep _bg_id!)
        c.delete("row_item")

        w = max(200, c.winfo_width() if c.winfo_width() > 20 else 600)
        h = max(80, c.winfo_height() if c.winfo_height() > 20 else 110)

        if not self._items:
            c.create_text(
                w // 2,
                h // 2,
                text=self._empty_text,
                fill=p["text_soft"],
                font=FONT_UI,
                tags=("row_item",),
            )
            c.configure(scrollregion=(0, 0, w, h))
            self._sync_bg_pos()
            return

        total_h = len(self._items) * (self._ROW_H + self._ROW_GAP)
        c.configure(scrollregion=(0, 0, w, max(h, total_h)))

        for idx, (text, badge) in enumerate(self._items):
            selected = idx == self._selected
            hovered = idx == self._hovered and not selected
            y0 = idx * (self._ROW_H + self._ROW_GAP) + 1
            y1 = y0 + self._ROW_H - 2
            cy = (y0 + y1) // 2

            if selected:
                c.create_rectangle(
                    2, y0, w - 3, y1,
                    fill="#ffe7f4", outline="#d98cb8", width=1, tags=("row_item",),
                )
            elif hovered:
                c.create_rectangle(
                    2, y0, w - 3, y1,
                    fill="#f2f5ff", outline="#cdd8fa", width=1, tags=("row_item",),
                )

            if self._mode == "queue":
                icon = self._assets.get("heart_radio_on" if selected else "heart_radio_off")
            else:
                icon = self._assets.get("ribbon" if selected else "note_sm")

            x_text = 10
            if icon is not None:
                c.create_image(10, cy, image=icon, anchor="w", tags=("row_item",))
                x_text = 30

            # Badge on right
            badge_w = 0
            if badge:
                if self._mode == "track":
                    badge_w = len(badge) * 7 + 16
                    bx0 = w - 10 - badge_w
                    bx1 = w - 10
                    c.create_rectangle(
                        bx0, cy - 9, bx1, cy + 9,
                        fill="#e8efff", outline=p["border_mid"], width=1, tags=("row_item",),
                    )
                    c.create_text(
                        (bx0 + bx1) // 2, cy, text=badge, fill="#5478d9",
                        font=FONT_PIXEL, tags=("row_item",),
                    )
                else:
                    badge_w = len(badge) * 7 + 10
                    c.create_text(
                        w - 10, cy, text=badge, fill=p["text_soft"],
                        font=FONT_PIXEL, anchor="e", tags=("row_item",),
                    )

            max_chars = max(12, int((w - x_text - badge_w - 20) / 7))
            disp_text = text if len(text) <= max_chars else text[: max_chars - 1] + "…"
            c.create_text(
                x_text,
                cy,
                text=disp_text,
                fill=p["text"],
                font=FONT_UI_BOLD if selected else FONT_UI,
                anchor="w",
                tags=("row_item",),
            )

        self._sync_bg_pos()


# ---------------------------------------------------------------------------
# Pastel Gradient Slider + Stepper Pill (smooth rounded via Pillow)
# ---------------------------------------------------------------------------

class PastelSlider(tk.Frame):
    """Label + rounded stepper pill (▲/▼) on top, smooth pill gradient slider below."""

    def __init__(
        self,
        parent: tk.Widget,
        label: str,
        variable: tk.IntVar | tk.DoubleVar,
        *,
        from_: float,
        to: float,
        step: float = 1.0,
        thumb_glyph: str = "★",
        fmt: Callable[[float], str] | None = None,
        on_change: Callable[[float], None] | None = None,
    ) -> None:
        p = PALETTE
        super().__init__(parent, bg=p["win_bg"])
        self._var = variable
        self._min = float(from_)
        self._max = float(to)
        self._step = float(step)
        self._is_int = isinstance(variable, tk.IntVar)
        self._thumb_glyph = thumb_glyph
        self._fmt = fmt or (lambda v: f"{int(round(v))}" if self._is_int else f"{v:.2f}")
        self._on_change = on_change
        self._thumb_photo: Any = None
        self._track_photo: Any = None

        header = tk.Frame(self, bg=p["win_bg"])
        header.pack(fill="x", pady=(0, 3))

        tk.Label(
            header, text=label, bg=p["win_bg"], fg=p["text"], font=FONT_UI
        ).pack(side="left")

        pill = tk.Frame(
            header,
            bg="#ffffff",
            highlightbackground=p["win_border"],
            highlightthickness=1,
            bd=0,
        )
        pill.pack(side="right")

        self._readout = tk.Label(
            pill,
            text="",
            bg="#ffffff",
            fg=p["text"],
            font=("Segoe UI", 8, "bold"),
            width=6,
            anchor="center",
            padx=2,
            cursor="hand2",
        )
        self._readout.pack(side="left", fill="y")
        self._readout.bind("<Double-Button-1>", self._prompt_exact)

        arrows = tk.Frame(pill, bg="#d8e4ff", highlightbackground=p["win_border"], highlightthickness=1)
        arrows.pack(side="right")

        up_btn = tk.Label(
            arrows, text="▲", bg="#e7eeff", fg=p["text"], font=("Segoe UI", 6),
            width=2, cursor="hand2", padx=1,
        )
        up_btn.pack(side="top")
        up_btn.bind("<Button-1>", lambda _e: self._nudge(self._step))
        up_btn.bind("<Enter>", lambda _e: up_btn.configure(bg="#ffd9ee"))
        up_btn.bind("<Leave>", lambda _e: up_btn.configure(bg="#e7eeff"))

        dn_btn = tk.Label(
            arrows, text="▼", bg="#c4d5ff", fg=p["text"], font=("Segoe UI", 6),
            width=2, cursor="hand2", padx=1,
        )
        dn_btn.pack(side="top")
        dn_btn.bind("<Button-1>", lambda _e: self._nudge(-self._step))
        dn_btn.bind("<Enter>", lambda _e: dn_btn.configure(bg="#ffd9ee"))
        dn_btn.bind("<Leave>", lambda _e: dn_btn.configure(bg="#c4d5ff"))

        self._slider_w = 196
        self._slider_h = 22
        self._track_pad = 10
        self._canvas = tk.Canvas(
            self,
            width=self._slider_w,
            height=self._slider_h,
            bg=p["win_bg"],
            highlightthickness=0,
            cursor="hand2",
        )
        self._canvas.pack(fill="x", expand=True)
        self._canvas.bind("<Configure>", self._on_resize)
        self._canvas.bind("<Button-1>", self._on_drag)
        self._canvas.bind("<B1-Motion>", self._on_drag)

        try:
            self._thumb_photo = make_rounded_panel_image(
                18, 18,
                fill_stops=[(0.0, "#fff5b8"), (1.0, "#ffd54f")],
                border_color=p["win_border"],
                inner_hi="#ffffff",
                outer_bg=p["win_bg"],
                radius=4,
                border_width=1,
            )
        except Exception:
            self._thumb_photo = None

        self._var.trace_add("write", lambda *_a: self._redraw())
        self._redraw()

    def _on_resize(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if event.width > 40:
            self._slider_w = event.width
            self._redraw()

    def _get_clamped(self) -> float:
        try:
            v = float(self._var.get())
        except Exception:
            v = self._min
        return max(self._min, min(self._max, v))

    def _set_value(self, raw: float) -> None:
        clamped = max(self._min, min(self._max, raw))
        snapped = round(clamped / self._step) * self._step
        snapped = max(self._min, min(self._max, snapped))
        if self._is_int:
            self._var.set(int(round(snapped)))
        else:
            self._var.set(round(snapped, 2))
        self._redraw()
        if self._on_change:
            self._on_change(snapped)

    def _nudge(self, delta: float) -> None:
        self._set_value(self._get_clamped() + delta)

    def _on_drag(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        x0 = self._track_pad
        x1 = max(x0 + 10, self._slider_w - self._track_pad)
        frac = max(0.0, min(1.0, (event.x - x0) / (x1 - x0)))
        val = self._min + frac * (self._max - self._min)
        self._set_value(val)

    def _prompt_exact(self, _event: Any) -> None:
        import tkinter.simpledialog as sd
        val = sd.askfloat(
            "Set value", "Enter value:", initialvalue=self._get_clamped(),
            minvalue=self._min, maxvalue=self._max, parent=self,
        )
        if val is not None:
            self._set_value(val)

    def _render_pill_track(self, w: int, h: int, frac: float) -> Any:
        from PIL import Image, ImageDraw, ImageTk  # type: ignore

        p = PALETTE
        ss = 2
        w2, h2 = w * ss, h * ss
        x0, x1 = self._track_pad * ss, (w - self._track_pad) * ss
        ty0, ty1 = 4 * ss, h2 - 4 * ss
        rad = (ty1 - ty0) // 2

        img = Image.new("RGBA", (w2, h2), (*_hex_rgb(p["win_bg"]), 255))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([x0, ty0, x1, ty1], radius=rad, fill=(255, 255, 255, 255))

        thumb_x = int(x0 + frac * (x1 - x0))
        fill_w = max(0, thumb_x - x0)
        if fill_w > 2:
            bar = Image.new("RGBA", (x1 - x0 + 1, ty1 - ty0 + 1), (0, 0, 0, 0))
            bpx = bar.load()
            stops = [_hex_rgb("#ff9ecd"), _hex_rgb("#c8b6ff"), _hex_rgb("#8ec5fc")]
            span = max(1, x1 - x0)
            for dx in range(min(fill_w, span)):
                t = dx / span
                rgb = _lerp_color(stops[0], stops[1], t / 0.6) if t < 0.6 else _lerp_color(stops[1], stops[2], (t - 0.6) / 0.4)
                for dy in range(ty1 - ty0 + 1):
                    bpx[dx, dy] = (*rgb, 255)
            mask = Image.new("L", (x1 - x0 + 1, ty1 - ty0 + 1), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, x1 - x0, ty1 - ty0], radius=rad, fill=255)
            img.paste(bar, (x0, ty0), mask)

        draw.rounded_rectangle([x0, ty0, x1, ty1], radius=rad, outline=(*_hex_rgb(p["win_border"]), 255), width=2)
        return ImageTk.PhotoImage(img.resize((w, h), Image.Resampling.LANCZOS))

    def _redraw(self) -> None:
        p = PALETTE
        val = self._get_clamped()
        self._readout.configure(text=self._fmt(val))

        c = self._canvas
        c.delete("all")
        w = max(60, self._slider_w)
        h = self._slider_h
        cy = h // 2
        x0 = self._track_pad
        x1 = max(x0 + 10, w - self._track_pad)
        frac = (val - self._min) / max(1e-6, self._max - self._min)
        thumb_x = int(x0 + frac * (x1 - x0))

        try:
            self._track_photo = self._render_pill_track(w, h, frac)
            c.create_image(0, 0, image=self._track_photo, anchor="nw")
        except Exception:
            c.create_rectangle(x0, cy - 5, x1, cy + 5, fill="#ffffff", outline=p["win_border"])

        if self._thumb_photo is not None:
            c.create_image(thumb_x, cy, image=self._thumb_photo, anchor="center")
        else:
            c.create_rectangle(thumb_x - 8, cy - 8, thumb_x + 8, cy + 8, fill="#ffe373", outline=p["win_border"])

        c.create_text(
            thumb_x, cy, text=self._thumb_glyph, fill=p["pink_deep"], font=("Segoe UI", 8, "bold")
        )


# ---------------------------------------------------------------------------
# Static PixelArtAkane Avatar Card (no sleepy/cheer toggle)
# ---------------------------------------------------------------------------

class AkaneMascotCard(RoundedBox):
    """Static avatar card displaying assets/PixelArtAkane.png inside Key Preview."""

    def __init__(self, parent: tk.Widget) -> None:
        p = PALETTE
        super().__init__(
            parent,
            fill_stops=[(0.0, "#fff8fc"), (1.0, "#fff8fc")],
            border_color=p["win_border"],
            inner_hi="#ffffff",
            outer_bg=p["key_well_top"],
            radius=8,
            border_width=2,
            pad_x=6,
            pad_y=6,
            width=84,
            height=106,
        )
        self._avatar_photo: Any = None
        avatar_path = _ASSETS_DIR / "PixelArtAkane.png"

        if avatar_path.exists():
            try:
                from PIL import Image, ImageOps, ImageTk  # type: ignore

                im = Image.open(avatar_path).convert("RGBA")
                bbox = im.getbbox()
                if bbox:
                    im = im.crop(bbox)
                im = ImageOps.contain(im, (70, 74), method=Image.Resampling.LANCZOS)
                self._avatar_photo = ImageTk.PhotoImage(im)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not load PixelArtAkane.png: %s", exc)

        if self._avatar_photo is not None:
            tk.Label(self.body, image=self._avatar_photo, bg="#fff8fc").pack(expand=True)
        else:
            tk.Label(self.body, text="♪", bg="#fff8fc", fg=p["pink_deep"], font=FONT_TITLE).pack(expand=True)

        tk.Label(
            self.body, text="AKANE ★", bg="#fff8fc", fg=p["pink_deep"], font=("Consolas", 8, "bold")
        ).pack(pady=(2, 0))
