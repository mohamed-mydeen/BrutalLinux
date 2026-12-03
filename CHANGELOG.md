# Changelog

## v0.1.0 — Initial Public Release Prep

- Shared Light & Dark Yellow + Black Neo-Brutalist design tokens (`tokens/tokens.json`) with WCAG contrast checks.
- Cinnamon 6.6.4 & Metacity Light/Dark themes (`themes/cinnamon/`, `themes/metacity-1/`).
- GTK 3 & GTK 4/libadwaita Light/Dark themes (`themes/gtk-3.0/`, `themes/gtk-4.0/`).
- Original Light & Dark SVG icon packs (`themes/icons/`, 71 icons/aliases per variant).
- Original Light & Dark multi-size XCursor themes (`themes/cursors/`) and 14 wallpapers with optimized 4K PNGs (`assets/wallpapers/`).
- Optional Cinnamon applets: `brutal-clipboard@brutalinux` and `brutal-quick-settings@brutalinux`.
- Safe user-level installer & uninstaller (`scripts/install.py`, `scripts/uninstall.py`) with `--dry-run`, backup/restore, and manifest tracking.
- Automated security, contrast, CSS, XML, icon cache, wallpaper, cursor, and isolated fake-HOME test suite (`scripts/security-check.py`).
