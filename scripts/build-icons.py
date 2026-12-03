#!/usr/bin/env python3
"""Generate and validate original BRUTALinux Light & Dark Neo-Brutalist icon packs."""

from __future__ import annotations

import argparse
import configparser
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "tokens" / "tokens.json"
ICONS_DIR = ROOT / "themes" / "icons"

DIRS = [
    "scalable/actions",
    "scalable/apps",
    "scalable/categories",
    "scalable/devices",
    "scalable/mimetypes",
    "scalable/places",
    "scalable/status",
    "symbolic/actions",
    "symbolic/apps",
    "symbolic/places",
    "symbolic/status",
]


def palette(data: dict, mode: str) -> dict[str, str]:
    t = data["themes"][mode]
    p = data["primitives"]
    return {
        "yellow": p["color"]["yellow"]["500"],
        "yellow_soft": p["color"]["yellow"]["300"],
        "black": p["color"]["black"]["pure"],
        "ink": t["fg"]["primary"],
        "surface": t["bg"]["surface"],
        "surface_alt": t["bg"]["surfaceAlt"],
        "border": t["border"]["primary"],
        "shadow": t["shadow"]["color"],
        "danger": t["status"]["danger"],
        "success": t["status"]["success"],
        "info": t["status"]["info"],
        "warning": t["status"]["warning"],
    }


def card_svg(c: dict[str, str], body: str, bg: str | None = None) -> str:
    fill = bg or c["surface"]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">\n'
        f'  <rect x="8" y="8" width="35" height="35" fill="{c["shadow"]}"/>\n'
        f'  <rect x="5" y="5" width="35" height="35" fill="{fill}" stroke="{c["border"]}" stroke-width="3"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def folder_svg(c: dict[str, str], glyph: str = "") -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">\n'
        f'  <rect x="7" y="13" width="37" height="29" fill="{c["shadow"]}"/>\n'
        f'  <polygon points="4,8 19,8 22,12 41,12 41,39 4,39" fill="{c["yellow"]}" stroke="{c["border"]}" stroke-width="3" stroke-linejoin="miter"/>\n'
        f'  <line x1="4" y1="16" x2="41" y2="16" stroke="{c["border"]}" stroke-width="2.5"/>\n'
        f"{glyph}\n"
        "</svg>\n"
    )


def doc_svg(c: dict[str, str], glyph: str, badge_color: str | None = None) -> str:
    badge = badge_color or c["yellow"]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">\n'
        f'  <rect x="11" y="7" width="29" height="37" fill="{c["shadow"]}"/>\n'
        f'  <rect x="8" y="4" width="29" height="37" fill="{c["surface"]}" stroke="{c["border"]}" stroke-width="3"/>\n'
        f'  <rect x="8" y="4" width="29" height="9" fill="{badge}" stroke="{c["border"]}" stroke-width="3"/>\n'
        f"{glyph}\n"
        "</svg>\n"
    )


def symbolic_svg(fg: str, body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        f"{body}\n"
        "</svg>\n"
    )


def build_icon_map(data: dict, mode: str) -> tuple[dict[str, str], dict[str, str]]:
    c = palette(data, mode)
    ink = c["ink"]
    blk = c["black"]
    yel = c["yellow"]
    fg_sym = ink

    icons: dict[str, str] = {}

    # --- Apps ---
    icons["scalable/apps/utilities-terminal.svg"] = card_svg(
        c,
        f'  <polyline points="12,16 20,22 12,28" fill="none" stroke="{yel}" stroke-width="3.5" stroke-linecap="square"/>\n'
        f'  <rect x="23" y="26" width="10" height="3.5" fill="{yel}"/>',
        bg=blk,
    )
    icons["scalable/apps/system-file-manager.svg"] = folder_svg(
        c,
        f'  <rect x="16" y="23" width="13" height="4" fill="{blk}"/>\n'
        f'  <rect x="12" y="20" width="21" height="12" fill="none" stroke="{blk}" stroke-width="2.5"/>',
    )
    icons["scalable/apps/web-browser.svg"] = card_svg(
        c,
        f'  <circle cx="22.5" cy="22.5" r="10.5" fill="{yel}" stroke="{blk}" stroke-width="2.5"/>\n'
        f'  <polygon points="22.5,14 26,22.5 22.5,31 19,22.5" fill="{blk}"/>',
    )
    icons["scalable/apps/text-editor.svg"] = card_svg(
        c,
        f'  <rect x="11" y="11" width="23" height="5" fill="{yel}" stroke="{blk}" stroke-width="2"/>\n'
        f'  <line x1="11" y1="22" x2="34" y2="22" stroke="{ink}" stroke-width="3"/>\n'
        f'  <line x1="11" y1="28" x2="34" y2="28" stroke="{ink}" stroke-width="3"/>\n'
        f'  <line x1="11" y1="34" x2="25" y2="34" stroke="{ink}" stroke-width="3"/>',
    )
    icons["scalable/apps/preferences-system.svg"] = card_svg(
        c,
        f'  <rect x="15" y="15" width="15" height="15" fill="{yel}" stroke="{blk}" stroke-width="3"/>\n'
        f'  <rect x="20" y="10" width="5" height="25" fill="{blk}"/>\n'
        f'  <rect x="10" y="20" width="25" height="5" fill="{blk}"/>\n'
        f'  <rect x="19" y="19" width="7" height="7" fill="{yel}"/>',
    )
    icons["scalable/apps/system-software-install.svg"] = card_svg(
        c,
        f'  <rect x="19" y="11" width="7" height="14" fill="{blk}"/>\n'
        f'  <polygon points="13,22 32,22 22.5,33" fill="{blk}"/>',
        bg=yel,
    )
    icons["scalable/apps/utilities-system-monitor.svg"] = card_svg(
        c,
        f'  <polyline points="9,24 16,24 19,14 24,32 28,20 31,24 36,24" fill="none" stroke="{yel}" stroke-width="3"/>',
        bg=blk,
    )
    icons["scalable/apps/accessories-calculator.svg"] = card_svg(
        c,
        f'  <rect x="11" y="10" width="23" height="7" fill="{blk}"/>\n'
        f'  <rect x="11" y="21" width="10" height="7" fill="{yel}" stroke="{blk}" stroke-width="2"/>\n'
        f'  <rect x="24" y="21" width="10" height="7" fill="{yel}" stroke="{blk}" stroke-width="2"/>\n'
        f'  <rect x="11" y="30" width="23" height="6" fill="{blk}"/>',
    )
    icons["scalable/apps/multimedia-audio-player.svg"] = card_svg(
        c,
        f'  <rect x="12" y="25" width="5" height="9" fill="{ink}"/>\n'
        f'  <rect x="20" y="16" width="5" height="18" fill="{yel}" stroke="{blk}" stroke-width="2"/>\n'
        f'  <rect x="28" y="11" width="5" height="23" fill="{ink}"/>',
    )
    icons["scalable/apps/image-viewer.svg"] = card_svg(
        c,
        f'  <polygon points="9,35 19,20 26,29 31,23 37,35" fill="{blk}"/>\n'
        f'  <rect x="27" y="10" width="7" height="7" fill="{blk}"/>',
        bg=yel,
    )

    # --- Places (Folders) ---
    icons["scalable/places/folder.svg"] = folder_svg(c)
    icons["scalable/places/folder-documents.svg"] = folder_svg(
        c,
        f'  <rect x="16" y="20" width="13" height="14" fill="{c["surface"]}" stroke="{blk}" stroke-width="2"/>\n'
        f'  <line x1="19" y1="25" x2="26" y2="25" stroke="{ink}" stroke-width="2"/>\n'
        f'  <line x1="19" y1="29" x2="26" y2="29" stroke="{ink}" stroke-width="2"/>',
    )
    icons["scalable/places/folder-download.svg"] = folder_svg(
        c,
        f'  <rect x="20" y="20" width="5" height="8" fill="{blk}"/>\n'
        f'  <polygon points="15,27 30,27 22.5,35" fill="{blk}"/>',
    )
    icons["scalable/places/folder-music.svg"] = folder_svg(
        c,
        f'  <rect x="15" y="25" width="4" height="9" fill="{blk}"/>\n'
        f'  <rect x="21" y="20" width="4" height="14" fill="{blk}"/>\n'
        f'  <rect x="27" y="23" width="4" height="11" fill="{blk}"/>',
    )
    icons["scalable/places/folder-pictures.svg"] = folder_svg(
        c,
        f'  <rect x="14" y="20" width="17" height="14" fill="{c["surface"]}" stroke="{blk}" stroke-width="2"/>\n'
        f'  <polygon points="16,32 21,24 25,29 29,32" fill="{blk}"/>',
    )
    icons["scalable/places/folder-videos.svg"] = folder_svg(
        c,
        f'  <polygon points="18,20 30,27 18,34" fill="{blk}"/>',
    )
    icons["scalable/places/user-home.svg"] = folder_svg(
        c,
        f'  <polygon points="22.5,19 14,27 31,27" fill="{blk}"/>\n'
        f'  <rect x="16" y="27" width="13" height="8" fill="{blk}"/>',
    )
    icons["scalable/places/user-desktop.svg"] = card_svg(
        c,
        f'  <rect x="10" y="10" width="25" height="6" fill="{blk}"/>\n'
        f'  <rect x="10" y="20" width="10" height="8" fill="{c["surface"]}" stroke="{blk}" stroke-width="2"/>',
        bg=yel,
    )
    icons["scalable/places/user-trash.svg"] = card_svg(
        c,
        f'  <rect x="12" y="13" width="21" height="4" fill="{blk}"/>\n'
        f'  <rect x="14" y="19" width="17" height="16" fill="{c["danger"]}" stroke="{blk}" stroke-width="2.5"/>\n'
        f'  <line x1="19" y1="22" x2="19" y2="32" stroke="#FFFFFF" stroke-width="2"/>\n'
        f'  <line x1="26" y1="22" x2="26" y2="32" stroke="#FFFFFF" stroke-width="2"/>',
    )

    # --- Mimetypes (Files) ---
    icons["scalable/mimetypes/text-x-generic.svg"] = doc_svg(
        c,
        f'  <line x1="13" y1="19" x2="32" y2="19" stroke="{ink}" stroke-width="3"/>\n'
        f'  <line x1="13" y1="26" x2="32" y2="26" stroke="{ink}" stroke-width="3"/>\n'
        f'  <line x1="13" y1="33" x2="24" y2="33" stroke="{ink}" stroke-width="3"/>',
    )
    icons["scalable/mimetypes/text-x-script.svg"] = doc_svg(
        c,
        f'  <polyline points="14,20 20,25 14,30" fill="none" stroke="{ink}" stroke-width="3"/>\n'
        f'  <line x1="22" y1="30" x2="30" y2="30" stroke="{ink}" stroke-width="3"/>',
    )
    icons["scalable/mimetypes/application-x-executable.svg"] = doc_svg(
        c,
        f'  <rect x="16" y="20" width="13" height="13" fill="{yel}" stroke="{blk}" stroke-width="2.5"/>',
        badge_color=blk,
    )
    icons["scalable/mimetypes/image-x-generic.svg"] = doc_svg(
        c,
        f'  <polygon points="12,35 20,22 26,30 33,35" fill="{ink}"/>',
        badge_color=c["info"],
    )
    icons["scalable/mimetypes/audio-x-generic.svg"] = doc_svg(
        c,
        f'  <rect x="14" y="25" width="4" height="10" fill="{ink}"/>\n'
        f'  <rect x="21" y="19" width="4" height="16" fill="{ink}"/>\n'
        f'  <rect x="28" y="22" width="4" height="13" fill="{ink}"/>',
        badge_color=c["success"],
    )
    icons["scalable/mimetypes/video-x-generic.svg"] = doc_svg(
        c,
        f'  <polygon points="17,19 30,27 17,35" fill="{ink}"/>',
        badge_color=c["warning"],
    )
    icons["scalable/mimetypes/application-pdf.svg"] = doc_svg(
        c,
        f'  <rect x="13" y="21" width="19" height="11" fill="{c["danger"]}" stroke="{blk}" stroke-width="2"/>',
        badge_color=c["danger"],
    )
    icons["scalable/mimetypes/package-x-generic.svg"] = card_svg(
        c,
        f'  <line x1="5" y1="22" x2="40" y2="22" stroke="{blk}" stroke-width="3"/>\n'
        f'  <line x1="22.5" y1="5" x2="22.5" y2="40" stroke="{blk}" stroke-width="3"/>',
        bg=yel,
    )

    # --- Devices ---
    icons["scalable/devices/computer.svg"] = card_svg(
        c,
        f'  <rect x="10" y="10" width="25" height="18" fill="{blk}"/>\n'
        f'  <rect x="13" y="13" width="19" height="12" fill="{yel}"/>\n'
        f'  <rect x="17" y="31" width="11" height="5" fill="{ink}"/>',
    )
    icons["scalable/devices/drive-harddisk.svg"] = card_svg(
        c,
        f'  <rect x="11" y="27" width="23" height="8" fill="{blk}"/>\n'
        f'  <rect x="27" y="29" width="4" height="4" fill="{yel}"/>',
    )
    icons["scalable/devices/drive-removable-media.svg"] = card_svg(
        c,
        f'  <polygon points="22.5,12 32,24 13,24" fill="{blk}"/>\n'
        f'  <rect x="13" y="28" width="19" height="5" fill="{blk}"/>',
        bg=yel,
    )
    icons["scalable/devices/audio-speakers.svg"] = card_svg(
        c,
        f'  <polygon points="11,19 18,19 26,12 26,33 18,26 11,26" fill="{ink}"/>\n'
        f'  <line x1="31" y1="16" x2="31" y2="29" stroke="{yel}" stroke-width="3.5"/>',
    )
    icons["scalable/devices/network-wireless.svg"] = card_svg(
        c,
        f'  <path d="M11 19 Q22.5 10 34 19" fill="none" stroke="{blk}" stroke-width="3.5"/>\n'
        f'  <path d="M15 25 Q22.5 19 30 25" fill="none" stroke="{blk}" stroke-width="3.5"/>\n'
        f'  <rect x="20" y="30" width="5" height="5" fill="{blk}"/>',
        bg=yel,
    )

    # --- Actions ---
    icons["scalable/actions/document-open.svg"] = folder_svg(c)
    icons["scalable/actions/document-save.svg"] = card_svg(
        c,
        f'  <rect x="12" y="7" width="21" height="12" fill="{blk}"/>\n'
        f'  <rect x="13" y="25" width="19" height="13" fill="{yel}" stroke="{blk}" stroke-width="2"/>',
    )
    icons["scalable/actions/edit-copy.svg"] = card_svg(
        c,
        f'  <rect x="11" y="11" width="16" height="20" fill="{yel}" stroke="{blk}" stroke-width="2.5"/>\n'
        f'  <rect x="18" y="16" width="16" height="20" fill="{c["surface"]}" stroke="{blk}" stroke-width="2.5"/>',
    )
    icons["scalable/actions/edit-paste.svg"] = card_svg(
        c,
        f'  <rect x="15" y="8" width="15" height="7" fill="{blk}"/>\n'
        f'  <rect x="12" y="17" width="21" height="18" fill="{yel}" stroke="{blk}" stroke-width="2.5"/>',
    )
    icons["scalable/actions/edit-clear.svg"] = card_svg(
        c,
        f'  <line x1="13" y1="13" x2="32" y2="32" stroke="#FFFFFF" stroke-width="4"/>\n'
        f'  <line x1="32" y1="13" x2="13" y2="32" stroke="#FFFFFF" stroke-width="4"/>',
        bg=c["danger"],
    )
    icons["scalable/actions/list-add.svg"] = card_svg(
        c,
        f'  <rect x="20" y="11" width="5" height="23" fill="{blk}"/>\n'
        f'  <rect x="11" y="20" width="23" height="5" fill="{blk}"/>',
        bg=yel,
    )
    icons["scalable/actions/list-remove.svg"] = card_svg(
        c,
        f'  <rect x="11" y="20" width="23" height="5" fill="{ink}"/>',
    )
    icons["scalable/actions/system-search.svg"] = card_svg(
        c,
        f'  <circle cx="20" cy="20" r="8" fill="{yel}" stroke="{blk}" stroke-width="3"/>\n'
        f'  <line x1="26" y1="26" x2="34" y2="34" stroke="{ink}" stroke-width="4"/>',
    )
    icons["scalable/actions/view-refresh.svg"] = card_svg(
        c,
        f'  <path d="M31 18 A10 10 0 1 0 32 27" fill="none" stroke="{ink}" stroke-width="3.5"/>\n'
        f'  <polygon points="26,12 34,12 34,20" fill="{ink}"/>',
    )
    icons["scalable/actions/window-close.svg"] = card_svg(
        c,
        f'  <line x1="13" y1="13" x2="32" y2="32" stroke="#FFFFFF" stroke-width="4"/>\n'
        f'  <line x1="32" y1="13" x2="13" y2="32" stroke="#FFFFFF" stroke-width="4"/>',
        bg=c["danger"],
    )

    # --- Status ---
    icons["scalable/status/audio-volume-high.svg"] = icons["scalable/devices/audio-speakers.svg"]
    icons["scalable/status/audio-volume-muted.svg"] = card_svg(
        c,
        f'  <polygon points="10,19 17,19 24,12 24,33 17,26 10,26" fill="{ink}"/>\n'
        f'  <line x1="28" y1="17" x2="36" y2="27" stroke="{c["danger"]}" stroke-width="3.5"/>\n'
        f'  <line x1="36" y1="17" x2="28" y2="27" stroke="{c["danger"]}" stroke-width="3.5"/>',
    )
    icons["scalable/status/display-brightness.svg"] = card_svg(
        c,
        f'  <rect x="16" y="16" width="13" height="13" fill="{blk}"/>\n'
        f'  <rect x="20" y="9" width="5" height="4" fill="{blk}"/>\n'
        f'  <rect x="20" y="32" width="5" height="4" fill="{blk}"/>\n'
        f'  <rect x="9" y="20" width="4" height="5" fill="{blk}"/>\n'
        f'  <rect x="32" y="20" width="4" height="5" fill="{blk}"/>',
        bg=yel,
    )
    icons["scalable/status/network-wireless-signal-excellent.svg"] = icons["scalable/devices/network-wireless.svg"]
    icons["scalable/status/dialog-warning.svg"] = card_svg(
        c,
        f'  <rect x="20" y="12" width="5" height="13" fill="{blk}"/>\n'
        f'  <rect x="20" y="29" width="5" height="5" fill="{blk}"/>',
        bg=yel,
    )
    icons["scalable/status/dialog-error.svg"] = card_svg(
        c,
        f'  <rect x="20" y="12" width="5" height="13" fill="#FFFFFF"/>\n'
        f'  <rect x="20" y="29" width="5" height="5" fill="#FFFFFF"/>',
        bg=c["danger"],
    )
    icons["scalable/status/dialog-information.svg"] = card_svg(
        c,
        f'  <rect x="20" y="12" width="5" height="5" fill="#FFFFFF"/>\n'
        f'  <rect x="20" y="20" width="5" height="14" fill="#FFFFFF"/>',
        bg=c["info"],
    )

    # --- Categories ---
    icons["scalable/categories/applications-accessories.svg"] = icons["scalable/apps/accessories-calculator.svg"]
    icons["scalable/categories/applications-development.svg"] = icons["scalable/apps/utilities-terminal.svg"]
    icons["scalable/categories/applications-internet.svg"] = icons["scalable/apps/web-browser.svg"]
    icons["scalable/categories/applications-multimedia.svg"] = icons["scalable/apps/multimedia-audio-player.svg"]
    icons["scalable/categories/applications-system.svg"] = icons["scalable/apps/preferences-system.svg"]
    icons["scalable/categories/preferences-desktop.svg"] = icons["scalable/places/user-desktop.svg"]

    # --- Symbolic (16x16 Cinnamon / GTK panel & applet icons) ---
    icons["symbolic/actions/edit-paste-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <rect x="5" y="1" width="6" height="3" fill="{fg_sym}"/>\n'
        f'  <rect x="2" y="3" width="12" height="12" fill="none" stroke="{fg_sym}" stroke-width="2"/>\n'
        f'  <line x1="5" y1="8" x2="11" y2="8" stroke="{fg_sym}" stroke-width="2"/>\n'
        f'  <line x1="5" y1="11" x2="9" y2="11" stroke="{fg_sym}" stroke-width="2"/>',
    )
    icons["symbolic/actions/system-search-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <circle cx="6.5" cy="6.5" r="4.5" fill="none" stroke="{fg_sym}" stroke-width="2"/>\n'
        f'  <line x1="10" y1="10" x2="14.5" y2="14.5" stroke="{fg_sym}" stroke-width="2.5"/>',
    )
    icons["symbolic/actions/window-close-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <line x1="3" y1="3" x2="13" y2="13" stroke="{fg_sym}" stroke-width="2.5"/>\n'
        f'  <line x1="13" y1="3" x2="3" y2="13" stroke="{fg_sym}" stroke-width="2.5"/>',
    )
    icons["symbolic/apps/preferences-system-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <rect x="3" y="3" width="10" height="10" fill="none" stroke="{fg_sym}" stroke-width="2.5"/>\n'
        f'  <rect x="6" y="1" width="4" height="14" fill="{fg_sym}"/>\n'
        f'  <rect x="1" y="6" width="14" height="4" fill="{fg_sym}"/>\n'
        f'  <rect x="6" y="6" width="4" height="4" fill="{c["surface"]}"/>',
    )
    icons["symbolic/places/folder-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <polygon points="1,2 6,2 8,4 15,4 15,14 1,14" fill="none" stroke="{fg_sym}" stroke-width="2"/>',
    )
    icons["symbolic/places/user-trash-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <rect x="2" y="2" width="12" height="2" fill="{fg_sym}"/>\n'
        f'  <rect x="3" y="5" width="10" height="10" fill="none" stroke="{fg_sym}" stroke-width="2"/>',
    )
    icons["symbolic/status/audio-volume-high-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <polygon points="1,5 5,5 9,2 9,14 5,11 1,11" fill="{fg_sym}"/>\n'
        f'  <line x1="12" y1="4" x2="12" y2="12" stroke="{fg_sym}" stroke-width="2"/>\n'
        f'  <line x1="15" y1="2" x2="15" y2="14" stroke="{fg_sym}" stroke-width="2"/>',
    )
    icons["symbolic/status/audio-volume-muted-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <polygon points="1,5 5,5 9,2 9,14 5,11 1,11" fill="{fg_sym}"/>\n'
        f'  <line x1="11" y1="5" x2="15" y2="11" stroke="{fg_sym}" stroke-width="2"/>\n'
        f'  <line x1="15" y1="5" x2="11" y2="11" stroke="{fg_sym}" stroke-width="2"/>',
    )
    icons["symbolic/status/display-brightness-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <rect x="5" y="5" width="6" height="6" fill="{fg_sym}"/>\n'
        f'  <rect x="7" y="1" width="2" height="2.5" fill="{fg_sym}"/>\n'
        f'  <rect x="7" y="12.5" width="2" height="2.5" fill="{fg_sym}"/>\n'
        f'  <rect x="1" y="7" width="2.5" height="2" fill="{fg_sym}"/>\n'
        f'  <rect x="12.5" y="7" width="2.5" height="2" fill="{fg_sym}"/>',
    )
    icons["symbolic/status/network-wireless-symbolic.svg"] = symbolic_svg(
        fg_sym,
        f'  <path d="M2 5 Q8 1 14 5" fill="none" stroke="{fg_sym}" stroke-width="2"/>\n'
        f'  <path d="M4.5 9 Q8 6 11.5 9" fill="none" stroke="{fg_sym}" stroke-width="2"/>\n'
        f'  <rect x="7" y="12" width="2.5" height="2.5" fill="{fg_sym}"/>',
    )

    aliases = {
        "scalable/apps/nemo.svg": "system-file-manager.svg",
        "scalable/apps/terminal.svg": "utilities-terminal.svg",
        "scalable/apps/accessories-text-editor.svg": "text-editor.svg",
        "scalable/apps/cs-general.svg": "preferences-system.svg",
        "scalable/apps/mintinstall.svg": "system-software-install.svg",
        "scalable/places/inode-directory.svg": "folder.svg",
    }
    return icons, aliases


def render_index_theme(mode: str) -> str:
    label = f"BRUTALinux-{mode.capitalize()}"
    dirs_csv = ",".join(DIRS)
    sections: list[str] = [
        "[Icon Theme]",
        f"Name={label}",
        "Inherits=Adwaita,hicolor",
        f"Comment=Yellow + Black Neo-Brutalist {mode.capitalize()} icon pack",
        f"Directories={dirs_csv}",
        "",
    ]
    context_map = {
        "actions": "Actions",
        "apps": "Applications",
        "categories": "Categories",
        "devices": "Devices",
        "mimetypes": "MimeTypes",
        "places": "Places",
        "status": "Status",
    }
    for d in DIRS:
        kind, cat = d.split("/")
        size = "16" if kind == "symbolic" else "48"
        sections.extend(
            [
                f"[{d}]",
                f"Size={size}",
                f"Context={context_map[cat]}",
                "Type=Scalable",
                "MinSize=16",
                "MaxSize=256",
                "",
            ]
        )
    return "\n".join(sections)


def validate_icon_pack(mode: str, icons: dict[str, str], aliases: dict[str, str]) -> list[str]:
    errors: list[str] = []
    pack_dir = ICONS_DIR / mode
    index_path = pack_dir / "index.theme"
    if not index_path.exists():
        return [f"Missing {index_path}"]

    parser = configparser.ConfigParser()
    parser.read(index_path, encoding="utf-8")
    if "Icon Theme" not in parser:
        errors.append(f"{index_path}: missing [Icon Theme] section")
    else:
        listed = [d.strip() for d in parser["Icon Theme"]["Directories"].split(",") if d.strip()]
        for d in listed:
            if d not in parser:
                errors.append(f"{index_path}: missing section [{d}]")
            if not (pack_dir / d).is_dir():
                errors.append(f"{pack_dir}: missing directory {d}")

    for rel in icons:
        svg_path = pack_dir / rel
        if not svg_path.exists():
            errors.append(f"Missing icon: {svg_path}")
            continue
        proc = subprocess.run(["xmllint", "--noout", str(svg_path)], capture_output=True, text=True)
        if proc.returncode != 0:
            errors.append(f"{svg_path}: xmllint failed: {proc.stderr.strip()}")

    for rel, target in aliases.items():
        alias_path = pack_dir / rel
        if not alias_path.is_symlink() or not alias_path.resolve().exists():
            errors.append(f"Broken icon alias symlink: {alias_path} -> {target}")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_pack = Path(tmpdir) / mode
        shutil.copytree(pack_dir, tmp_pack, symlinks=True)
        cache_proc = subprocess.run(
            ["gtk-update-icon-cache", "-f", "-q", str(tmp_pack)],
            capture_output=True,
            text=True,
        )
        if cache_proc.returncode != 0:
            errors.append(f"{pack_dir}: gtk-update-icon-cache failed: {cache_proc.stderr.strip()}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Generate Light and Dark icon packs.")
    args = parser.parse_args()

    data = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []

    for mode in ("light", "dark"):
        pack_dir = ICONS_DIR / mode
        icons, aliases = build_icon_map(data, mode)
        index_text = render_index_theme(mode)

        if args.write:
            for d in DIRS:
                (pack_dir / d).mkdir(parents=True, exist_ok=True)
            (pack_dir / "index.theme").write_text(index_text, encoding="utf-8")
            for rel, svg in icons.items():
                (pack_dir / rel).write_text(svg, encoding="utf-8")
            for rel, target in aliases.items():
                alias_path = pack_dir / rel
                if alias_path.exists() or alias_path.is_symlink():
                    alias_path.unlink()
                alias_path.symlink_to(target)
        else:
            if (pack_dir / "index.theme").read_text(encoding="utf-8") != index_text:
                errors.append(f"Stale file: {pack_dir / 'index.theme'}")

        errors.extend(validate_icon_pack(mode, icons, aliases))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print("OK: BRUTALinux Light/Dark icon packs built and verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
