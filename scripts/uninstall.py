#!/usr/bin/env python3
"""Safe user-level uninstaller for BRUTALinux (defaults to --dry-run)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from installer_lib import run_uninstall


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview uninstall without making changes (default).")
    mode.add_argument("--apply", action="store_true", help="Restore backed-up settings and remove tracked files.")
    parser.add_argument("--home", type=Path, default=Path.home(), help="Target user home directory.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = run_uninstall(home_dir=args.home, apply=args.apply)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
