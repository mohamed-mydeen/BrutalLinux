#!/usr/bin/env python3
"""BRUTALinux About & System Information dialog."""

from __future__ import annotations

import json
import os
import platform
import subprocess
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402


def load_about_data() -> dict[str, str]:
    candidates = [
        Path(__file__).resolve().parent / "about.json",
        Path(__file__).resolve().parent.parent / "assets" / "about.json",
    ]
    for path in candidates:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return {
        "project": "BRUTALinux",
        "version": "1.0.1",
        "developer": "Mohamed Mydeen",
        "description": "A Neo-Brutalist desktop experience for Linux Mint Cinnamon.",
        "github": "",
    }


def read_system_info() -> list[tuple[str, str]]:
    os_name = platform.system()
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        for line in os_release.read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                os_name = line.split("=", 1)[1].strip().strip('"')
                break

    cinnamon_ver = "Cinnamon"
    try:
        proc = subprocess.run(["cinnamon", "--version"], capture_output=True, text=True, timeout=2)
        if proc.returncode == 0 and proc.stdout.strip():
            cinnamon_ver = proc.stdout.strip()
    except OSError:
        pass

    cpu_model = platform.processor() or "Unknown"
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break

    mem_gb = "Unknown"
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                mem_gb = f"{kb / (1024 * 1024):.1f} GiB"
                break

    return [
        ("Operating System", os_name),
        ("Desktop Environment", cinnamon_ver),
        ("Kernel", platform.release()),
        ("Processor", cpu_model),
        ("Memory", mem_gb),
    ]


class BrutalAboutWindow(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="About BRUTALinux")
        self.set_default_size(460, -1)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_border_width(20)
        self.connect("destroy", Gtk.main_quit)

        data = load_about_data()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        icon = Gtk.Image.new_from_icon_name("preferences-desktop-theme", Gtk.IconSize.DIALOG)
        header.pack_start(icon, False, False, 0)

        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        title_lbl = Gtk.Label()
        title_lbl.set_markup(
            f"<span size='x-large' weight='bold'>{data.get('project', 'BRUTALinux')}</span>  "
            f"<span weight='bold'>v{data.get('version', '1.0.1')}</span>"
        )
        title_lbl.set_halign(Gtk.Align.START)
        dev_lbl = Gtk.Label()
        dev_lbl.set_markup(f"<b>Developed by {data.get('developer', 'Mohamed Mydeen')}</b>")
        dev_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label=data.get("description", ""))
        desc_lbl.set_line_wrap(True)
        desc_lbl.set_xalign(0)

        title_box.pack_start(title_lbl, False, False, 0)
        title_box.pack_start(dev_lbl, False, False, 0)
        title_box.pack_start(desc_lbl, False, False, 0)
        header.pack_start(title_box, True, True, 0)
        root.pack_start(header, False, False, 0)

        if data.get("github"):
            link = Gtk.LinkButton.new_with_label(data["github"], "GitHub: " + data["github"])
            link.set_halign(Gtk.Align.START)
            root.pack_start(link, False, False, 0)

        root.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 4)

        sys_heading = Gtk.Label()
        sys_heading.set_markup("<b>System Information</b>")
        sys_heading.set_halign(Gtk.Align.START)
        root.pack_start(sys_heading, False, False, 0)

        grid = Gtk.Grid(column_spacing=16, row_spacing=6)
        for row_idx, (key, val) in enumerate(read_system_info()):
            k_lbl = Gtk.Label(label=f"{key}:")
            k_lbl.set_halign(Gtk.Align.START)
            k_lbl.get_style_context().add_class("dim-label")
            v_lbl = Gtk.Label(label=val)
            v_lbl.set_halign(Gtk.Align.START)
            v_lbl.set_selectable(True)
            grid.attach(k_lbl, 0, row_idx, 1, 1)
            grid.attach(v_lbl, 1, row_idx, 1, 1)
        root.pack_start(grid, False, False, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        close_btn = Gtk.Button(label="Close")
        close_btn.connect("clicked", lambda _w: self.close())
        btn_box.pack_end(close_btn, False, False, 0)
        root.pack_start(btn_box, False, False, 4)


def main() -> int:
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        return 0
    win = BrutalAboutWindow()
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
