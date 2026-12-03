# Changelog

## v1.0.0 — Stable Release

- **macOS End-Session Shutdown Dialog (`extensions/brutal-end-session@brutalinux`)**: User-level Cinnamon extension replacing the Shutdown / Restart / Log Out prompt with a centered macOS-style alert card (power icon badge, headline, live countdown, `Sleep` / `Restart` / `Cancel` / `Shut Down` action layout, and busy-app inhibitor handling) styled for BRUTALinux Light & Dark.
- **Image Clipboard History (`applets/brutal-clipboard@brutalinux`)**: Optional in-memory image & screenshot history (latest 5 images, 10-minute automatic expiry, live thumbnail previews, click-to-copy, Clear Images, configurable via `settings-schema.json`).
- **About BRUTALinux (`scripts/brutalinux-about.py`, `assets/about.json`)**: Standalone GTK3 About & System Information window with creator attribution (`Mohamed Mydeen`), version display, and OS/hardware summary installed as a user desktop entry without altering `/etc/os-release`.
- **Dock & Theme Refinements**:
  - Removed Plank dock icon drop shadows (`IconShadowSize=0`) across Light and Dark dock themes.
  - Styled Cinnamon 6.6 `.dialog`, `.dialog-button`, `.dialog-list`, `.message-dialog-content`, and `.brutal-end-session-*` rules in `_cinnamon-base.scss`.
  - Added Cinnamon Spices Light/Dark package exporter (`scripts/export-spices-themes.py`).

## v0.1.0 — Initial Public Release Prep

- Shared Light & Dark Yellow + Black Neo-Brutalist design tokens (`tokens/tokens.json`) with WCAG contrast checks.
- Cinnamon 6.6.4 & Metacity Light/Dark themes (`themes/cinnamon/`, `themes/metacity-1/`).
- GTK 3 & GTK 4/libadwaita Light/Dark themes (`themes/gtk-3.0/`, `themes/gtk-4.0/`).
- Original Light & Dark SVG icon packs (`themes/icons/`, 71 icons/aliases per variant).
- Original Light & Dark multi-size XCursor themes (`themes/cursors/`) and 14 wallpapers with optimized 4K PNGs (`assets/wallpapers/`).
- Optional Cinnamon applets: `brutal-clipboard@brutalinux` and `brutal-quick-settings@brutalinux`.
- Safe user-level installer & uninstaller (`scripts/install.py`, `scripts/uninstall.py`) with `--dry-run`, backup/restore, and manifest tracking.
- Automated security, contrast, CSS, XML, icon cache, wallpaper, cursor, and isolated fake-HOME test suite (`scripts/security-check.py`).
