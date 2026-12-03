#!/usr/bin/env python3
"""Security audit gate for BRUTALinux code, scripts, and applets."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CODE_SUFFIXES = {".py", ".js", ".sh"}
SKIP_DIRS = {".git", "__pycache__", "LICENSES", "docs"}

# Forbidden patterns in executable source files (excluding security-check.py itself)
FORBIDDEN_PATTERNS = [
    (re.compile(r"\b(sudo|pkexec|doas)\b"), "Privilege escalation command"),
    (re.compile(r"\bshell\s*=\s*True\b"), "Unsafe subprocess shell=True"),
    (re.compile(r"\bos\.system\s*\("), "Unsafe os.system call"),
    (re.compile(r"\b(eval|exec)\s*\("), "Dynamic code execution"),
    (re.compile(r"spawnCommandLine\s*\("), "Unsafe shell string execution (use argv array)"),
    (re.compile(r"\b(urllib|requests|http\.client|Soup\.Session|XMLHttpRequest|fetch)\b"), "Network/telemetry API"),
    (re.compile(r"https?://"), "External URL in executable code"),
    (re.compile(r"\bchmod\s+777\b"), "Overly permissive file mode"),
]


def scan_source_files() -> list[str]:
    findings: list[str] = []
    self_path = Path(__file__).resolve()

    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.resolve() == self_path:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix not in CODE_SUFFIXES:
            continue

        lines = path.read_text(encoding="utf-8").splitlines()
        for lineno, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith(("#", "//")):
                continue
            sanitized = line.replace("http://www.w3.org/2000/svg", "")
            for pattern, reason in FORBIDDEN_PATTERNS:
                if pattern.search(sanitized):
                    rel = path.relative_to(ROOT)
                    findings.append(f"{rel}:{lineno}: {reason} -> {stripped}")
    return findings


def run_suite(cmd: list[str]) -> list[str]:
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        return [f"Command failed ({' '.join(cmd)}): {detail}"]
    return []


def main() -> int:
    errors = scan_source_files()
    errors.extend(run_suite(["python3", "scripts/sync-tokens.py"]))
    errors.extend(run_suite(["python3", "scripts/build-themes.py"]))
    errors.extend(run_suite(["python3", "scripts/build-icons.py"]))
    errors.extend(run_suite(["python3", "scripts/build-assets.py"]))
    errors.extend(
        run_suite(["cjs", "-I", "applets/brutal-clipboard@brutalinux", "tests/test_clipboard_applet.js"])
    )
    errors.extend(
        run_suite(["cjs", "-I", "applets/brutal-quick-settings@brutalinux", "tests/test_quick_settings_applet.js"])
    )
    errors.extend(
        run_suite(["cjs", "-I", "extensions/brutal-end-session@brutalinux", "tests/test_end_session_extension.js"])
    )
    errors.extend(run_suite(["python3", "tests/test_installer.py"]))

    clipboard_css = ROOT / "applets" / "brutal-clipboard@brutalinux" / "stylesheet.css"
    clipboard_text = clipboard_css.read_text(encoding="utf-8")
    if clipboard_text.count("{") != clipboard_text.count("}") or "#FFE600" not in clipboard_text:
        errors.append(f"Invalid applet stylesheet: {clipboard_css.relative_to(ROOT)}")

    qs_css = ROOT / "applets" / "brutal-quick-settings@brutalinux" / "stylesheet.css"
    qs_text = qs_css.read_text(encoding="utf-8")
    if qs_text.count("{") != qs_text.count("}") or "#FFE600" in qs_text:
        errors.append(f"Invalid macOS Control Center stylesheet: {qs_css.relative_to(ROOT)}")

    ext_css = ROOT / "extensions" / "brutal-end-session@brutalinux" / "stylesheet.css"
    ext_text = ext_css.read_text(encoding="utf-8")
    if ext_text.count("{") != ext_text.count("}") or ".brutal-end-session-dialog" not in ext_text:
        errors.append(f"Invalid end-session extension stylesheet: {ext_css.relative_to(ROOT)}")

    if errors:
        for err in errors:
            print(f"SECURITY/TEST FAIL: {err}", file=sys.stderr)
        return 1

    print("OK: security audit + token, theme, and applet tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
