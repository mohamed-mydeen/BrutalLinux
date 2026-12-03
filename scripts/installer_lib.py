#!/usr/bin/env python3
"""Shared safe user-level install, backup, manifest, and uninstall helpers."""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
PLANK_DOCK_SCHEMA = "net.launchpad.plank.dock.settings:/net/launchpad/plank/docks/dock1/"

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
    ("org.cinnamon.desktop.wm.preferences", "button-layout"),
    ("org.cinnamon", "panels-enabled"),
    ("org.cinnamon", "panels-height"),
    ("org.cinnamon", "panels-autohide"),
    ("org.cinnamon", "enabled-applets"),
    ("org.cinnamon", "enabled-extensions"),
    ("org.cinnamon.desktop.interface", "gtk-theme"),
    ("org.cinnamon.desktop.interface", "icon-theme"),
    ("org.cinnamon.desktop.interface", "cursor-theme"),
    ("org.cinnamon.background", "mode"),
    ("org.cinnamon.desktop.background.slideshow", "slideshow-enabled"),
    ("org.cinnamon.desktop.background.slideshow", "image-source"),
    ("org.cinnamon.desktop.background", "picture-uri"),
    ("org.cinnamon.desktop.background", "picture-options"),
    ("org.gnome.desktop.background", "picture-uri"),
    ("org.gnome.desktop.background", "picture-uri-dark"),
    ("org.gnome.desktop.background", "picture-options"),
    ("org.gnome.desktop.interface", "gtk-theme"),
    ("org.gnome.desktop.interface", "icon-theme"),
    ("org.gnome.desktop.interface", "cursor-theme"),
    ("org.gnome.desktop.interface", "color-scheme"),
    ("org.cinnamon.desktop.screensaver", "font-time"),
    ("org.cinnamon.desktop.screensaver", "font-date"),
    ("org.cinnamon.desktop.screensaver", "floating-widgets"),
    ("net.launchpad.plank", "enabled-docks"),
    (PLANK_DOCK_SCHEMA, "alignment"),
    (PLANK_DOCK_SCHEMA, "items-alignment"),
    (PLANK_DOCK_SCHEMA, "position"),
    (PLANK_DOCK_SCHEMA, "offset"),
    (PLANK_DOCK_SCHEMA, "icon-size"),
    (PLANK_DOCK_SCHEMA, "zoom-enabled"),
    (PLANK_DOCK_SCHEMA, "zoom-percent"),
    (PLANK_DOCK_SCHEMA, "hide-mode"),
    (PLANK_DOCK_SCHEMA, "hide-delay"),
    (PLANK_DOCK_SCHEMA, "unhide-delay"),
    (PLANK_DOCK_SCHEMA, "auto-pinning"),
    (PLANK_DOCK_SCHEMA, "pinned-only"),
    (PLANK_DOCK_SCHEMA, "show-dock-item"),
    (PLANK_DOCK_SCHEMA, "tooltips-enabled"),
    (PLANK_DOCK_SCHEMA, "theme"),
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
        "ButtonLayout=close,minimize,maximize:\n"
    )


def render_about_desktop(home_dir: Path) -> str:
    script_path = ensure_within_home(home_dir / ".local" / "share" / "brutalinux" / "brutalinux-about.py", home_dir)
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=About BRUTALinux\n"
        "Comment=BRUTALinux project and creator information\n"
        f"Exec=python3 {script_path}\n"
        "Icon=preferences-desktop-theme\n"
        "Terminal=false\n"
        "Categories=Settings;System;\n"
    )


def render_plank_autostart() -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=BRUTALinux Dock\n"
        "Comment=macOS-style Plank application dock for BRUTALinux\n"
        "Exec=/usr/bin/plank\n"
        "Icon=plank\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
        "OnlyShowIn=X-Cinnamon;Cinnamon;\n"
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

        plank_root = ensure_within_home(
            home / ".local" / "share" / "plank" / "themes" / f"BRUTALinux-Dock-{mode.capitalize()}",
            home,
        )
        add_tree(ROOT / "themes" / "plank" / mode, plank_root)

    add_tree(ROOT / "assets" / "wallpapers", home / ".local" / "share" / "backgrounds" / "brutalinux")
    items.append(
        CopyItem(
            src=None,
            dst=ensure_within_home(home / ".config" / "autostart" / "brutalinux-dock.desktop", home),
            content=render_plank_autostart(),
        )
    )
    items.append(
        CopyItem(
            src=ROOT / "assets" / "about.json",
            dst=ensure_within_home(home / ".local" / "share" / "brutalinux" / "about.json", home),
        )
    )
    items.append(
        CopyItem(
            src=ROOT / "scripts" / "brutalinux-about.py",
            dst=ensure_within_home(home / ".local" / "share" / "brutalinux" / "brutalinux-about.py", home),
        )
    )
    items.append(
        CopyItem(
            src=None,
            dst=ensure_within_home(home / ".local" / "share" / "applications" / "brutalinux-about.desktop", home),
            content=render_about_desktop(home),
        )
    )

    if include_applets:
        for uuid in ("brutal-clipboard@brutalinux", "brutal-quick-settings@brutalinux"):
            add_tree(
                ROOT / "applets" / uuid,
                home / ".local" / "share" / "cinnamon" / "applets" / uuid,
            )
        ext_uuid = "brutal-end-session@brutalinux"
        add_tree(
            ROOT / "extensions" / ext_uuid,
            home / ".local" / "share" / "cinnamon" / "extensions" / ext_uuid,
        )

    return items


def default_gsettings_runner(args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(["gsettings", *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def transform_enabled_applets(raw_value: str, include_quick_settings: bool = True) -> str:
    """Arrange macOS top panel1 (centered clock, Control Center, no duplicate Wi-Fi/Sound) and retire panel2."""
    entries = ast.literal_eval(raw_value)
    if not isinstance(entries, list):
        raise ValueError("enabled-applets must be a list")

    left_items: list[tuple[str, str]] = []
    center_items: list[tuple[str, str]] = []
    right_items: list[tuple[str, str]] = []
    other_items: list[str] = []

    dock_uuids = {"grouped-window-list@cinnamon.org", "window-list@cinnamon.org", "panel-launchers@cinnamon.org"}
    replaced_uuids = {"network@cinnamon.org", "sound@cinnamon.org", "brutal-quick-settings@brutalinux"}
    if include_quick_settings:
        replaced_uuids.add("power@cinnamon.org")

    for entry in entries:
        parts = entry.split(":", 4)
        if len(parts) not in (4, 5):
            other_items.append(entry)
            continue
        panel, zone, _pos, uuid = parts[:4]
        suffix = f":{parts[4]}" if len(parts) == 5 else ""
        if panel == "panel1":
            if uuid == "calendar@cinnamon.org":
                center_items.append((uuid, suffix))
            elif uuid in dock_uuids or uuid in replaced_uuids:
                continue
            elif uuid == "separator@cinnamon.org" and zone == "left":
                continue
            elif zone == "left":
                left_items.append((uuid, suffix))
            elif zone == "center":
                center_items.append((uuid, suffix))
            else:
                right_items.append((uuid, suffix))
        elif panel == "panel2":
            continue
        else:
            other_items.append(entry)

    # Group trailing status applets in clean macOS order: ... -> power -> quick-settings -> notifications -> cornerbar
    trailing_uuids = ("power@cinnamon.org", "notifications@cinnamon.org", "cornerbar@cinnamon.org")
    trailing_map: dict[str, list[tuple[str, str]]] = {u: [] for u in trailing_uuids}
    ordered_right: list[tuple[str, str]] = []
    for item in right_items:
        if item[0] in trailing_map:
            trailing_map[item[0]].append(item)
        else:
            ordered_right.append(item)

    ordered_right.extend(trailing_map["power@cinnamon.org"])
    if include_quick_settings:
        ordered_right.append(("brutal-quick-settings@brutalinux", ""))
    ordered_right.extend(trailing_map["notifications@cinnamon.org"])
    ordered_right.extend(trailing_map["cornerbar@cinnamon.org"])

    result: list[str] = []
    for idx, (uuid, suffix) in enumerate(left_items):
        result.append(f"panel1:left:{idx}:{uuid}{suffix}")
    for idx, (uuid, suffix) in enumerate(center_items):
        result.append(f"panel1:center:{idx}:{uuid}{suffix}")
    for idx, (uuid, suffix) in enumerate(ordered_right):
        result.append(f"panel1:right:{idx}:{uuid}{suffix}")
    result.extend(other_items)
    return "[" + ", ".join(repr(item) for item in result) + "]"


def transform_enabled_extensions(
    raw_value: str | None,
    include_end_session: bool = True,
) -> str:
    """Enable BRUTALinux macOS end-session extension while preserving existing user extensions."""
    if not raw_value or raw_value.strip() == "@as []":
        entries: list[str] = []
    else:
        parsed = ast.literal_eval(raw_value)
        if not isinstance(parsed, list):
            raise ValueError("enabled-extensions must be a list")
        entries = [str(item) for item in parsed]

    ext_uuid = "brutal-end-session@brutalinux"
    filtered = [item for item in entries if item != ext_uuid]
    if include_end_session:
        filtered.append(ext_uuid)
    if not filtered:
        return "@as []"
    return "[" + ", ".join(repr(item) for item in filtered) + "]"


def desired_gsettings(
    home_dir: Path,
    variant: str,
    wallpaper_style: str,
    original_applets: str | None = None,
    original_extensions: str | None = None,
    include_applets: bool = True,
) -> dict[str, str]:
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
    wallpaper_uri = wallpaper_path.as_uri()
    settings = {
        "org.cinnamon.theme::name": f"'{label}'",
        "org.cinnamon.desktop.wm.preferences::theme": f"'{label}'",
        "org.cinnamon.desktop.wm.preferences::button-layout": "'close,minimize,maximize:'",
        "org.cinnamon::panels-enabled": "['1:0:top']",
        "org.cinnamon::panels-height": "['1:32']",
        "org.cinnamon::panels-autohide": "['1:false']",
        "org.cinnamon.desktop.interface::gtk-theme": f"'{label}'",
        "org.cinnamon.desktop.interface::icon-theme": f"'{label}'",
        "org.cinnamon.desktop.interface::cursor-theme": f"'{cursor_label}'",
        "org.cinnamon.background::mode": "'wallpaper'",
        "org.cinnamon.desktop.background.slideshow::slideshow-enabled": "false",
        "org.cinnamon.desktop.background.slideshow::image-source": "''",
        "org.gnome.desktop.background::picture-uri": f"'{wallpaper_uri}'",
        "org.gnome.desktop.background::picture-uri-dark": f"'{wallpaper_uri}'",
        "org.gnome.desktop.background::picture-options": "'zoom'",
        "org.cinnamon.desktop.background::picture-uri": f"'{wallpaper_uri}'",
        "org.cinnamon.desktop.background::picture-options": "'zoom'",
        "org.gnome.desktop.interface::gtk-theme": f"'{label}'",
        "org.gnome.desktop.interface::icon-theme": f"'{label}'",
        "org.gnome.desktop.interface::cursor-theme": f"'{cursor_label}'",
        "org.gnome.desktop.interface::color-scheme": f"'{color_scheme}'",
        "org.cinnamon.desktop.screensaver::font-time": "'Ubuntu Sans Bold 76'",
        "org.cinnamon.desktop.screensaver::font-date": "'Ubuntu Sans SemiBold 20'",
        "org.cinnamon.desktop.screensaver::floating-widgets": "false",
        "net.launchpad.plank::enabled-docks": "['dock1']",
        f"{PLANK_DOCK_SCHEMA}::alignment": "'center'",
        f"{PLANK_DOCK_SCHEMA}::items-alignment": "'center'",
        f"{PLANK_DOCK_SCHEMA}::position": "'bottom'",
        f"{PLANK_DOCK_SCHEMA}::offset": "0",
        f"{PLANK_DOCK_SCHEMA}::icon-size": "44",
        f"{PLANK_DOCK_SCHEMA}::zoom-enabled": "true",
        f"{PLANK_DOCK_SCHEMA}::zoom-percent": "145",
        f"{PLANK_DOCK_SCHEMA}::hide-mode": "'intelligent'",
        f"{PLANK_DOCK_SCHEMA}::hide-delay": "150",
        f"{PLANK_DOCK_SCHEMA}::unhide-delay": "0",
        f"{PLANK_DOCK_SCHEMA}::auto-pinning": "true",
        f"{PLANK_DOCK_SCHEMA}::pinned-only": "false",
        f"{PLANK_DOCK_SCHEMA}::show-dock-item": "false",
        f"{PLANK_DOCK_SCHEMA}::tooltips-enabled": "true",
        f"{PLANK_DOCK_SCHEMA}::theme": f"'BRUTALinux-Dock-{variant.capitalize()}'",
    }
    if original_applets:
        settings["org.cinnamon::enabled-applets"] = transform_enabled_applets(
            original_applets,
            include_quick_settings=include_applets,
        )
    if include_applets or original_extensions is not None:
        settings["org.cinnamon::enabled-extensions"] = transform_enabled_extensions(
            original_extensions,
            include_end_session=include_applets,
        )
    return settings


def backup_gsettings(
    backup_path: Path,
    home_dir: Path,
    gsettings_fn: Callable[[list[str]], tuple[int, str, str]],
) -> dict[str, str]:
    ensure_within_home(backup_path, home_dir)
    if backup_path.exists():
        payload = json.loads(backup_path.read_text(encoding="utf-8"))
        captured = dict(payload.get("settings", {}))
        created_at = payload.get("created_at") or datetime.now(timezone.utc).isoformat()
    else:
        captured = {}
        created_at = datetime.now(timezone.utc).isoformat()

    updated = not backup_path.exists()
    for schema, key in GSETTINGS_TARGETS:
        full_key = f"{schema}::{key}"
        if full_key in captured:
            continue
        rc, out, _err = gsettings_fn(["get", schema, key])
        if rc == 0 and out:
            captured[full_key] = out
            updated = True

    if updated:
        payload = {
            "version": 1,
            "created_at": created_at,
            "settings": captured,
        }
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return captured


def _register_wallpaper_folder(home_dir: Path) -> str | None:
    folder = str(ensure_within_home(home_dir / ".local" / "share" / "backgrounds" / "brutalinux" / "4k", home_dir))
    lst_path = ensure_within_home(home_dir / ".config" / "cinnamon" / "backgrounds" / "user-folders.lst", home_dir)
    existing = lst_path.read_text(encoding="utf-8").splitlines() if lst_path.exists() else []
    if folder in existing:
        return None
    lst_path.parent.mkdir(parents=True, exist_ok=True)
    updated = [*existing, folder]
    lst_path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    return folder


def _unregister_wallpaper_folder(home_dir: Path, folder: str | None) -> None:
    if not folder:
        return
    lst_path = ensure_within_home(home_dir / ".config" / "cinnamon" / "backgrounds" / "user-folders.lst", home_dir)
    if not lst_path.exists():
        return
    kept = [line for line in lst_path.read_text(encoding="utf-8").splitlines() if line != folder]
    lst_path.write_text(("\n".join(kept) + "\n") if kept else "", encoding="utf-8")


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


def _sync_plank_process(start: bool) -> None:
    if not shutil.which("plank"):
        return
    uid = str(os.getuid())
    subprocess.run(["pkill", "-u", uid, "-x", "plank"], capture_output=True, text=True)
    if start:
        subprocess.Popen(
            ["plank"],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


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
    rc, current_applets, _err = gsettings_fn(["get", "org.cinnamon", "enabled-applets"])
    rc_ext, current_extensions, _err_ext = gsettings_fn(["get", "org.cinnamon", "enabled-extensions"])
    target_settings = desired_gsettings(
        home,
        variant,
        wallpaper_style,
        original_applets=current_applets if rc == 0 and current_applets else None,
        original_extensions=current_extensions if rc_ext == 0 and current_extensions else None,
        include_applets=include_applets,
    )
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
    old_files: list[str] = []
    registered_folder: str | None = None
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        old_files = list(old.get("files", []))
        registered_folder = old.get("registered_wallpaper_folder")
        for d in old.get("created_dirs", []):
            seen_dirs.add(d)
            created_dirs.append(d)

    backed_up = backup_gsettings(backup_path, home, gsettings_fn)
    if "org.cinnamon::enabled-applets" in backed_up or "org.cinnamon::enabled-extensions" in backed_up:
        target_settings = desired_gsettings(
            home,
            variant,
            wallpaper_style,
            original_applets=backed_up.get("org.cinnamon::enabled-applets"),
            original_extensions=backed_up.get("org.cinnamon::enabled-extensions"),
            include_applets=include_applets,
        )

    installed_files: list[str] = []
    new_file_set: set[str] = set()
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
        dst_str = str(dst)
        installed_files.append(dst_str)
        new_file_set.add(dst_str)

    for prev_str in old_files:
        if prev_str not in new_file_set:
            prev_path = ensure_within_home(Path(prev_str), home)
            if prev_path.is_symlink() or prev_path.is_file():
                prev_path.unlink()
            cur = prev_path.parent
            while cur != home and cur.is_dir() and not any(cur.iterdir()):
                ensure_within_home(cur, home)
                cur.rmdir()
                cur = cur.parent

    newly_registered = _register_wallpaper_folder(home)
    if newly_registered:
        registered_folder = newly_registered

    manifest = {
        "version": 1,
        "installed_at": datetime.now(timezone.utc).isoformat(),
        "variant": variant,
        "wallpaper_style": wallpaper_style,
        "files": installed_files,
        "created_dirs": created_dirs,
        "registered_wallpaper_folder": registered_folder,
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

    if gsettings_fn is default_gsettings_runner:
        for mode in ("light", "dark"):
            icon_dir = ensure_within_home(
                home / ".local" / "share" / "icons" / f"BRUTALinux-{mode.capitalize()}",
                home,
            )
            if (icon_dir / "index.theme").exists():
                subprocess.run(
                    ["gtk-update-icon-cache", "-f", "-q", str(icon_dir)],
                    capture_output=True,
                    text=True,
                )
        subprocess.run(
            [
                "gdbus",
                "call",
                "--session",
                "--dest",
                "org.Cinnamon",
                "--object-path",
                "/org/Cinnamon",
                "--method",
                "org.Cinnamon.ReloadTheme",
            ],
            capture_output=True,
            text=True,
        )
        _sync_plank_process(start=True)
        if shutil.which("update-desktop-database"):
            apps_dir = ensure_within_home(home / ".local" / "share" / "applications", home)
            subprocess.run(["update-desktop-database", str(apps_dir)], capture_output=True, text=True)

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
    registered_folder = manifest.get("registered_wallpaper_folder")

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

    for mode in ("light", "dark"):
        cache_file = ensure_within_home(
            home / ".local" / "share" / "icons" / f"BRUTALinux-{mode.capitalize()}" / "icon-theme.cache",
            home,
        )
        if cache_file.is_file():
            cache_file.unlink()

    removed_dirs = 0
    for dpath in sorted(tracked_dirs, key=lambda p: len(p.parts), reverse=True):
        if dpath.is_dir() and not any(dpath.iterdir()):
            dpath.rmdir()
            removed_dirs += 1

    _unregister_wallpaper_folder(home, registered_folder)

    if gsettings_fn is default_gsettings_runner:
        _sync_plank_process(start=False)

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
