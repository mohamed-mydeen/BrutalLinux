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
    ("org.cinnamon.desktop.interface", "gtk-theme"): "'Mint-Y-Dark'",
    ("org.cinnamon.desktop.interface", "icon-theme"): "'Mint-Y'",
    ("org.cinnamon.desktop.interface", "cursor-theme"): "'Bibata-Modern-Classic'",
    ("org.cinnamon.desktop.background", "picture-uri"): "'file:///usr/share/backgrounds/default.jpg'",
    ("org.cinnamon.desktop.background", "picture-options"): "'zoom'",
    ("org.gnome.desktop.interface", "gtk-theme"): "'Mint-Y-Dark'",
    ("org.gnome.desktop.interface", "icon-theme"): "'Mint-Y'",
    ("org.gnome.desktop.interface", "cursor-theme"): "'Bibata-Modern-Classic'",
    ("org.gnome.desktop.interface", "color-scheme"): "'prefer-dark'",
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
            self.assertEqual(gs.calls, [])

    def test_install_backup_preserve_user_files_and_uninstall_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            # Pre-existing user files that must never be deleted
            custom_theme = home / ".themes" / "MyCustomTheme" / "index.theme"
            custom_theme.parent.mkdir(parents=True)
            custom_theme.write_text("custom", encoding="utf-8")

            gs = FakeGSettings(INITIAL_SETTINGS)

            # Apply dark variant
            res1 = run_install(home, variant="dark", wallpaper_style="grid", apply=True, gsettings_fn=gs)
            self.assertEqual(res1["mode"], "apply")
            self.assertEqual(gs.store[("org.cinnamon.theme", "name")], "'BRUTALinux-Dark'")
            self.assertEqual(gs.store[("org.cinnamon.desktop.interface", "gtk-theme")], "'BRUTALinux-Dark'")
            self.assertEqual(gs.store[("org.cinnamon.desktop.interface", "cursor-theme")], "'BRUTALinux-Cursors-Dark'")
            self.assertTrue((home / ".themes" / "BRUTALinux-Dark" / "cinnamon" / "cinnamon.css").exists())
            self.assertTrue((home / ".themes" / "BRUTALinux-Light" / "gtk-3.0" / "gtk.css").exists())
            self.assertTrue((home / ".themes" / "BRUTALinux-Light" / "gtk-4.0" / "gtk.css").exists())
            self.assertTrue((home / ".local" / "share" / "cinnamon" / "applets" / "brutal-clipboard@brutalinux" / "applet.js").exists())

            # Re-install light variant; original backup must stay Mint-Y-Dark
            run_install(home, variant="light", wallpaper_style="blocks", apply=True, gsettings_fn=gs)
            self.assertEqual(gs.store[("org.cinnamon.theme", "name")], "'BRUTALinux-Light'")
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
            self.assertFalse((home / ".local" / "state" / "brutalinux").exists())
            self.assertTrue(custom_theme.exists())
            self.assertEqual(custom_theme.read_text(encoding="utf-8"), "custom")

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
