#!/usr/bin/env python3
"""Build and validate BRUTALinux Cinnamon, Metacity, GTK 3 & GTK 4 Light/Dark themes."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "tokens" / "tokens.json"
CINNAMON_DIR = ROOT / "themes" / "cinnamon"
METACITY_DIR = ROOT / "themes" / "metacity-1"
GTK3_DIR = ROOT / "themes" / "gtk-3.0"
GTK4_DIR = ROOT / "themes" / "gtk-4.0"
PLANK_DIR = ROOT / "themes" / "plank"

BUTTON_FUNCTIONS = (
    "close",
    "maximize",
    "minimize",
    "menu",
    "shade",
    "unshade",
    "stick",
    "unstick",
)


def render_tokens_scss(data: dict, mode: str) -> str:
    p = data["primitives"]
    t = data["themes"][mode]
    yellow = p["color"]["yellow"]["500"]
    black = p["color"]["black"]["pure"]
    wm_bg = t["bg"]["surfaceAlt"] if mode == "light" else t["bg"]["canvas"]
    wm_title = black if mode == "light" else yellow
    lines = [
        f"// Auto-generated from tokens/tokens.json ({mode}) — do not edit manually.",
        f"$brutal-font-sans: {p['typography']['fontSans']};",
        f"$brutal-font-mono: {p['typography']['fontMono']};",
        f"$brutal-border-sm: {p['border']['widthSm']};",
        f"$brutal-border-md: {p['border']['widthMd']};",
        f"$brutal-border-lg: {p['border']['widthLg']};",
        f"$brutal-radius-none: {p['border']['radiusNone']};",
        f"$brutal-radius-sm: {p['border']['radiusSm']};",
        f"$brutal-radius-md: {p['border']['radiusMd']};",
        f"$brutal-bg-canvas: {t['bg']['canvas']};",
        f"$brutal-bg-surface: {t['bg']['surface']};",
        f"$brutal-bg-surface-alt: {t['bg']['surfaceAlt']};",
        f"$brutal-bg-accent: {t['bg']['accent']};",
        f"$brutal-bg-accent-hover: {t['bg']['accentHover']};",
        f"$brutal-bg-inverse: {t['bg']['inverse']};",
        f"$brutal-fg-primary: {t['fg']['primary']};",
        f"$brutal-fg-secondary: {t['fg']['secondary']};",
        f"$brutal-fg-muted: {t['fg']['muted']};",
        f"$brutal-fg-on-accent: {t['fg']['onAccent']};",
        f"$brutal-fg-on-inverse: {t['fg']['onInverse']};",
        f"$brutal-fg-on-danger: {t['fg']['onDanger']};",
        f"$brutal-border-primary: {t['border']['primary']};",
        f"$brutal-border-subtle: {t['border']['subtle']};",
        f"$brutal-border-accent: {t['border']['accent']};",
        f"$brutal-shadow-sm: {t['shadow']['sm']};",
        f"$brutal-shadow-md: {t['shadow']['md']};",
        f"$brutal-shadow-lg: {t['shadow']['lg']};",
        f"$brutal-focus-ring: {t['focus']['ring']};",
        f"$brutal-status-danger: {t['status']['danger']};",
        f"$brutal-status-success: {t['status']['success']};",
        f"$brutal-status-info: {t['status']['info']};",
        f"$brutal-status-warning: {t['status']['warning']};",
        f"$brutal-wm-bg: {wm_bg};",
        f"$brutal-wm-title: {wm_title};",
    ]
    return "\n".join(lines) + "\n"


def render_cinnamon_svgs(data: dict, mode: str) -> dict[str, str]:
    t = data["themes"][mode]
    bg = t["bg"]["surface"]
    accent = t["bg"]["accent"]
    border = t["border"]["primary"]
    on_accent = t["fg"]["onAccent"]
    shadow = t["shadow"]["color"]

    def checkbox_svg(checked: bool, focused: bool) -> str:
        fill = accent if checked else bg
        stroke = accent if (focused and not checked) else border
        check_mark = (
            f'<path d="M4.5 9.2L7.5 12.2L13.5 5.5" fill="none" stroke="{on_accent}" '
            'stroke-width="2.5" stroke-linecap="square"/>'
            if checked
            else ""
        )
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 18 18">\n'
            f'  <rect x="2" y="2" width="15" height="15" fill="{shadow}"/>\n'
            f'  <rect x="1" y="1" width="14" height="14" fill="{fill}" stroke="{stroke}" stroke-width="2"/>\n'
            f"  {check_mark}\n"
            "</svg>\n"
        )

    def switch_svg(on: bool) -> str:
        track = accent if on else t["bg"]["surfaceAlt"]
        knob_x = "26" if on else "4"
        knob_fill = on_accent if on else t["fg"]["primary"]
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="22" viewBox="0 0 48 22">\n'
            f'  <rect x="2" y="2" width="45" height="19" fill="{shadow}"/>\n'
            f'  <rect x="1" y="1" width="44" height="18" fill="{track}" stroke="{border}" stroke-width="2"/>\n'
            f'  <rect x="{knob_x}" y="4" width="14" height="12" fill="{knob_fill}"/>\n'
            "</svg>\n"
        )

    return {
        "checkbox-unchecked.svg": checkbox_svg(False, False),
        "checkbox-unchecked-focused.svg": checkbox_svg(False, True),
        "checkbox-checked.svg": checkbox_svg(True, False),
        "checkbox-checked-focused.svg": checkbox_svg(True, True),
        "switch-off.svg": switch_svg(False),
        "switch-on.svg": switch_svg(True),
    }


def metacity_constants(data: dict, mode: str) -> list[tuple[str, str]]:
    t = data["themes"][mode]
    yellow = data["primitives"]["color"]["yellow"]["500"]
    yellow_hover = data["primitives"]["color"]["yellow"]["400"]
    black = data["primitives"]["color"]["black"]["pure"]

    if mode == "light":
        wm_bg_focused = t["bg"]["surfaceAlt"]
        title_focused = black
        wm_bg_unfocused = t["bg"]["canvas"]
        title_unfocused = t["fg"]["muted"]
        border_focused = black
        border_unfocused = t["border"]["subtle"]
        btn_bg = t["bg"]["surface"]
        btn_bg_hover = yellow_hover
        btn_bg_active = black
        btn_fg = black
        btn_fg_active = yellow
        btn_shadow = black
        close_bg = t["status"]["danger"]
        close_bg_hover = "#FF2E00"
        close_fg = "#FFFFFF"
    else:
        wm_bg_focused = t["bg"]["canvas"]
        title_focused = yellow
        wm_bg_unfocused = t["bg"]["surface"]
        title_unfocused = t["fg"]["muted"]
        border_focused = yellow
        border_unfocused = t["border"]["subtle"]
        btn_bg = t["bg"]["surface"]
        btn_bg_hover = yellow
        btn_bg_active = t["fg"]["primary"]
        btn_fg = yellow
        btn_fg_hover = black
        btn_shadow = yellow
        close_bg = t["status"]["danger"]
        close_bg_hover = yellow
        close_fg = black

    if mode == "light":
        btn_fg_hover = black
        btn_fg_active_val = btn_fg_active
    else:
        btn_fg_active_val = black

    return [
        ("C_title_focused", title_focused),
        ("C_title_unfocused", title_unfocused),
        ("C_wm_bg_focused", wm_bg_focused),
        ("C_wm_bg_unfocused", wm_bg_unfocused),
        ("C_wm_border_focused", border_focused),
        ("C_wm_border_unfocused", border_unfocused),
        ("C_wm_accent", yellow),
        ("C_btn_bg", btn_bg),
        ("C_btn_bg_hover", btn_bg_hover),
        ("C_btn_bg_active", btn_bg_active),
        ("C_btn_fg", btn_fg),
        ("C_btn_fg_hover", btn_fg_hover),
        ("C_btn_fg_active", btn_fg_active_val),
        ("C_btn_shadow", btn_shadow),
        ("C_close_bg", close_bg),
        ("C_close_bg_hover", close_bg_hover),
        ("C_close_fg", close_fg),
        ("C_min_bg", yellow),
        ("C_max_bg", t["status"]["success"]),
        ("C_max_fg", "#FFFFFF" if mode == "light" else black),
    ]


def button_glyph_ops(fn: str, fg: str) -> str:
    if fn == "close":
        return (
            f'  <line color="{fg}" x1="10" y1="8" x2="18" y2="16" width="2"/>\n'
            f'  <line color="{fg}" x1="18" y1="8" x2="10" y2="16" width="2"/>'
        )
    if fn == "maximize":
        return (
            f'  <rectangle color="{fg}" x="10" y="8" width="9" height="9" filled="false"/>\n'
            f'  <rectangle color="{fg}" x="10" y="8" width="9" height="2" filled="true"/>'
        )
    if fn == "minimize":
        return f'  <rectangle color="{fg}" x="10" y="14" width="9" height="3" filled="true"/>'
    if fn == "menu":
        return (
            f'  <rectangle color="{fg}" x="9" y="8" width="10" height="2" filled="true"/>\n'
            f'  <rectangle color="{fg}" x="9" y="11" width="10" height="2" filled="true"/>\n'
            f'  <rectangle color="{fg}" x="9" y="14" width="10" height="2" filled="true"/>'
        )
    if fn in ("shade", "unshade"):
        y = "8" if fn == "shade" else "14"
        return f'  <rectangle color="{fg}" x="9" y="{y}" width="10" height="3" filled="true"/>'
    # stick / unstick
    return f'  <rectangle color="{fg}" x="12" y="10" width="5" height="5" filled="true"/>'


def render_button_draw_ops() -> str:
    blocks: list[str] = []
    states = (
        ("focused", "C_btn_bg", "C_wm_border_focused", "C_btn_fg", True),
        ("focused_prelight", "C_btn_bg_hover", "C_wm_border_focused", "C_btn_fg_hover", True),
        ("focused_pressed", "C_btn_bg_active", "C_wm_border_focused", "C_btn_fg_active", False),
        ("unfocused", "C_wm_bg_unfocused", "C_wm_border_unfocused", "C_title_unfocused", False),
        ("unfocused_prelight", "C_btn_bg_hover", "C_wm_border_focused", "C_btn_fg_hover", True),
        ("unfocused_pressed", "C_btn_bg_active", "C_wm_border_focused", "C_btn_fg_active", False),
    )
    for fn in BUTTON_FUNCTIONS:
        for state, bg, border, fg, with_shadow in states:
            if fn == "close":
                if state in ("focused", "unfocused_prelight"):
                    bg, fg = "C_close_bg", "C_close_fg"
                elif state == "focused_prelight":
                    bg, fg = "C_close_bg_hover", "C_btn_fg_hover"
            elif fn == "minimize" and state == "focused":
                bg, fg = "C_min_bg", "C_btn_fg_hover"
            elif fn == "maximize" and state == "focused":
                bg, fg = "C_max_bg", "C_max_fg"
            shadow_rect = (
                f'  <rectangle color="C_btn_shadow" x="6" y="4" width="20" height="20" filled="true"/>\n'
                if with_shadow
                else ""
            )
            ox, oy = ("5", "3") if state.endswith("pressed") else ("4", "2")
            box = (
                f'{shadow_rect}'
                f'  <rectangle color="{border}" x="{ox}" y="{oy}" width="20" height="20" filled="true"/>\n'
                f'  <rectangle color="{bg}" x="{int(ox)+2}" y="{int(oy)+2}" width="16" height="16" filled="true"/>\n'
                f"{button_glyph_ops(fn, fg)}"
            )
            blocks.append(f'<draw_ops name="{fn}_{state}">\n{box}\n</draw_ops>')
    return "\n\n".join(blocks)


def render_frame_style(name: str, geometry: str, focus_kind: str, bg_op: str, title_op: str, overlay_op: str = "") -> str:
    state_map = (
        ("normal", f"{focus_kind}"),
        ("prelight", f"{focus_kind}_prelight"),
        ("pressed", f"{focus_kind}_pressed"),
    )
    parts = [
        f'<frame_style name="{name}" geometry="{geometry}">',
        f'  <piece position="entire_background" draw_ops="{bg_op}"/>',
        f'  <piece position="titlebar" draw_ops="{bg_op}"/>',
        f'  <piece position="title" draw_ops="{title_op}"/>',
    ]
    if overlay_op:
        parts.append(f'  <piece position="overlay" draw_ops="{overlay_op}"/>')
    for fn in BUTTON_FUNCTIONS:
        for st, suffix in state_map:
            parts.append(f'  <button function="{fn}" state="{st}" draw_ops="{fn}_{suffix}"/>')
    for fn in ("above", "unabove"):
        for st in ("normal", "pressed"):
            parts.append(f'  <button function="{fn}" state="{st}"><draw_ops/></button>')
    parts.append("</frame_style>")
    return "\n".join(parts)


def render_metacity_xml(data: dict, mode: str) -> str:
    theme_name = f"BRUTALinux-{mode.capitalize()}"
    constants = "\n".join(
        f'<constant name="{k}" value="{v}"/>' for k, v in metacity_constants(data, mode)
    )
    frame_styles = "\n\n".join(
        [
            render_frame_style("normal_focused", "normal", "focused", "titlebar_focused", "title_focused", "border_focused"),
            render_frame_style("normal_unfocused", "normal_unfocused", "unfocused", "titlebar_unfocused", "title_unfocused", "border_unfocused"),
            render_frame_style("normal_max_focused", "max", "focused", "titlebar_focused", "title_focused", "border_max"),
            render_frame_style("normal_max_unfocused", "max", "unfocused", "titlebar_unfocused", "title_unfocused", "border_max"),
            render_frame_style("tiled_left_focused", "tiled_left", "focused", "titlebar_focused", "title_focused", "border_tiled_left"),
            render_frame_style("tiled_left_unfocused", "tiled_left", "unfocused", "titlebar_unfocused", "title_unfocused", "border_tiled_left"),
            render_frame_style("tiled_right_focused", "tiled_right", "focused", "titlebar_focused", "title_focused", "border_tiled_right"),
            render_frame_style("tiled_right_unfocused", "tiled_right", "unfocused", "titlebar_unfocused", "title_unfocused", "border_tiled_right"),
            render_frame_style("small_focused", "small", "focused", "titlebar_focused", "title_focused", "border_focused"),
            render_frame_style("small_unfocused", "small_unfocused", "unfocused", "titlebar_unfocused", "title_unfocused", "border_unfocused"),
            render_frame_style("modal_focused", "modal", "focused", "titlebar_focused", "title_focused", "border_focused"),
            render_frame_style("modal_unfocused", "modal", "unfocused", "titlebar_unfocused", "title_unfocused", "border_unfocused"),
            render_frame_style("attached_focused", "attached", "focused", "titlebar_focused", "title_focused", "border_focused"),
            render_frame_style("attached_unfocused", "attached", "unfocused", "titlebar_unfocused", "title_unfocused", "border_unfocused"),
        ]
    )

    blank_buttons = "\n".join(
        f'  <button function="{fn}" state="{st}"><draw_ops/></button>'
        for fn in (*BUTTON_FUNCTIONS, "above", "unabove")
        for st in ("normal", "pressed")
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Auto-generated from tokens/tokens.json ({mode}) — do not edit manually. -->
<metacity_theme>
<info>
  <name>{theme_name}</name>
  <author>BRUTALinux Contributors</author>
  <copyright>MIT License</copyright>
  <date>2026</date>
  <description>Yellow + Black Neo-Brutalist {mode.capitalize()} Metacity theme</description>
</info>

{constants}

<frame_geometry name="normal" title_scale="medium" rounded_top_left="false" rounded_top_right="false">
  <distance name="left_width" value="3"/>
  <distance name="right_width" value="3"/>
  <distance name="bottom_height" value="3"/>
  <distance name="left_titlebar_edge" value="6"/>
  <distance name="right_titlebar_edge" value="6"/>
  <distance name="title_vertical_pad" value="6"/>
  <border name="title_border" left="8" right="8" top="4" bottom="4"/>
  <border name="button_border" left="0" right="2" top="2" bottom="2"/>
  <distance name="button_width" value="28"/>
  <distance name="button_height" value="24"/>
</frame_geometry>

<frame_geometry name="normal_unfocused" parent="normal"/>

<frame_geometry name="max" parent="normal" rounded_top_left="false" rounded_top_right="false">
  <distance name="left_width" value="0"/>
  <distance name="right_width" value="0"/>
  <distance name="bottom_height" value="0"/>
  <distance name="left_titlebar_edge" value="4"/>
  <distance name="right_titlebar_edge" value="4"/>
  <distance name="title_vertical_pad" value="5"/>
</frame_geometry>

<frame_geometry name="tiled_left" parent="normal" rounded_top_left="false" rounded_top_right="false">
  <distance name="left_width" value="0"/>
  <distance name="right_width" value="2"/>
  <distance name="bottom_height" value="0"/>
</frame_geometry>

<frame_geometry name="tiled_right" parent="normal" rounded_top_left="false" rounded_top_right="false">
  <distance name="left_width" value="2"/>
  <distance name="right_width" value="0"/>
  <distance name="bottom_height" value="0"/>
</frame_geometry>

<frame_geometry name="small" title_scale="small" parent="normal" rounded_top_left="false" rounded_top_right="false">
  <distance name="title_vertical_pad" value="5"/>
</frame_geometry>

<frame_geometry name="small_unfocused" parent="small"/>

<frame_geometry name="border" has_title="false" parent="normal" rounded_top_left="false" rounded_top_right="false">
  <distance name="left_width" value="3"/>
  <distance name="right_width" value="3"/>
  <distance name="bottom_height" value="3"/>
  <distance name="title_vertical_pad" value="0"/>
  <border name="title_border" left="0" right="0" top="0" bottom="0"/>
  <distance name="button_height" value="0"/>
</frame_geometry>

<frame_geometry name="borderless" has_title="false" parent="border" rounded_top_left="false" rounded_top_right="false">
  <distance name="left_width" value="0"/>
  <distance name="right_width" value="0"/>
  <distance name="bottom_height" value="0"/>
</frame_geometry>

<frame_geometry name="modal" title_scale="small" hide_buttons="true" parent="small"/>
<frame_geometry name="attached" title_scale="small" hide_buttons="true" parent="small"/>

<draw_ops name="title_focused">
  <title x="8 `max` ((width - title_width) / 2)"
         y="(0 `max` ((height - title_height) / 2))"
         ellipsize_width="width"
         color="C_title_focused"/>
</draw_ops>

<draw_ops name="title_unfocused">
  <title x="8 `max` ((width - title_width) / 2)"
         y="(0 `max` ((height - title_height) / 2))"
         ellipsize_width="width"
         color="C_title_unfocused"/>
</draw_ops>

<draw_ops name="titlebar_focused">
  <rectangle color="C_wm_bg_focused" x="0" y="0" width="width" height="height" filled="true"/>
  <rectangle color="C_wm_accent" x="0" y="0" width="width" height="4" filled="true"/>
  <rectangle color="C_wm_border_focused" x="0" y="height - 2" width="width" height="2" filled="true"/>
</draw_ops>

<draw_ops name="titlebar_unfocused">
  <rectangle color="C_wm_bg_unfocused" x="0" y="0" width="width" height="height" filled="true"/>
  <rectangle color="C_wm_border_unfocused" x="0" y="height - 2" width="width" height="2" filled="true"/>
</draw_ops>

<draw_ops name="border_focused">
  <rectangle color="C_wm_border_focused" x="0" y="0" width="width" height="3" filled="true"/>
  <rectangle color="C_wm_border_focused" x="0" y="0" width="3" height="height" filled="true"/>
  <rectangle color="C_wm_border_focused" x="width - 3" y="0" width="3" height="height" filled="true"/>
  <rectangle color="C_wm_border_focused" x="0" y="height - 3" width="width" height="3" filled="true"/>
</draw_ops>

<draw_ops name="border_unfocused">
  <rectangle color="C_wm_border_unfocused" x="0" y="0" width="width" height="3" filled="true"/>
  <rectangle color="C_wm_border_unfocused" x="0" y="0" width="3" height="height" filled="true"/>
  <rectangle color="C_wm_border_unfocused" x="width - 3" y="0" width="3" height="height" filled="true"/>
  <rectangle color="C_wm_border_unfocused" x="0" y="height - 3" width="width" height="3" filled="true"/>
</draw_ops>

<draw_ops name="border_max">
  <rectangle color="C_wm_border_focused" x="0" y="height - 2" width="width" height="2" filled="true"/>
</draw_ops>

<draw_ops name="border_tiled_left">
  <rectangle color="C_wm_border_focused" x="width - 2" y="0" width="2" height="height" filled="true"/>
</draw_ops>

<draw_ops name="border_tiled_right">
  <rectangle color="C_wm_border_focused" x="0" y="0" width="2" height="height" filled="true"/>
</draw_ops>

<draw_ops name="empty_ops"/>

{render_button_draw_ops()}

{frame_styles}

<frame_style name="border_focused_style" geometry="border">
  <piece position="entire_background" draw_ops="empty_ops"/>
  <piece position="overlay" draw_ops="border_focused"/>
{blank_buttons}
</frame_style>

<frame_style name="border_unfocused_style" geometry="border">
  <piece position="entire_background" draw_ops="empty_ops"/>
  <piece position="overlay" draw_ops="border_unfocused"/>
{blank_buttons}
</frame_style>

<frame_style name="borderless" geometry="borderless">
  <piece position="entire_background" draw_ops="empty_ops"/>
{blank_buttons}
</frame_style>

<frame_style name="blank" geometry="normal">
{blank_buttons}
</frame_style>

<frame_style_set name="normal_style_set">
  <frame focus="yes" state="normal" resize="both" style="normal_focused"/>
  <frame focus="no" state="normal" resize="both" style="normal_unfocused"/>
  <frame focus="yes" state="maximized" style="normal_max_focused"/>
  <frame focus="no" state="maximized" style="normal_max_unfocused"/>
  <frame focus="yes" state="shaded" style="normal_focused"/>
  <frame focus="no" state="shaded" style="normal_unfocused"/>
  <frame focus="yes" state="maximized_and_shaded" style="normal_max_focused"/>
  <frame focus="no" state="maximized_and_shaded" style="normal_max_unfocused"/>
  <frame version=">= 3.3" focus="yes" state="tiled_left" style="tiled_left_focused"/>
  <frame version=">= 3.3" focus="no" state="tiled_left" style="tiled_left_unfocused"/>
  <frame version=">= 3.3" focus="yes" state="tiled_right" style="tiled_right_focused"/>
  <frame version=">= 3.3" focus="no" state="tiled_right" style="tiled_right_unfocused"/>
  <frame version=">= 3.3" focus="yes" state="tiled_left_and_shaded" style="tiled_left_focused"/>
  <frame version=">= 3.3" focus="no" state="tiled_left_and_shaded" style="tiled_left_unfocused"/>
  <frame version=">= 3.3" focus="yes" state="tiled_right_and_shaded" style="tiled_right_focused"/>
  <frame version=">= 3.3" focus="no" state="tiled_right_and_shaded" style="tiled_right_unfocused"/>
</frame_style_set>

<frame_style_set name="utility_style_set">
  <frame focus="yes" state="normal" resize="both" style="small_focused"/>
  <frame focus="no" state="normal" resize="both" style="small_unfocused"/>
  <frame focus="yes" state="maximized" style="blank"/>
  <frame focus="no" state="maximized" style="blank"/>
  <frame focus="yes" state="shaded" style="small_focused"/>
  <frame focus="no" state="shaded" style="small_unfocused"/>
  <frame focus="yes" state="maximized_and_shaded" style="blank"/>
  <frame focus="no" state="maximized_and_shaded" style="blank"/>
</frame_style_set>

<frame_style_set name="modal_style_set">
  <frame focus="yes" state="normal" resize="both" style="modal_focused"/>
  <frame focus="no" state="normal" resize="both" style="modal_unfocused"/>
  <frame focus="yes" state="maximized" style="blank"/>
  <frame focus="no" state="maximized" style="blank"/>
  <frame focus="yes" state="shaded" style="modal_focused"/>
  <frame focus="no" state="shaded" style="modal_unfocused"/>
  <frame focus="yes" state="maximized_and_shaded" style="blank"/>
  <frame focus="no" state="maximized_and_shaded" style="blank"/>
</frame_style_set>

<frame_style_set name="attached_style_set">
  <frame focus="yes" state="normal" resize="both" style="attached_focused"/>
  <frame focus="no" state="normal" resize="both" style="attached_unfocused"/>
  <frame focus="yes" state="maximized" style="blank"/>
  <frame focus="no" state="maximized" style="blank"/>
  <frame focus="yes" state="shaded" style="blank"/>
  <frame focus="no" state="shaded" style="blank"/>
  <frame focus="yes" state="maximized_and_shaded" style="blank"/>
  <frame focus="no" state="maximized_and_shaded" style="blank"/>
</frame_style_set>

<frame_style_set name="border_style_set">
  <frame focus="yes" state="normal" resize="both" style="border_focused_style"/>
  <frame focus="no" state="normal" resize="both" style="border_unfocused_style"/>
  <frame focus="yes" state="maximized" style="borderless"/>
  <frame focus="no" state="maximized" style="borderless"/>
  <frame focus="yes" state="shaded" style="blank"/>
  <frame focus="no" state="shaded" style="blank"/>
  <frame focus="yes" state="maximized_and_shaded" style="blank"/>
  <frame focus="no" state="maximized_and_shaded" style="blank"/>
</frame_style_set>

<window type="normal" style_set="normal_style_set"/>
<window type="dialog" style_set="normal_style_set"/>
<window type="modal_dialog" style_set="modal_style_set"/>
<window type="menu" style_set="utility_style_set"/>
<window type="utility" style_set="utility_style_set"/>
<window type="border" style_set="border_style_set"/>
<window version=">= 3.2" type="attached" style_set="attached_style_set"/>

</metacity_theme>
"""


def validate_metacity_xml(xml_path: Path) -> list[str]:
    errors: list[str] = []
    proc = subprocess.run(
        ["xmllint", "--noout", str(xml_path)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        errors.append(f"{xml_path}: xmllint failed: {proc.stderr.strip()}")
        return errors

    root = ET.parse(xml_path).getroot()
    geometries = {el.attrib["name"] for el in root.findall("frame_geometry")}
    draw_ops = {el.attrib["name"] for el in root.findall("draw_ops")}
    styles = {el.attrib["name"] for el in root.findall("frame_style")}
    style_sets = {el.attrib["name"] for el in root.findall("frame_style_set")}

    for fs in root.findall("frame_style"):
        if fs.attrib["geometry"] not in geometries:
            errors.append(f"{xml_path}: unknown geometry '{fs.attrib['geometry']}'")
        for child in fs:
            ref = child.attrib.get("draw_ops")
            if ref and ref not in draw_ops:
                errors.append(f"{xml_path}: unknown draw_ops '{ref}'")

    for fss in root.findall("frame_style_set"):
        for fr in fss.findall("frame"):
            if fr.attrib["style"] not in styles:
                errors.append(f"{xml_path}: unknown style '{fr.attrib['style']}'")

    for win in root.findall("window"):
        if win.attrib["style_set"] not in style_sets:
            errors.append(f"{xml_path}: unknown style_set '{win.attrib['style_set']}'")

    return errors


def validate_css_common(css_path: Path) -> list[str]:
    errors: list[str] = []
    if not css_path.exists():
        return [f"Missing compiled CSS: {css_path}"]
    text = css_path.read_text(encoding="utf-8")
    if not text.strip():
        errors.append(f"Empty CSS file: {css_path}")
    if text.count("{") != text.count("}"):
        errors.append(f"Unbalanced braces in {css_path}")
    if "$brutal-" in text or "var(--" in text:
        errors.append(f"Unresolved variable found in {css_path}")
    for rel in re.findall(r'url\("([^"]+)"\)', text):
        asset = css_path.parent / rel
        if not asset.exists():
            errors.append(f"Missing CSS asset {asset}")
    return errors


def validate_gtk3_css(css_path: Path) -> list[str]:
    errors = validate_css_common(css_path)
    if errors:
        return errors
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError) as exc:
        return [f"GTK 3 parser unavailable: {exc}"]

    provider = Gtk.CssProvider()
    parse_errors: list[str] = []

    def on_error(_provider, section, error) -> None:
        parse_errors.append(
            f"{css_path}:{section.get_start_line() + 1}: {error.message}"
        )

    provider.connect("parsing-error", on_error)
    provider.load_from_path(str(css_path))
    return parse_errors


def validate_gtk4_css(css_path: Path) -> list[str]:
    errors = validate_css_common(css_path)
    if errors:
        return errors
    text = css_path.read_text(encoding="utf-8")
    for required in ("@define-color accent_bg_color", "@define-color window_bg_color", "headerbar"):
        if required not in text:
            errors.append(f"{css_path}: missing expected GTK4 token/rule '{required}'")
    if "-gtk-secondary-caret-color" in text or "-gtk-icon-effect" in text:
        errors.append(f"{css_path}: contains GTK3-only -gtk- property")
    return errors


def render_plank_theme(mode: str) -> str:
    """Render a macOS-inspired translucent glass Plank dock theme (zero Neo-Brutalist styling)."""
    if mode == "light":
        outer_stroke = "0;;0;;0;;42"
        inner_stroke = "255;;255;;255;;185"
        fill_start = "248;;248;;250;;204"
        fill_end = "232;;234;;238;;214"
    else:
        outer_stroke = "0;;0;;0;;150"
        inner_stroke = "255;;255;;255;;46"
        fill_start = "40;;40;;44;;214"
        fill_end = "24;;24;;28;;226"

    return (
        f"# Auto-generated macOS-style translucent dock theme ({mode}) — do not edit manually.\n\n"
        "[PlankTheme]\n"
        "TopRoundness=14\n"
        "BottomRoundness=14\n"
        "LineWidth=1\n"
        f"OuterStrokeColor={outer_stroke}\n"
        f"FillStartColor={fill_start}\n"
        f"FillEndColor={fill_end}\n"
        f"InnerStrokeColor={inner_stroke}\n\n"
        "[PlankDockTheme]\n"
        "HorizPadding=2.5\n"
        "TopPadding=2.0\n"
        "BottomPadding=3.5\n"
        "ItemPadding=2.5\n"
        "IndicatorSize=5\n"
        "IconShadowSize=0\n"
        "UrgentBounceHeight=1.35\n"
        "LaunchBounceHeight=0.625\n"
        "FadeOpacity=0\n"
        "ClickTime=240\n"
        "UrgentBounceTime=550\n"
        "LaunchBounceTime=550\n"
        "ActiveTime=260\n"
        "SlideTime=260\n"
        "FadeTime=220\n"
        "HideTime=240\n"
        "GlowSize=24\n"
        "GlowTime=8000\n"
        "GlowPulseTime=1800\n"
        "UrgentHueShift=120\n"
        "ItemMoveTime=320\n"
        "CascadeHide=true\n"
        "BadgeColor=0;;122;;255;;235\n"
    )


def validate_plank_theme(theme_path: Path) -> list[str]:
    if not theme_path.is_file():
        return [f"Missing Plank theme file: {theme_path}"]
    text = theme_path.read_text(encoding="utf-8")
    errors: list[str] = []
    for required in ("[PlankTheme]", "[PlankDockTheme]", "TopRoundness=14", "BottomRoundness=14", "BottomPadding=3.5"):
        if required not in text:
            errors.append(f"{theme_path}: missing required dock setting '{required}'")
    if "255;;230;;0" in text or "#FFE600" in text:
        errors.append(f"{theme_path}: unexpected Neo-Brutalist yellow in macOS dock theme")
    return errors


def compile_scss(scss_path: Path, css_path: Path) -> list[str]:
    proc = subprocess.run(["sassc", "-t", "compressed", str(scss_path), str(css_path)], capture_output=True, text=True)
    if proc.returncode != 0:
        return [f"sassc failed for {scss_path}: {proc.stderr.strip()}"]
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Generate and compile themes.")
    args = parser.parse_args()

    data = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []

    for mode in ("light", "dark"):
        c_dir = CINNAMON_DIR / mode
        a_dir = c_dir / "assets"
        m_dir = METACITY_DIR / mode
        g3_dir = GTK3_DIR / mode
        g4_dir = GTK4_DIR / mode
        p_dir = PLANK_DIR / mode

        tokens_scss = render_tokens_scss(data, mode)
        svgs = render_cinnamon_svgs(data, mode)
        metacity_xml = render_metacity_xml(data, mode)
        plank_theme = render_plank_theme(mode)

        if args.write:
            for d in (a_dir, m_dir, g3_dir, g4_dir, p_dir):
                d.mkdir(parents=True, exist_ok=True)
            for d in (c_dir, g3_dir, g4_dir):
                (d / "_tokens.scss").write_text(tokens_scss, encoding="utf-8")
            for name, content in svgs.items():
                (a_dir / name).write_text(content, encoding="utf-8")
            (m_dir / "metacity-theme-3.xml").write_text(metacity_xml, encoding="utf-8")
            (p_dir / "dock.theme").write_text(plank_theme, encoding="utf-8")

            errors.extend(compile_scss(c_dir / "cinnamon.scss", c_dir / "cinnamon.css"))
            errors.extend(compile_scss(g3_dir / "gtk.scss", g3_dir / "gtk.css"))
            errors.extend(compile_scss(g4_dir / "gtk.scss", g4_dir / "gtk.css"))
        else:
            for d in (c_dir, g3_dir, g4_dir):
                if (d / "_tokens.scss").read_text(encoding="utf-8") != tokens_scss:
                    errors.append(f"Stale file: {d / '_tokens.scss'}")
            if (m_dir / "metacity-theme-3.xml").read_text(encoding="utf-8") != metacity_xml:
                errors.append(f"Stale file: {m_dir / 'metacity-theme-3.xml'}")
            if not (p_dir / "dock.theme").exists() or (p_dir / "dock.theme").read_text(encoding="utf-8") != plank_theme:
                errors.append(f"Stale file: {p_dir / 'dock.theme'}")

        # Validate SVGs, Metacity XML, Cinnamon CSS, GTK 3 CSS, GTK 4 CSS, and Plank Dock theme
        for name in svgs:
            svg_path = a_dir / name
            proc = subprocess.run(["xmllint", "--noout", str(svg_path)], capture_output=True, text=True)
            if proc.returncode != 0:
                errors.append(f"{svg_path}: xmllint failed: {proc.stderr.strip()}")

        errors.extend(validate_metacity_xml(m_dir / "metacity-theme-3.xml"))
        errors.extend(validate_css_common(c_dir / "cinnamon.css"))
        errors.extend(validate_gtk3_css(g3_dir / "gtk.css"))
        errors.extend(validate_gtk4_css(g4_dir / "gtk.css"))
        errors.extend(validate_plank_theme(p_dir / "dock.theme"))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print("OK: Cinnamon, Metacity, GTK 3 & GTK 4 Light/Dark themes built and verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
