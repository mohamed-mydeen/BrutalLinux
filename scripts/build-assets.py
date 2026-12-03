#!/usr/bin/env python3
"""Generate and validate original BRUTALinux Light/Dark wallpapers and XCursor themes."""

from __future__ import annotations

import argparse
import configparser
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import cairo
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "tokens" / "tokens.json"
WALLPAPERS_DIR = ROOT / "assets" / "wallpapers"
WALLPAPERS_4K_DIR = WALLPAPERS_DIR / "4k"
CURSORS_DIR = ROOT / "themes" / "cursors"

CURSOR_SIZES = (24, 32, 48)

CURSOR_ALIASES = {
    "default": "left_ptr",
    "arrow": "left_ptr",
    "top_left_arrow": "left_ptr",
    "pointer": "hand2",
    "hand": "hand2",
    "hand1": "hand2",
    "text": "xterm",
    "ibeam": "xterm",
    "cross": "crosshair",
    "tcross": "crosshair",
    "wait": "watch",
    "progress": "left_ptr_watch",
    "half-busy": "left_ptr_watch",
    "grab": "move",
    "grabbing": "move",
    "fleur": "move",
    "all-scroll": "move",
    "alias": "link",
    "dnd-link": "link",
    "dnd-copy": "copy",
    "not-allowed": "crossed_circle",
    "no-drop": "crossed_circle",
    "pirate": "crossed_circle",
    "help": "question_arrow",
    "ew-resize": "sb_h_double_arrow",
    "h_double_arrow": "sb_h_double_arrow",
    "col-resize": "sb_h_double_arrow",
    "ns-resize": "sb_v_double_arrow",
    "v_double_arrow": "sb_v_double_arrow",
    "row-resize": "sb_v_double_arrow",
    "nwse-resize": "bd_double_arrow",
    "size_fdiag": "bd_double_arrow",
    "nesw-resize": "fd_double_arrow",
    "size_bdiag": "fd_double_arrow",
    "n-resize": "top_side",
    "s-resize": "bottom_side",
    "w-resize": "left_side",
    "e-resize": "right_side",
    "nw-resize": "top_left_corner",
    "ne-resize": "top_right_corner",
    "sw-resize": "bottom_left_corner",
    "se-resize": "bottom_right_corner",
    # Legacy X11 hash names used by Cinnamon / GTK / Qt
    "00008160000006810000408080010102": "sb_v_double_arrow",
    "028006030e0e7ebffc7f7070c0600140": "sb_h_double_arrow",
    "03b6e0fcb3499374a867c041f52298f0": "crossed_circle",
    "08e8e1c95fe2fc01f976f1e063a24ccd": "left_ptr_watch",
    "1081e37283d90000800003c07f3ef6bf": "copy",
    "14fef782d02440884392942c11205230": "sb_h_double_arrow",
    "2870a09082c103050810ffdffffe0204": "sb_v_double_arrow",
    "3085a0e285430894940527032f8b26df": "link",
    "3ecb610c1bf2410f44200f48c40d3599": "left_ptr_watch",
    "4498f0e0c1937ffe01fd06f973665830": "move",
    "5c6cd98b3f3ebcb1f9c7f1c204630408": "question_arrow",
    "6407b0e94181790501fd1e167b474872": "copy",
    "640fb0e74195791501fd1ed57b41487f": "link",
    "9081237383d90e509aa00f00170e968f": "move",
    "9d800788f1b08800ae810202380a0822": "hand2",
}


def hex_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
        alpha,
    )


def build_wallpapers(data: dict) -> dict[str, str]:
    yellow = data["primitives"]["color"]["yellow"]["500"]
    black = data["primitives"]["color"]["black"]["pure"]
    wallpapers: dict[str, str] = {}

    for mode in ("light", "dark"):
        t = data["themes"][mode]
        bg = t["bg"]["canvas"]
        surface = t["bg"]["surface"]
        surface_alt = t["bg"]["surfaceAlt"]
        border = t["border"]["primary"]
        shadow = t["shadow"]["color"]
        grid_stroke = "#E5E1D3" if mode == "light" else "#1F1F1F"
        accent_block = yellow
        contrast_block = black if mode == "light" else surface

        # 1. Neo-Brutalist Architectural Blocks (3840x2160)
        wallpapers[f"brutal-{mode}-blocks.svg"] = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <defs>
    <pattern id="grid-{mode}" width="120" height="120" patternUnits="userSpaceOnUse">
      <path d="M 120 0 L 0 0 0 120" fill="none" stroke="{grid_stroke}" stroke-width="3"/>
    </pattern>
  </defs>
  <rect width="3840" height="2160" fill="{bg}"/>
  <rect width="3840" height="2160" fill="url(#grid-{mode})"/>
  <rect x="260" y="260" width="960" height="540" fill="{shadow}"/>
  <rect x="220" y="220" width="960" height="540" fill="{accent_block}" stroke="{border}" stroke-width="12"/>
  <rect x="300" y="300" width="220" height="60" fill="{black}"/>
  <rect x="2520" y="1280" width="1040" height="620" fill="{shadow}"/>
  <rect x="2480" y="1240" width="1040" height="620" fill="{surface}" stroke="{border}" stroke-width="12"/>
  <rect x="2560" y="1320" width="420" height="140" fill="{accent_block}" stroke="{border}" stroke-width="8"/>
  <rect x="1480" y="760" width="880" height="640" fill="{shadow}"/>
  <rect x="1440" y="720" width="880" height="640" fill="{contrast_block}" stroke="{border}" stroke-width="12"/>
  <rect x="1520" y="800" width="720" height="480" fill="none" stroke="{yellow}" stroke-width="10"/>
  <polygon points="2480,220 3520,220 3520,520 2780,520" fill="{accent_block}" stroke="{border}" stroke-width="12"/>
</svg>
"""

        # 2. Neo-Brutalist Minimal Grid + Hazard Corner (3840x2160)
        wallpapers[f"brutal-{mode}-grid.svg"] = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <defs>
    <pattern id="tech-grid-{mode}" width="96" height="96" patternUnits="userSpaceOnUse">
      <path d="M 96 0 L 0 0 0 96" fill="none" stroke="{grid_stroke}" stroke-width="2.5"/>
    </pattern>
    <pattern id="hazard-{mode}" width="96" height="96" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="48" height="96" fill="{yellow}"/>
      <rect x="48" width="48" height="96" fill="{black}"/>
    </pattern>
  </defs>
  <rect width="3840" height="2160" fill="{bg}"/>
  <rect width="3840" height="2160" fill="url(#tech-grid-{mode})"/>
  <rect x="72" y="72" width="3696" height="2016" fill="none" stroke="{border}" stroke-width="10"/>
  <rect x="160" y="160" width="680" height="96" fill="url(#hazard-{mode})" stroke="{border}" stroke-width="10"/>
  <rect x="3020" y="1820" width="660" height="180" fill="{shadow}"/>
  <rect x="3000" y="1800" width="660" height="180" fill="{surface_alt}" stroke="{border}" stroke-width="10"/>
  <rect x="3040" y="1840" width="120" height="100" fill="{yellow}" stroke="{border}" stroke-width="8"/>
  <rect x="3200" y="1860" width="400" height="24" fill="{border}"/>
  <rect x="3200" y="1910" width="280" height="24" fill="{border}"/>
</svg>
"""

        # 3. Diagonal Hazard Stripes + Monolith Frame (3840x2160)
        wallpapers[f"brutal-{mode}-stripes.svg"] = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <defs>
    <pattern id="diag-{mode}" width="160" height="160" patternUnits="userSpaceOnUse" patternTransform="rotate(-35)">
      <rect width="80" height="160" fill="{yellow}"/>
      <rect x="80" width="80" height="160" fill="{black}"/>
    </pattern>
  </defs>
  <rect width="3840" height="2160" fill="{bg}"/>
  <polygon points="0,0 1650,0 920,2160 0,2160" fill="url(#diag-{mode})"/>
  <line x1="1650" y1="0" x2="920" y2="2160" stroke="{border}" stroke-width="18"/>
  <rect x="1640" y="540" width="1560" height="1080" fill="{shadow}"/>
  <rect x="1600" y="500" width="1560" height="1080" fill="{surface}" stroke="{border}" stroke-width="14"/>
  <rect x="1600" y="500" width="1560" height="160" fill="{yellow}" stroke="{border}" stroke-width="14"/>
  <rect x="1700" y="780" width="440" height="440" fill="{contrast_block}" stroke="{border}" stroke-width="10"/>
  <rect x="2240" y="780" width="760" height="90" fill="{border}"/>
  <rect x="2240" y="930" width="540" height="90" fill="{border}"/>
  <rect x="2240" y="1080" width="320" height="140" fill="{yellow}" stroke="{border}" stroke-width="10"/>
</svg>
"""

        # 4. Minimalist Centered Monolith (3840x2160)
        wallpapers[f"brutal-{mode}-monolith.svg"] = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <rect width="3840" height="2160" fill="{bg}"/>
  <rect x="1520" y="320" width="880" height="1560" fill="{shadow}"/>
  <rect x="1480" y="280" width="880" height="1560" fill="{contrast_block}" stroke="{border}" stroke-width="14"/>
  <rect x="1580" y="380" width="680" height="320" fill="{yellow}" stroke="{border}" stroke-width="10"/>
  <rect x="1580" y="780" width="200" height="200" fill="{surface}" stroke="{border}" stroke-width="10"/>
  <rect x="1840" y="780" width="420" height="200" fill="{surface_alt}" stroke="{border}" stroke-width="10"/>
  <rect x="1580" y="1620" width="680" height="100" fill="{yellow}"/>
</svg>
"""

        # 5. Abstract Geometric Bauhaus Composition (3840x2160)
        wallpapers[f"brutal-{mode}-bauhaus.svg"] = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <rect width="3840" height="2160" fill="{bg}"/>
  <circle cx="1180" cy="1080" r="620" fill="{shadow}"/>
  <circle cx="1140" cy="1040" r="620" fill="{yellow}" stroke="{border}" stroke-width="14"/>
  <polygon points="1840,360 3260,360 3260,1780" fill="{contrast_block}" stroke="{border}" stroke-width="14"/>
  <rect x="2080" y="1200" width="680" height="620" fill="{shadow}"/>
  <rect x="2040" y="1160" width="680" height="620" fill="{surface}" stroke="{border}" stroke-width="14"/>
  <circle cx="2380" cy="1470" r="170" fill="{black}" stroke="{yellow}" stroke-width="14"/>
  <rect x="340" y="1640" width="1120" height="140" fill="{border}"/>
</svg>
"""

        # 6. Asymmetric Diagonal Split (3840x2160)
        split_fill = yellow if mode == "light" else surface
        wallpapers[f"brutal-{mode}-split.svg"] = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <rect width="3840" height="2160" fill="{bg}"/>
  <polygon points="0,0 2420,0 1680,2160 0,2160" fill="{split_fill}"/>
  <line x1="2420" y1="0" x2="1680" y2="2160" stroke="{border}" stroke-width="20"/>
  <rect x="2660" y="340" width="760" height="760" fill="{shadow}"/>
  <rect x="2620" y="300" width="760" height="760" fill="{yellow}" stroke="{border}" stroke-width="14"/>
  <rect x="2720" y="400" width="240" height="240" fill="{black}"/>
  <rect x="360" y="1460" width="920" height="360" fill="{shadow}"/>
  <rect x="320" y="1420" width="920" height="360" fill="{contrast_block}" stroke="{border}" stroke-width="14"/>
  <rect x="400" y="1520" width="380" height="60" fill="{yellow}"/>
  <rect x="400" y="1620" width="640" height="60" fill="{yellow}"/>
</svg>
"""

        # 7. Abstract Geometric Tile Matrix (3840x2160)
        tile_rects: list[str] = []
        highlights = {(1, 1), (2, 4), (3, 2), (4, 6)}
        dark_cells = {(0, 3), (1, 6), (2, 1), (3, 5), (4, 2)}
        for r in range(5):
            for c_idx in range(8):
                x = 240 + c_idx * 430
                y = 200 + r * 360
                if (r, c_idx) in highlights:
                    tile_rects.append(f'  <rect x="{x + 22}" y="{y + 22}" width="340" height="280" fill="{shadow}"/>')
                    tile_rects.append(f'  <rect x="{x}" y="{y}" width="340" height="280" fill="{yellow}" stroke="{border}" stroke-width="10"/>')
                elif (r, c_idx) in dark_cells:
                    tile_rects.append(f'  <rect x="{x + 18}" y="{y + 18}" width="340" height="280" fill="{shadow}"/>')
                    tile_rects.append(f'  <rect x="{x}" y="{y}" width="340" height="280" fill="{contrast_block}" stroke="{border}" stroke-width="10"/>')
                else:
                    tile_rects.append(f'  <rect x="{x}" y="{y}" width="340" height="280" fill="{surface_alt}" stroke="{border}" stroke-width="6"/>')
        tiles_xml = "\n".join(tile_rects)
        wallpapers[f"brutal-{mode}-matrix.svg"] = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <rect width="3840" height="2160" fill="{bg}"/>
{tiles_xml}
</svg>
"""
    return wallpapers


def cursor_colors(data: dict, mode: str) -> dict[str, tuple[float, float, float, float]]:
    yellow = data["primitives"]["color"]["yellow"]["500"]
    black = data["primitives"]["color"]["black"]["pure"]
    danger = data["themes"][mode]["status"]["danger"]
    info = data["themes"][mode]["status"]["info"]
    if mode == "light":
        return {
            "fill": hex_rgba(black),
            "stroke": hex_rgba(yellow),
            "accent": hex_rgba(yellow),
            "danger": hex_rgba(danger),
            "info": hex_rgba(info),
        }
    return {
        "fill": hex_rgba(yellow),
        "stroke": hex_rgba(black),
        "accent": hex_rgba(black),
        "danger": hex_rgba(danger),
        "info": hex_rgba(info),
    }


def draw_poly_cursor(ctx: cairo.Context, s: float, pts: list[tuple[float, float]], fill, stroke) -> None:
    ctx.move_to(pts[0][0] * s, pts[0][1] * s)
    for x, y in pts[1:]:
        ctx.line_to(x * s, y * s)
    ctx.close_path()
    ctx.set_source_rgba(*fill)
    ctx.fill_preserve()
    ctx.set_source_rgba(*stroke)
    ctx.set_line_width(max(1.5, 2.0 * s))
    ctx.set_line_join(cairo.LINE_JOIN_MITER)
    ctx.stroke()


def render_cursor_png(name: str, size: int, cols: dict, out_path: Path, frame: int = 0) -> None:
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)
    s = size / 24.0
    fill, stroke, accent = cols["fill"], cols["stroke"], cols["accent"]

    arrow_pts = [(3, 2), (3, 19), (7.5, 14.5), (10.5, 21), (13.5, 19.5), (10.5, 13), (16.5, 13)]

    if name in ("left_ptr", "left_ptr_watch", "copy", "link", "question_arrow"):
        draw_poly_cursor(ctx, s, arrow_pts, fill, stroke)
        if name == "left_ptr_watch":
            angle = frame * (math.pi / 4.0)
            cx, cy, r = 17.5 * s, 17.5 * s, 4.0 * s
            ctx.rectangle(cx - r, cy - r, r * 2, r * 2)
            ctx.set_source_rgba(*fill)
            ctx.fill_preserve()
            ctx.set_source_rgba(*stroke)
            ctx.set_line_width(1.5 * s)
            ctx.stroke()
            ctx.move_to(cx, cy)
            ctx.line_to(cx + math.cos(angle) * (r * 0.7), cy + math.sin(angle) * (r * 0.7))
            ctx.set_source_rgba(*accent)
            ctx.set_line_width(2.0 * s)
            ctx.stroke()
        elif name in ("copy", "link", "question_arrow"):
            ctx.rectangle(14 * s, 14 * s, 8 * s, 8 * s)
            ctx.set_source_rgba(*cols["info"] if name == "link" else accent)
            ctx.fill_preserve()
            ctx.set_source_rgba(*stroke)
            ctx.set_line_width(1.5 * s)
            ctx.stroke()
    elif name == "hand2":
        hand_pts = [(8, 2), (11, 2), (11, 9), (19, 9), (19, 19), (7, 19), (4, 13), (6, 11), (8, 13)]
        draw_poly_cursor(ctx, s, hand_pts, fill, stroke)
    elif name == "xterm":
        bar = [(9, 3), (15, 3), (15, 5.5), (13, 5.5), (13, 18.5), (15, 18.5), (15, 21), (9, 21), (9, 18.5), (11, 18.5), (11, 5.5), (9, 5.5)]
        draw_poly_cursor(ctx, s, bar, fill, stroke)
    elif name == "crosshair":
        for rect in ((10.5, 2, 3, 20), (2, 10.5, 20, 3)):
            ctx.rectangle(rect[0] * s, rect[1] * s, rect[2] * s, rect[3] * s)
            ctx.set_source_rgba(*fill)
            ctx.fill_preserve()
            ctx.set_source_rgba(*stroke)
            ctx.set_line_width(1.2 * s)
            ctx.stroke()
    elif name == "watch":
        cx, cy = 12 * s, 12 * s
        ctx.rectangle(4 * s, 4 * s, 16 * s, 16 * s)
        ctx.set_source_rgba(*fill)
        ctx.fill_preserve()
        ctx.set_source_rgba(*stroke)
        ctx.set_line_width(2.0 * s)
        ctx.stroke()
        angle = frame * (math.pi / 4.0)
        ctx.move_to(cx, cy)
        ctx.line_to(cx + math.cos(angle) * (5 * s), cy + math.sin(angle) * (5 * s))
        ctx.set_source_rgba(*accent)
        ctx.set_line_width(2.2 * s)
        ctx.stroke()
    elif name == "crossed_circle":
        ctx.rectangle(4 * s, 4 * s, 16 * s, 16 * s)
        ctx.set_source_rgba(*cols["danger"])
        ctx.fill_preserve()
        ctx.set_source_rgba(*stroke)
        ctx.set_line_width(2.0 * s)
        ctx.stroke()
        ctx.move_to(7 * s, 7 * s)
        ctx.line_to(17 * s, 17 * s)
        ctx.move_to(17 * s, 7 * s)
        ctx.line_to(7 * s, 17 * s)
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.set_line_width(2.5 * s)
        ctx.stroke()
    elif name in ("move", "sb_h_double_arrow", "left_side", "right_side"):
        pts = [(2, 12), (7, 7), (7, 10), (17, 10), (17, 7), (22, 12), (17, 17), (17, 14), (7, 14), (7, 17)]
        draw_poly_cursor(ctx, s, pts, fill, stroke)
    elif name in ("sb_v_double_arrow", "top_side", "bottom_side"):
        pts = [(12, 2), (17, 7), (14, 7), (14, 17), (17, 17), (12, 22), (7, 17), (10, 17), (10, 7), (7, 7)]
        draw_poly_cursor(ctx, s, pts, fill, stroke)
    elif name in ("bd_double_arrow", "top_left_corner", "bottom_right_corner"):
        pts = [(4, 4), (11, 4), (9, 6), (18, 15), (20, 13), (20, 20), (13, 20), (15, 18), (6, 9), (4, 11)]
        draw_poly_cursor(ctx, s, pts, fill, stroke)
    else:
        # fd_double_arrow, top_right_corner, bottom_left_corner
        pts = [(20, 4), (13, 4), (15, 6), (6, 15), (4, 13), (4, 20), (11, 20), (9, 18), (18, 9), (20, 11)]
        draw_poly_cursor(ctx, s, pts, fill, stroke)

    surface.write_to_png(str(out_path))


HOTSPOTS = {
    "left_ptr": (3, 2),
    "left_ptr_watch": (3, 2),
    "copy": (3, 2),
    "link": (3, 2),
    "question_arrow": (3, 2),
    "hand2": (9, 2),
    "xterm": (12, 12),
    "crosshair": (12, 12),
    "watch": (12, 12),
    "crossed_circle": (12, 12),
    "move": (12, 12),
    "sb_h_double_arrow": (12, 12),
    "sb_v_double_arrow": (12, 12),
    "bd_double_arrow": (12, 12),
    "fd_double_arrow": (12, 12),
    "top_side": (12, 12),
    "bottom_side": (12, 12),
    "left_side": (12, 12),
    "right_side": (12, 12),
    "top_left_corner": (12, 12),
    "top_right_corner": (12, 12),
    "bottom_left_corner": (12, 12),
    "bottom_right_corner": (12, 12),
}


def build_cursor_theme(data: dict, mode: str) -> None:
    pack_dir = CURSORS_DIR / mode
    cursors_out = pack_dir / "cursors"
    cursors_out.mkdir(parents=True, exist_ok=True)
    cols = cursor_colors(data, mode)
    theme_label = f"BRUTALinux-Cursors-{mode.capitalize()}"

    (pack_dir / "index.theme").write_text(
        f"[Icon Theme]\nName={theme_label}\nComment=Yellow + Black Neo-Brutalist {mode.capitalize()} cursors\n",
        encoding="utf-8",
    )
    (pack_dir / "cursor.theme").write_text(
        f"[Icon Theme]\nInherits={theme_label}\n",
        encoding="utf-8",
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for name, (hx, hy) in HOTSPOTS.items():
            cfg_lines: list[str] = []
            frames = 4 if name in ("watch", "left_ptr_watch") else 1
            for size in CURSOR_SIZES:
                sx = round(hx * size / 24.0)
                sy = round(hy * size / 24.0)
                for f in range(frames):
                    png = tmp / f"{name}_{size}_{f}.png"
                    render_cursor_png(name, size, cols, png, frame=f)
                    delay = " 120" if frames > 1 else ""
                    cfg_lines.append(f"{size} {sx} {sy} {png}{delay}")
            cfg_path = tmp / f"{name}.cursor"
            cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
            proc = subprocess.run(
                ["xcursorgen", str(cfg_path), str(cursors_out / name)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"xcursorgen failed for {name}: {proc.stderr.strip()}")

    for alias, target in CURSOR_ALIASES.items():
        alias_path = cursors_out / alias
        if alias_path.exists() or alias_path.is_symlink():
            alias_path.unlink()
        alias_path.symlink_to(target)


def render_wallpaper_4k_png(svg_path: Path, png_path: Path) -> None:
    import gi

    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf

    pix = GdkPixbuf.Pixbuf.new_from_file_at_size(str(svg_path), 3840, 2160)
    pix_mode = "RGBA" if pix.get_has_alpha() else "RGB"
    img = Image.frombytes(
        pix_mode,
        (pix.get_width(), pix.get_height()),
        pix.get_pixels(),
        "raw",
        pix_mode,
        pix.get_rowstride(),
    )
    quantized = img.convert("RGB").quantize(
        colors=16,
        method=Image.Quantize.FASTOCTREE,
        dither=Image.Dither.NONE,
    )
    quantized.convert("RGB").save(png_path, format="PNG", optimize=True)


def validate_wallpapers(wallpapers: dict[str, str]) -> list[str]:
    errors: list[str] = []
    try:
        import gi

        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
    except (ImportError, ValueError):
        GdkPixbuf = None

    for name in wallpapers:
        path = WALLPAPERS_DIR / name
        if not path.exists():
            errors.append(f"Missing wallpaper: {path}")
            continue
        proc = subprocess.run(["xmllint", "--noout", str(path)], capture_output=True, text=True)
        if proc.returncode != 0:
            errors.append(f"{path}: xmllint failed: {proc.stderr.strip()}")
            continue
        if GdkPixbuf is not None:
            try:
                pix = GdkPixbuf.Pixbuf.new_from_file(str(path))
                if pix.get_width() != 3840 or pix.get_height() != 2160:
                    errors.append(f"{path}: unexpected SVG size {pix.get_width()}x{pix.get_height()}")
            except Exception as exc:
                errors.append(f"{path}: GdkPixbuf decode failed: {exc}")

        png_path = WALLPAPERS_4K_DIR / f"{path.stem}-4k.png"
        if not png_path.exists():
            errors.append(f"Missing optimized 4K PNG: {png_path}")
            continue
        try:
            with Image.open(png_path) as im:
                if im.format != "PNG" or im.size != (3840, 2160):
                    errors.append(f"{png_path}: invalid 4K PNG ({im.format}, {im.size})")
        except Exception as exc:
            errors.append(f"{png_path}: PIL open failed: {exc}")
    return errors


def validate_cursors(mode: str) -> list[str]:
    errors: list[str] = []
    pack_dir = CURSORS_DIR / mode
    for fname in ("index.theme", "cursor.theme"):
        fpath = pack_dir / fname
        if not fpath.exists():
            errors.append(f"Missing {fpath}")
            continue
        cp = configparser.ConfigParser()
        cp.read(fpath, encoding="utf-8")
        if "Icon Theme" not in cp:
            errors.append(f"{fpath}: missing [Icon Theme]")

    cursors_dir = pack_dir / "cursors"
    for name in HOTSPOTS:
        cpath = cursors_dir / name
        if not cpath.exists():
            errors.append(f"Missing compiled cursor: {cpath}")
            continue
        if cpath.read_bytes()[:4] != b"Xcur":
            errors.append(f"Invalid XCursor magic header in {cpath}")

    for alias, target in CURSOR_ALIASES.items():
        apath = cursors_dir / alias
        if not apath.is_symlink() or not apath.resolve().exists():
            errors.append(f"Broken cursor alias: {apath} -> {target}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Generate wallpapers and 4K PNGs.")
    parser.add_argument("--cursors", action="store_true", help="Also rebuild cursor themes when --write is set.")
    args = parser.parse_args()

    data = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    wallpapers = build_wallpapers(data)
    errors: list[str] = []

    if args.write:
        WALLPAPERS_DIR.mkdir(parents=True, exist_ok=True)
        WALLPAPERS_4K_DIR.mkdir(parents=True, exist_ok=True)
        for name, svg in wallpapers.items():
            svg_path = WALLPAPERS_DIR / name
            svg_path.write_text(svg, encoding="utf-8")
            render_wallpaper_4k_png(svg_path, WALLPAPERS_4K_DIR / f"{svg_path.stem}-4k.png")
        if args.cursors:
            for mode in ("light", "dark"):
                build_cursor_theme(data, mode)
    else:
        for name, svg in wallpapers.items():
            path = WALLPAPERS_DIR / name
            if not path.exists() or path.read_text(encoding="utf-8") != svg:
                errors.append(f"Stale wallpaper: {path}")

    errors.extend(validate_wallpapers(wallpapers))
    for mode in ("light", "dark"):
        errors.extend(validate_cursors(mode))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print("OK: BRUTALinux Light/Dark wallpapers and XCursor themes built and verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
