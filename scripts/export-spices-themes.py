#!/usr/bin/env python3
"""Export compliant BRUTALinux-Light and BRUTALinux-Dark Cinnamon Spices theme packages."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from installer_lib import render_metatheme_index  # noqa: E402


def render_info_json(mode: str) -> str:
    label = f"BRUTALinux-{mode.capitalize()}"
    payload = {
        "uuid": label,
        "name": label,
        "author": "mohamed-mydeen",
        "description": f"Yellow + Black Neo-Brutalist {mode.capitalize()} theme for Cinnamon, Metacity, GTK 3, and GTK 4.",
        "license": "MIT",
        "cinnamon-version": ["6.0", "6.2", "6.4", "6.6"],
    }
    return json.dumps(payload, indent=4) + "\n"


def render_spices_readme(mode: str) -> str:
    label = f"BRUTALinux-{mode.capitalize()}"
    return (
        f"# {label}\n\n"
        f"A lightweight **Yellow + Black Neo-Brutalist** ({mode.capitalize()}) theme for Cinnamon.\n\n"
        "## Included\n\n"
        "- Cinnamon desktop shell theme (`cinnamon/`)\n"
        "- Metacity window borders (`metacity-1/`)\n"
        "- GTK 3 & GTK 4 application styles (`gtk-3.0/`, `gtk-4.0/`)\n\n"
        "## License\n\n"
        "MIT License (see `LICENSE`).\n"
    )


def generate_icon_png(dst: Path, mode: str) -> None:
    bg = (239, 236, 225) if mode == "light" else (18, 18, 18)
    border = (0, 0, 0) if mode == "light" else (255, 230, 0)
    img = Image.new("RGB", (128, 128), bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 117, 117], outline=border, width=6)
    draw.rectangle([24, 24, 103, 58], fill=(255, 230, 0), outline=(0, 0, 0), width=4)
    draw.rectangle([24, 70, 74, 103], fill=border)
    img.save(dst, "PNG")


def generate_screenshot_png(dst: Path, mode: str) -> None:
    canvas = (239, 236, 225) if mode == "light" else (18, 18, 18)
    surface = (255, 253, 245) if mode == "light" else (30, 30, 30)
    border = (0, 0, 0) if mode == "light" else (255, 230, 0)
    img = Image.new("RGB", (1280, 800), canvas)
    draw = ImageDraw.Draw(img)
    # Top panel
    draw.rectangle([0, 0, 1279, 36], fill=surface)
    draw.line([0, 36, 1279, 36], fill=border, width=3)
    # Neo-Brutalist window preview
    draw.rectangle([168, 128, 1128, 688], fill=(0, 0, 0) if mode == "light" else (255, 230, 0))
    draw.rectangle([160, 120, 1120, 680], fill=surface, outline=border, width=4)
    draw.rectangle([160, 120, 1120, 168], fill=(255, 230, 0), outline=border, width=4)
    img.save(dst, "PNG")


def copy_runtime_tree(src_root: Path, dst_root: Path) -> int:
    count = 0
    dst_root.mkdir(parents=True, exist_ok=True)
    for src_path in sorted(src_root.rglob("*")):
        if src_path.is_dir() or src_path.name == ".gitkeep" or src_path.name.endswith(".scss"):
            continue
        rel = src_path.relative_to(src_root)
        target = dst_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, target)
        count += 1
    return count


def validate_package(pkg_dir: Path, uuid: str) -> list[str]:
    errors: list[str] = []
    required = [
        pkg_dir / "info.json",
        pkg_dir / "icon.png",
        pkg_dir / "screenshot.png",
        pkg_dir / "README.md",
        pkg_dir / "LICENSE",
        pkg_dir / "files" / uuid / "index.theme",
        pkg_dir / "files" / uuid / "cinnamon" / "cinnamon.css",
        pkg_dir / "files" / uuid / "gtk-3.0" / "gtk.css",
        pkg_dir / "files" / uuid / "gtk-4.0" / "gtk.css",
        pkg_dir / "files" / uuid / "metacity-1" / "metacity-theme-3.xml",
    ]
    for req in required:
        if not req.is_file():
            errors.append(f"Missing required file: {req}")

    info_path = pkg_dir / "info.json"
    if info_path.is_file():
        info = json.loads(info_path.read_text(encoding="utf-8"))
        for key in ("uuid", "name", "author", "description", "license"):
            if not info.get(key):
                errors.append(f"{info_path}: missing key '{key}'")

    for path in pkg_dir.rglob("*"):
        if path.suffix in (".scss", ".zip", ".tar", ".gz"):
            errors.append(f"Forbidden file in Spices package: {path}")

    return errors


def export_spices(out_dir: Path) -> int:
    errors: list[str] = []
    for mode in ("light", "dark"):
        uuid = f"BRUTALinux-{mode.capitalize()}"
        pkg_dir = out_dir / uuid
        if pkg_dir.exists():
            shutil.rmtree(pkg_dir)
        files_root = pkg_dir / "files" / uuid
        files_root.mkdir(parents=True, exist_ok=True)

        (pkg_dir / "info.json").write_text(render_info_json(mode), encoding="utf-8")
        (pkg_dir / "README.md").write_text(render_spices_readme(mode), encoding="utf-8")
        shutil.copy2(ROOT / "LICENSE", pkg_dir / "LICENSE")
        generate_icon_png(pkg_dir / "icon.png", mode)
        generate_screenshot_png(pkg_dir / "screenshot.png", mode)

        (files_root / "index.theme").write_text(render_metatheme_index(mode), encoding="utf-8")
        copy_runtime_tree(ROOT / "themes" / "cinnamon" / mode, files_root / "cinnamon")
        copy_runtime_tree(ROOT / "themes" / "gtk-3.0" / mode, files_root / "gtk-3.0")
        copy_runtime_tree(ROOT / "themes" / "gtk-4.0" / mode, files_root / "gtk-4.0")
        copy_runtime_tree(ROOT / "themes" / "metacity-1" / mode, files_root / "metacity-1")

        errors.extend(validate_package(pkg_dir, uuid))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"OK: Exported and validated BRUTALinux-Light and BRUTALinux-Dark in {out_dir}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default=str(ROOT / "dist" / "cinnamon-spices-themes"),
        help="Staging output directory",
    )
    args = parser.parse_args()
    return export_spices(Path(args.out).resolve())


if __name__ == "__main__":
    raise SystemExit(main())
