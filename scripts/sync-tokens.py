#!/usr/bin/env python3
"""Sync and validate BRUTALinux shared Light/Dark Neo-Brutalist design tokens."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "tokens" / "tokens.json"
CSS_DIR = ROOT / "tokens" / "css"
GTK_DIR = ROOT / "tokens" / "gtk"


def camel_to_kebab(name: str) -> str:
    return re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name).lower()


def flatten_tokens(obj: dict, prefix: str = "") -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for key, val in obj.items():
        kebab = camel_to_kebab(key)
        full = f"{prefix}-{kebab}" if prefix else kebab
        if isinstance(val, dict):
            items.extend(flatten_tokens(val, full))
        else:
            items.append((full, str(val)))
    return items


def hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def relative_luminance(hex_color: str) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(c1: str, c2: str) -> float:
    l1 = relative_luminance(c1)
    l2 = relative_luminance(c2)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def render_css_vars(entries: list[tuple[str, str]], indent: str = "  ") -> str:
    return "\n".join(f"{indent}--brutal-{k}: {v};" for k, v in entries)


def build_outputs(data: dict) -> dict[Path, str]:
    primitives = flatten_tokens(data["primitives"])
    light_vars = flatten_tokens(data["themes"]["light"])
    dark_vars = flatten_tokens(data["themes"]["dark"])

    header = "/* Auto-generated from tokens/tokens.json — do not edit manually. */\n\n"

    combined_css = (
        header
        + ":root {\n"
        + render_css_vars(primitives)
        + "\n}\n\n"
        + ':root,\n[data-theme="light"] {\n'
        + render_css_vars(light_vars)
        + "\n}\n\n"
        + "@media (prefers-color-scheme: dark) {\n"
        + '  :root:not([data-theme="light"]) {\n'
        + render_css_vars(dark_vars, indent="    ")
        + "\n  }\n}\n\n"
        + '[data-theme="dark"] {\n'
        + render_css_vars(dark_vars)
        + "\n}\n"
    )

    light_css = (
        header
        + ":root {\n"
        + render_css_vars(primitives)
        + "\n\n"
        + render_css_vars(light_vars)
        + "\n}\n"
    )

    dark_css = (
        header
        + ":root {\n"
        + render_css_vars(primitives)
        + "\n\n"
        + render_css_vars(dark_vars)
        + "\n}\n"
    )

    def render_gtk(theme_vars: list[tuple[str, str]]) -> str:
        lines = [
            f"@define-color brutal_{k.replace('-', '_')} {v};"
            for k, v in theme_vars
            if v.startswith("#")
        ]
        return header + "\n".join(lines) + "\n"

    return {
        CSS_DIR / "brutal-tokens.css": combined_css,
        CSS_DIR / "brutal-light.css": light_css,
        CSS_DIR / "brutal-dark.css": dark_css,
        GTK_DIR / "brutal-light.css": render_gtk(light_vars),
        GTK_DIR / "brutal-dark.css": render_gtk(dark_vars),
    }


def validate_contrast(data: dict) -> list[str]:
    errors: list[str] = []
    for mode in ("light", "dark"):
        t = data["themes"][mode]
        checks = [
            ("fg.primary on bg.canvas", t["fg"]["primary"], t["bg"]["canvas"], 7.0),
            ("fg.primary on bg.surface", t["fg"]["primary"], t["bg"]["surface"], 7.0),
            ("fg.secondary on bg.surface", t["fg"]["secondary"], t["bg"]["surface"], 4.5),
            ("fg.onAccent on bg.accent", t["fg"]["onAccent"], t["bg"]["accent"], 7.0),
            ("fg.onInverse on bg.inverse", t["fg"]["onInverse"], t["bg"]["inverse"], 7.0),
            ("fg.onDanger on status.danger", t["fg"]["onDanger"], t["status"]["danger"], 4.5),
            ("status.danger on bg.surface", t["status"]["danger"], t["bg"]["surface"], 4.5),
            ("status.success on bg.surface", t["status"]["success"], t["bg"]["surface"], 4.5),
            ("status.info on bg.surface", t["status"]["info"], t["bg"]["surface"], 4.5),
            ("status.warning on bg.surface", t["status"]["warning"], t["bg"]["surface"], 4.5),
        ]
        for label, fg, bg, minimum in checks:
            ratio = contrast_ratio(fg, bg)
            if ratio < minimum:
                errors.append(
                    f"[{mode}] {label}: {fg} on {bg} contrast {ratio:.2f}:1 < {minimum:.1f}:1"
                )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write generated CSS and GTK token files.",
    )
    args = parser.parse_args()

    data = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    errors = validate_contrast(data)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    outputs = build_outputs(data)
    if args.write:
        for path, content in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            print(f"Wrote {path.relative_to(ROOT)}")
        return 0

    stale = [
        path for path, content in outputs.items()
        if not path.exists() or path.read_text(encoding="utf-8") != content
    ]
    if stale:
        for path in stale:
            print(f"STALE: {path.relative_to(ROOT)}", file=sys.stderr)
        return 1

    print("OK: tokens verified (WCAG contrast + generated files in sync).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
