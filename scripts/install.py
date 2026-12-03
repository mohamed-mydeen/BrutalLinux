#!/usr/bin/env python3
"""Safe user-level installer for BRUTALinux (defaults to --dry-run)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from installer_lib import WALLPAPER_STYLES, run_install


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview install without making changes (default).")
    mode.add_argument("--apply", action="store_true", help="Install into user home and apply desktop settings.")
    parser.add_argument("--variant", choices=("light", "dark"), default="dark", help="Theme variant to apply.")
    parser.add_argument("--wallpaper", choices=WALLPAPER_STYLES, default="blocks", help="Wallpaper style to apply.")
    parser.add_argument("--no-applets", action="store_true", help="Skip copying optional Cinnamon applets.")
    parser.add_argument("--home", type=Path, default=Path.home(), help="Target user home directory.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = run_install(
            home_dir=args.home,
            variant=args.variant,
            wallpaper_style=args.wallpaper,
            include_applets=not args.no_applets,
            apply=args.apply,
        )
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
