#!/usr/bin/env python3
"""Shared safe user-level install, backup, manifest, and uninstall helpers."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_HOME_ROOTS = {
    Path("/"),
    Path("/usr"),
    Path("/etc"),
    Path("/var"),
    Path("/bin"),
    Path("/sbin"),
    Path("/lib"),
    Path("/lib64"),
    Path("/opt"),
    Path("/boot"),
    Path("/root"),
}

GSETTINGS_TARGETS = [
    ("org.cinnamon.theme", "name"),
    ("org.cinnamon.desktop.wm.preferences", "theme"),
    ("org.cinnamon.desktop.interface", "gtk-theme"),
    ("org.cinnamon.desktop.interface", "icon-theme"),
    ("org.cinnamon.desktop.interface", "cursor-theme"),
    ("org.cinnamon.desktop.background", "picture-uri"),
    ("org.cinnamon.desktop.background", "picture-options"),
    ("org.gnome.desktop.interface", "gtk-theme"),
    ("org.gnome.desktop.interface", "icon-theme"),
    ("org.gnome.desktop.interface", "cursor-theme"),
    ("org.gnome.desktop.interface", "color-scheme"),
]

WALLPAPER_STYLES = ("blocks", "grid", "stripes", "monolith", "bauhaus", "split", "matrix")


def validate_home_dir(home_dir: Path) -> Path:
    resolved = home_dir.resolve()
    if resolved in FORBIDDEN_HOME_ROOTS:
        raise ValueError(f"Refusing unsafe home directory: {resolved}")
    if os.name == "posix" and hasattr(os, "geteuid") and os.geteuid() == 0:
        raise PermissionError("Refusing to run BRUTALinux user installer as root")
    return resolved


def ensure_within_home(path: Path, home_dir: Path) -> Path:
    home = validate_home_dir(home_dir)
    # Check lexical normalization without resolving symlinks past target's parent
    candidate = Path(os.path.abspath(str(path)))
    if not candidate.is_relative_to(home) or candidate == home:
        raise ValueError(f"Refusing path outside user home ({home}): {candidate}")
    return candidate


def state_dir_for(home_dir: Path) -> Path:
    return ensure_within_home(home_dir / ".local" / "state" / "brutalinux", home_dir)


def render_metatheme_index(mode: str) -> str:
    label = f"BRUTALinux-{mode.capitalize()}"
    return (
        "[Desktop Entry]\n"
        "Type=X-GNOME-Metatheme\n"
        f"Name={label}\n"
        f"Comment=Yellow + Black Neo-Brutalist {mode.capitalize()} theme\n"
        "Encoding=UTF-8\n\n"
        "[X-GNOME-Metatheme]\n"
        f"GtkTheme={label}\n"
        f"MetacityTheme={label}\n"
        f"IconTheme={label}\n"
        f"CursorTheme=BRUTALinux-Cursors-{mode.capitalize()}\n"
        "ButtonLayout=menu:minimize,maximize,close\n"
    )


@dataclass
class CopyItem:
    src: Path | None
    dst: Path
    content: str | None = None


def build_install_items(home_dir: Path, include_applets: bool = True) -> list[CopyItem]:
    home = validate_home_dir(home_dir)
    items: list[CopyItem] = []

    def add_tree(src_root: Path, dst_root: Path) -> None:
        if not src_root.exists():
            raise FileNotFoundError(f"Missing required source directory: {src_root}")
        ensure_within_home(dst_root, home)
        for src_path in sorted(src_root.rglob("*")):
            if src_path.name == ".gitkeep" or src_path.name.endswith(".scss"):
                continue
            if src_path.is_dir():
                continue
            rel = src_path.relative_to(src_root)
            dst_path = ensure_within_home(dst_root / rel, home)
            items.append(CopyItem(src=src_path, dst=dst_path))

    for mode in ("light", "dark"):
        label = f"BRUTALinux-{mode.capitalize()}"
        theme_root = ensure_within_home(home / ".themes" / label, home)
        items.append(
            CopyItem(
                src=None,
                dst=ensure_within_home(theme_root / "index.theme", home),
                content=render_metatheme_index(mode),
            )
        )
        add_tree(ROOT / "themes" / "cinnamon" / mode, theme_root / "cinnamon")
        add_tree(ROOT / "themes" / "metacity-1" / mode, theme_root / "metacity-1")
        add_tree(ROOT / "themes" / "gtk-3.0" / mode, theme_root / "gtk-3.0")
        add_tree(ROOT / "themes" / "gtk-4.0" / mode, theme_root / "gtk-4.0")

        icon_root = ensure_within_home(home / ".local" / "share" / "icons" / label, home)
        add_tree(ROOT / "themes" / "icons" / mode, icon_root)

        cursor_root = ensure_within_home(
            home / ".local" / "share" / "icons" / f"BRUTALinux-Cursors-{mode.capitalize()}",
            home,
        )
        add_tree(ROOT / "themes" / "cursors" / mode, cursor_root)

    add_tree(ROOT / "assets" / "wallpapers", home / ".local" / "share" / "backgrounds" / "brutalinux")

    if include_applets:
        for uuid in ("brutal-clipboard@brutalinux", "brutal-quick-settings@brutalinux"):
            add_tree(
                ROOT / "applets" / uuid,
                home / ".local" / "share" / "cinnamon" / "applets" / uuid,
            )

    return items


def default_gsettings_runner(args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(["gsettings", *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def desired_gsettings(home_dir: Path, variant: str, wallpaper_style: str) -> dict[str, str]:
    if variant not in ("light", "dark"):
        raise ValueError(f"Unsupported variant: {variant}")
    if wallpaper_style not in WALLPAPER_STYLES:
        raise ValueError(f"Unsupported wallpaper style: {wallpaper_style}")

    label = f"BRUTALinux-{variant.capitalize()}"
    cursor_label = f"BRUTALinux-Cursors-{variant.capitalize()}"
    color_scheme = "prefer-dark" if variant == "dark" else "prefer-light"
    wallpaper_path = ensure_within_home(
        home_dir / ".local" / "share" / "backgrounds" / "brutalinux" / "4k" / f"brutal-{variant}-{wallpaper_style}-4k.png",
        home_dir,
    )
    return {
        "org.cinnamon.theme::name": f"'{label}'",
        "org.cinnamon.desktop.wm.preferences::theme": f"'{label}'",
        "org.cinnamon.desktop.interface::gtk-theme": f"'{label}'",
        "org.cinnamon.desktop.interface::icon-theme": f"'{label}'",
        "org.cinnamon.desktop.interface::cursor-theme": f"'{cursor_label}'",
        "org.cinnamon.desktop.background::picture-uri": f"'{wallpaper_path.as_uri()}'",
        "org.cinnamon.desktop.background::picture-options": "'zoom'",
        "org.gnome.desktop.interface::gtk-theme": f"'{label}'",
        "org.gnome.desktop.interface::icon-theme": f"'{label}'",
        "org.gnome.desktop.interface::cursor-theme": f"'{cursor_label}'",
        "org.gnome.desktop.interface::color-scheme": f"'{color_scheme}'",
    }


def backup_gsettings(
    backup_path: Path,
    home_dir: Path,
    gsettings_fn: Callable[[list[str]], tuple[int, str, str]],
) -> dict[str, str]:
    ensure_within_home(backup_path, home_dir)
    if backup_path.exists():
        existing = json.loads(backup_path.read_text(encoding="utf-8"))
        return existing["settings"]

    captured: dict[str, str] = {}
    for schema, key in GSETTINGS_TARGETS:
        rc, out, _err = gsettings_fn(["get", schema, key])
        if rc == 0 and out:
            captured[f"{schema}::{key}"] = out

    payload = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "settings": captured,
    }
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    backup_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return captured


def _record_new_dirs(path: Path, home_dir: Path, created_dirs: list[str], seen: set[str]) -> None:
    missing: list[Path] = []
    cur = path.parent
    while cur != home_dir and not cur.exists():
        ensure_within_home(cur, home_dir)
        missing.append(cur)
        cur = cur.parent
    for d in reversed(missing):
        s = str(d)
        if s not in seen:
            seen.add(s)
            created_dirs.append(s)


def run_install(
    home_dir: Path,
    variant: str = "dark",
    wallpaper_style: str = "blocks",
    include_applets: bool = True,
    apply: bool = False,
    gsettings_fn: Callable[[list[str]], tuple[int, str, str]] = default_gsettings_runner,
) -> dict:
    home = validate_home_dir(home_dir)
    items = build_install_items(home, include_applets=include_applets)
    target_settings = desired_gsettings(home, variant, wallpaper_style)
    sdir = state_dir_for(home)
    manifest_path = ensure_within_home(sdir / "manifest.json", home)
    backup_path = ensure_within_home(sdir / "backup.json", home)

    if not apply:
        return {
            "mode": "dry-run",
            "home": str(home),
            "variant": variant,
            "wallpaper_style": wallpaper_style,
            "file_count": len(items),
            "state_dir": str(sdir),
            "settings_preview": target_settings,
        }

    # Load previous manifest dirs if re-installing
    created_dirs: list[str] = []
    seen_dirs: set[str] = set()
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        for d in old.get("created_dirs", []):
            seen_dirs.add(d)
            created_dirs.append(d)

    backup_gsettings(backup_path, home, gsettings_fn)

    installed_files: list[str] = []
    for item in items:
        dst = ensure_within_home(item.dst, home)
        _record_new_dirs(dst, home, created_dirs, seen_dirs)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        if item.content is not None:
            dst.write_text(item.content, encoding="utf-8")
        elif item.src is not None:
            if item.src.is_symlink():
                dst.symlink_to(os.readlink(item.src))
            else:
                shutil.copy2(item.src, dst)
        installed_files.append(str(dst))

    manifest = {
        "version": 1,
        "installed_at": datetime.now(timezone.utc).isoformat(),
        "variant": variant,
        "wallpaper_style": wallpaper_style,
        "files": installed_files,
        "created_dirs": created_dirs,
    }
    sdir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    applied_settings: list[str] = []
    for full_key, val in target_settings.items():
        schema, key = full_key.split("::", 1)
        rc, _out, err = gsettings_fn(["set", schema, key, val])
        if rc == 0:
            applied_settings.append(full_key)
        elif "No such schema" not in err and "No such key" not in err:
            raise RuntimeError(f"gsettings set {schema} {key} failed: {err}")

    return {
        "mode": "apply",
        "home": str(home),
        "variant": variant,
        "wallpaper_style": wallpaper_style,
        "file_count": len(installed_files),
        "manifest": str(manifest_path),
        "backup": str(backup_path),
        "applied_settings": applied_settings,
    }


def run_uninstall(
    home_dir: Path,
    apply: bool = False,
    gsettings_fn: Callable[[list[str]], tuple[int, str, str]] = default_gsettings_runner,
) -> dict:
    home = validate_home_dir(home_dir)
    sdir = state_dir_for(home)
    manifest_path = ensure_within_home(sdir / "manifest.json", home)
    backup_path = ensure_within_home(sdir / "backup.json", home)

    if not manifest_path.exists():
        raise FileNotFoundError(f"No BRUTALinux install manifest found at {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    tracked_files = [ensure_within_home(Path(p), home) for p in manifest.get("files", [])]
    tracked_dirs = [ensure_within_home(Path(d), home) for d in manifest.get("created_dirs", [])]

    backup_settings: dict[str, str] = {}
    if backup_path.exists():
        backup_settings = json.loads(backup_path.read_text(encoding="utf-8")).get("settings", {})

    if not apply:
        return {
            "mode": "dry-run",
            "home": str(home),
            "files_to_remove": len(tracked_files),
            "dirs_to_remove": len(tracked_dirs),
            "settings_to_restore": len(backup_settings),
        }

    restored: list[str] = []
    for full_key, val in backup_settings.items():
        schema, key = full_key.split("::", 1)
        rc, _out, err = gsettings_fn(["set", schema, key, val])
        if rc == 0:
            restored.append(full_key)
        elif "No such schema" not in err and "No such key" not in err:
            raise RuntimeError(f"gsettings restore {schema} {key} failed: {err}")

    removed_files = 0
    for fpath in tracked_files:
        if fpath.is_symlink() or fpath.is_file():
            fpath.unlink()
            removed_files += 1

    removed_dirs = 0
    for dpath in sorted(tracked_dirs, key=lambda p: len(p.parts), reverse=True):
        if dpath.is_dir() and not any(dpath.iterdir()):
            dpath.rmdir()
            removed_dirs += 1

    for meta in (manifest_path, backup_path):
        if meta.exists():
            meta.unlink()
    if sdir.is_dir() and not any(sdir.iterdir()):
        sdir.rmdir()

    return {
        "mode": "apply",
        "home": str(home),
        "removed_files": removed_files,
        "removed_dirs": removed_dirs,
        "restored_settings": restored,
    }
