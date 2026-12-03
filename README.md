# BRUTALinux

A lightweight **Yellow + Black Neo-Brutalist** theme suite and optional Cinnamon utilities for **Linux Mint (Cinnamon 6.6.4)** with matching **Light** and **Dark** modes.

## Included Components

- **Design Tokens**: Single source of truth ([tokens/tokens.json](./tokens/tokens.json)) with WCAG contrast checks.
- **Desktop, Window & Lock-Screen Themes**: Cinnamon, Metacity, GTK 3 (including Liquid Glass `.csstage` lock-screen styling), and GTK 4/libadwaita Light & Dark themes (`themes/`).
- **macOS-Inspired Dock, Top Bar & Power Dialog**: Translucent frosted-glass Plank dock themes (`themes/plank/`), centered top-bar clock layout, and `brutal-end-session@brutalinux` macOS-style shutdown/restart/logout dialog (`extensions/`).
- **Icons & Cursors**: Original Light & Dark SVG icon packs (`themes/icons/`) and multi-size XCursor themes (`themes/cursors/`).
- **Wallpapers**: 14 original Light & Dark SVG wallpapers + optimized 4K PNGs (`assets/wallpapers/`).
- **Cinnamon Applets & About**: `brutal-quick-settings@brutalinux` (independent panel status strip for Battery, DND, Bluetooth, Wi-Fi, Volume, plus macOS Control Center with 6 accent presets), `brutal-clipboard@brutalinux` (local memory-only text & optional image history), and About BRUTALinux (`scripts/brutalinux-about.py`).
- **User-Level Installer**: Safe home-only install & uninstall with backup/restore (`scripts/install.py`, `scripts/uninstall.py`).

## Quick Start

Preview before changing anything:

```sh
python3 scripts/install.py --dry-run --variant dark --wallpaper blocks
```

Install into `~/.themes` and `~/.local/share/`, backing up previous settings:

```sh
python3 scripts/install.py --apply --variant dark --wallpaper blocks
```

Restore previous settings and remove BRUTALinux files:

```sh
python3 scripts/uninstall.py --apply
```

See [docs/INSTALL.md](./docs/INSTALL.md), [docs/ROADMAP.md](./docs/ROADMAP.md), [docs/DESIGN_SYSTEM.md](./docs/DESIGN_SYSTEM.md), [docs/SECURITY.md](./docs/SECURITY.md), [docs/SCREENSHOTS.md](./docs/SCREENSHOTS.md), and [docs/RELEASE.md](./docs/RELEASE.md).

## Build & Verify

```sh
python3 scripts/security-check.py
```

## Licensing

- **Original code, scripts, themes CSS/XML, applets, tests**: `MIT` ([LICENSE](./LICENSE))
- **Human-created visual assets**: `CC BY 4.0` ([LICENSES/CC-BY-4.0.txt](./LICENSES/CC-BY-4.0.txt))
- **Purely AI-generated or algorithmic visual assets**: `CC0 1.0` ([LICENSES/CC0-1.0.txt](./LICENSES/CC0-1.0.txt))
- **Third-party assets**: Original licenses preserved ([LICENSES/THIRD_PARTY.md](./LICENSES/THIRD_PARTY.md))
