#!/usr/bin/env python3
"""Isolated tests for BRUTALinux user-level installer and uninstaller."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import install as install_cli  # noqa: E402
import uninstall as uninstall_cli  # noqa: E402
from installer_lib import (  # noqa: E402
    PLANK_DOCK_SCHEMA,
    ensure_within_home,
    run_install,
    run_uninstall,
    validate_home_dir,
)


class FakeGSettings:
    def __init__(self, initial: dict[tuple[str, str], str]) -> None:
        self.store = dict(initial)
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> tuple[int, str, str]:
        self.calls.append(list(args))
        cmd = args[0]
        if cmd == "get":
            key = (args[1], args[2])
            if key not in self.store:
                return 1, "", f"No such key {key}"
            return 0, self.store[key], ""
        if cmd == "set":
            key = (args[1], args[2])
            self.store[key] = args[3]
            return 0, "", ""
        return 1, "", f"Unsupported command {cmd}"


INITIAL_SETTINGS = {
    ("org.cinnamon.theme", "name"): "'Mint-Y-Dark'",
    ("org.cinnamon.desktop.wm.preferences", "theme"): "'Mint-Y'",
    ("org.cinnamon.desktop.wm.preferences", "button-layout"): "':minimize,maximize,close'",
    ("org.cinnamon", "panels-enabled"): "['1:0:top']",
    ("org.cinnamon", "panels-height"): "['1:40']",
    ("org.cinnamon", "panels-autohide"): "['1:false']",
    ("org.cinnamon", "enabled-applets"): (
        "['panel1:left:0:menu@cinnamon.org:0', 'panel1:left:1:separator@cinnamon.org:1', "
        "'panel1:left:2:grouped-window-list@cinnamon.org:2', 'panel1:right:0:systray@cinnamon.org:3', "
        "'panel1:right:1:network@cinnamon.org:7', 'panel1:right:2:sound@cinnamon.org:8', "
        "'panel1:right:3:power@cinnamon.org:9', 'panel1:right:4:notifications@cinnamon.org:10', "
        "'panel1:right:5:calendar@cinnamon.org:13', 'panel2:right:0:calendar@cinnamon.org:15']"
    ),
    ("org.cinnamon", "enabled-extensions"): "@as []",
    ("org.cinnamon.desktop.interface", "gtk-theme"): "'Mint-Y-Dark'",
    ("org.cinnamon.desktop.interface", "icon-theme"): "'Mint-Y'",
    ("org.cinnamon.desktop.interface", "cursor-theme"): "'Bibata-Modern-Classic'",
    ("org.cinnamon.background", "mode"): "'wallpaper'",
    ("org.cinnamon.desktop.background.slideshow", "slideshow-enabled"): "true",
    ("org.cinnamon.desktop.background.slideshow", "image-source"): "'xml:///usr/share/cinnamon-background-properties/linuxmint-wallpapers.xml'",
    ("org.cinnamon.desktop.background", "picture-uri"): "'file:///usr/share/backgrounds/default.jpg'",
    ("org.cinnamon.desktop.background", "picture-options"): "'zoom'",
    ("org.gnome.desktop.background", "picture-uri"): "'file:///usr/share/backgrounds/default.jpg'",
    ("org.gnome.desktop.background", "picture-uri-dark"): "'file:///usr/share/backgrounds/default-dark.jpg'",
    ("org.gnome.desktop.background", "picture-options"): "'zoom'",
    ("org.gnome.desktop.interface", "gtk-theme"): "'Mint-Y-Dark'",
    ("org.gnome.desktop.interface", "icon-theme"): "'Mint-Y'",
    ("org.gnome.desktop.interface", "cursor-theme"): "'Bibata-Modern-Classic'",
    ("org.gnome.desktop.interface", "color-scheme"): "'prefer-dark'",
    ("org.cinnamon.desktop.screensaver", "font-time"): "'Ubuntu 64'",
    ("org.cinnamon.desktop.screensaver", "font-date"): "'Ubuntu 24'",
    ("org.cinnamon.desktop.screensaver", "floating-widgets"): "true",
    ("net.launchpad.plank", "enabled-docks"): "['dock1']",
    (PLANK_DOCK_SCHEMA, "alignment"): "'center'",
    (PLANK_DOCK_SCHEMA, "items-alignment"): "'center'",
    (PLANK_DOCK_SCHEMA, "position"): "'bottom'",
    (PLANK_DOCK_SCHEMA, "offset"): "0",
    (PLANK_DOCK_SCHEMA, "icon-size"): "48",
    (PLANK_DOCK_SCHEMA, "zoom-enabled"): "false",
    (PLANK_DOCK_SCHEMA, "zoom-percent"): "150",
    (PLANK_DOCK_SCHEMA, "hide-mode"): "'intelligent'",
    (PLANK_DOCK_SCHEMA, "hide-delay"): "0",
    (PLANK_DOCK_SCHEMA, "unhide-delay"): "0",
    (PLANK_DOCK_SCHEMA, "auto-pinning"): "true",
    (PLANK_DOCK_SCHEMA, "pinned-only"): "false",
    (PLANK_DOCK_SCHEMA, "show-dock-item"): "false",
    (PLANK_DOCK_SCHEMA, "tooltips-enabled"): "true",
    (PLANK_DOCK_SCHEMA, "theme"): "'Default'",
}


class InstallerTests(unittest.TestCase):
    def test_rejects_system_directories_and_traversal(self) -> None:
        for bad in (Path("/"), Path("/usr"), Path("/etc"), Path("/root")):
            with self.assertRaises(ValueError):
                validate_home_dir(bad)

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with self.assertRaises(ValueError):
                ensure_within_home(home / ".." / "outside", home)
            with self.assertRaises(ValueError):
                ensure_within_home(Path("/etc/passwd"), home)
            with self.assertRaises(ValueError):
                ensure_within_home(home, home)

    def test_dry_run_makes_zero_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            gs = FakeGSettings(INITIAL_SETTINGS)
            res = run_install(home, variant="dark", wallpaper_style="blocks", apply=False, gsettings_fn=gs)
            self.assertEqual(res["mode"], "dry-run")
            self.assertGreater(res["file_count"], 100)
            self.assertEqual(list(home.iterdir()), [])
            self.assertEqual([c for c in gs.calls if c[0] != "get"], [])

    def test_install_backup_preserve_user_files_and_uninstall_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            # Pre-existing user files that must never be deleted
            custom_theme = home / ".themes" / "MyCustomTheme" / "index.theme"
            custom_theme.parent.mkdir(parents=True)
            custom_theme.write_text("custom", encoding="utf-8")

            folders_lst = home / ".config" / "cinnamon" / "backgrounds" / "user-folders.lst"
            folders_lst.parent.mkdir(parents=True)
            folders_lst.write_text(f"{home / 'Pictures'}\n", encoding="utf-8")

            gs = FakeGSettings(INITIAL_SETTINGS)

            # Apply dark variant
            res1 = run_install(home, variant="dark", wallpaper_style="grid", apply=True, gsettings_fn=gs)
            self.assertEqual(res1["mode"], "apply")
            self.assertEqual(gs.store[("org.cinnamon.theme", "name")], "'BRUTALinux-Dark'")
            self.assertEqual(gs.store[("org.cinnamon.desktop.wm.preferences", "button-layout")], "'close,minimize,maximize:'")
            self.assertEqual(gs.store[("org.cinnamon", "panels-enabled")], "['1:0:top']")
            applets = gs.store[("org.cinnamon", "enabled-applets")]
            self.assertIn("panel1:center:0:calendar@cinnamon.org:13", applets)
            self.assertIn("panel1:right:", applets)
            self.assertIn("brutal-quick-settings@brutalinux", applets)
            self.assertNotIn("power@cinnamon.org", applets)
            self.assertIn("notifications@cinnamon.org:10", applets)
            self.assertNotIn("network@cinnamon.org", applets)
            self.assertNotIn("sound@cinnamon.org", applets)
            self.assertNotIn("grouped-window-list@cinnamon.org", applets)
            self.assertNotIn("panel2:", applets)
            self.assertEqual(gs.store[(PLANK_DOCK_SCHEMA, "theme")], "'BRUTALinux-Dock-Dark'")
            self.assertEqual(gs.store[(PLANK_DOCK_SCHEMA, "zoom-enabled")], "true")
            self.assertEqual(gs.store[(PLANK_DOCK_SCHEMA, "zoom-percent")], "145")
            self.assertEqual(gs.store[("org.cinnamon.desktop.interface", "gtk-theme")], "'BRUTALinux-Dark'")
            self.assertEqual(gs.store[("org.cinnamon.desktop.interface", "cursor-theme")], "'BRUTALinux-Cursors-Dark'")
            self.assertEqual(gs.store[("org.cinnamon.desktop.screensaver", "font-time")], "'Ubuntu Sans Bold 76'")
            self.assertEqual(gs.store[("org.cinnamon.desktop.screensaver", "floating-widgets")], "false")
            self.assertTrue((home / ".themes" / "BRUTALinux-Dark" / "cinnamon" / "cinnamon.css").exists())
            self.assertTrue((home / ".themes" / "BRUTALinux-Light" / "gtk-3.0" / "gtk.css").exists())
            self.assertTrue((home / ".themes" / "BRUTALinux-Light" / "gtk-4.0" / "gtk.css").exists())
            self.assertTrue((home / ".local" / "share" / "plank" / "themes" / "BRUTALinux-Dock-Light" / "dock.theme").exists())
            self.assertTrue((home / ".local" / "share" / "plank" / "themes" / "BRUTALinux-Dock-Dark" / "dock.theme").exists())
            self.assertTrue((home / ".config" / "autostart" / "brutalinux-dock.desktop").exists())
            self.assertTrue((home / ".local" / "share" / "cinnamon" / "applets" / "brutal-clipboard@brutalinux" / "applet.js").exists())
            self.assertTrue((home / ".local" / "share" / "cinnamon" / "extensions" / "brutal-end-session@brutalinux" / "extension.js").exists())
            self.assertIn("brutal-end-session@brutalinux", gs.store[("org.cinnamon", "enabled-extensions")])

            # Re-install light variant; original backup must stay Mint-Y-Dark
            run_install(home, variant="light", wallpaper_style="blocks", apply=True, gsettings_fn=gs)
            self.assertEqual(gs.store[("org.cinnamon.theme", "name")], "'BRUTALinux-Light'")
            self.assertEqual(gs.store[(PLANK_DOCK_SCHEMA, "theme")], "'BRUTALinux-Dock-Light'")
            self.assertEqual(gs.store[("org.cinnamon.desktop.background.slideshow", "slideshow-enabled")], "false")
            self.assertEqual(
                gs.store[("org.gnome.desktop.background", "picture-uri")],
                gs.store[("org.cinnamon.desktop.background", "picture-uri")],
            )
            self.assertIn("backgrounds/brutalinux/4k", folders_lst.read_text(encoding="utf-8"))
            backup = json.loads((home / ".local" / "state" / "brutalinux" / "backup.json").read_text(encoding="utf-8"))
            self.assertEqual(backup["settings"]["org.cinnamon.theme::name"], "'Mint-Y-Dark'")

            # Uninstall dry-run leaves files intact
            dry_un = run_uninstall(home, apply=False, gsettings_fn=gs)
            self.assertEqual(dry_un["mode"], "dry-run")
            self.assertTrue((home / ".themes" / "BRUTALinux-Dark").exists())

            # Uninstall apply restores original settings and deletes only tracked files
            un = run_uninstall(home, apply=True, gsettings_fn=gs)
            self.assertEqual(un["mode"], "apply")
            self.assertGreater(un["removed_files"], 100)
            self.assertEqual(gs.store, INITIAL_SETTINGS)
            self.assertFalse((home / ".themes" / "BRUTALinux-Dark").exists())
            self.assertFalse((home / ".themes" / "BRUTALinux-Light").exists())
            self.assertFalse((home / ".local" / "share" / "plank" / "themes" / "BRUTALinux-Dock-Light").exists())
            self.assertFalse((home / ".config" / "autostart" / "brutalinux-dock.desktop").exists())
            self.assertFalse((home / ".local" / "share" / "cinnamon" / "extensions" / "brutal-end-session@brutalinux").exists())
            self.assertFalse((home / ".local" / "state" / "brutalinux").exists())
            self.assertTrue(custom_theme.exists())
            self.assertEqual(custom_theme.read_text(encoding="utf-8"), "custom")
            self.assertEqual(folders_lst.read_text(encoding="utf-8"), f"{home / 'Pictures'}\n")

    def test_uninstall_rejects_missing_or_tampered_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            gs = FakeGSettings(INITIAL_SETTINGS)
            with self.assertRaises(FileNotFoundError):
                run_uninstall(home, apply=True, gsettings_fn=gs)

            # Tampered manifest pointing outside home must be rejected
            sdir = home / ".local" / "state" / "brutalinux"
            sdir.mkdir(parents=True)
            (sdir / "manifest.json").write_text(
                json.dumps({"files": ["/etc/passwd"], "created_dirs": []}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                run_uninstall(home, apply=True, gsettings_fn=gs)

    def test_cli_dry_run_and_error_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = install_cli.main(["--dry-run", "--home", tmp])
            self.assertEqual(rc, 0)
            rc_bad_home = install_cli.main(["--dry-run", "--home", "/usr"])
            self.assertEqual(rc_bad_home, 1)
            rc_missing = uninstall_cli.main(["--apply", "--home", tmp])
            self.assertEqual(rc_missing, 1)


if __name__ == "__main__":
    unittest.main()
