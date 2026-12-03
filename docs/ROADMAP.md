# BRUTALinux Roadmap

All 8 phases of the Linux Mint Cinnamon Yellow + Black Neo-Brutalist release are complete:

- **Phase 1–2 — Foundation & Tokens**: Repository layout, approved licenses (`MIT`, `CC-BY-4.0`, `CC0-1.0`), WCAG-verified Light & Dark design tokens (`tokens/tokens.json`). *(Done)*
- **Phase 3 — Cinnamon & Metacity Themes**: Light & Dark Cinnamon desktop themes and Metacity window borders (`themes/cinnamon/`, `themes/metacity-1/`). *(Done)*
- **Phase 4 — GTK 3 & GTK 4 Themes**: Light & Dark GTK 3 and GTK 4/libadwaita themes with Nemo/Mint compatibility (`themes/gtk-3.0/`, `themes/gtk-4.0/`). *(Done)*
- **Phase 5 — Icon Pack**: Original Light & Dark Neo-Brutalist SVG icon packs (`71` icons/aliases per variant, `themes/icons/`). *(Done)*
- **Phase 6 — Cursors & Wallpapers**: Light & Dark multi-size XCursor themes (`themes/cursors/`) and 14 original wallpapers with optimized 4K PNGs (`assets/wallpapers/`). *(Done)*
- **Phase 7 — Safe User-Level Installer & Uninstaller**: Home-only `install.py` & `uninstall.py` with `--dry-run`, `--apply`, `gsettings` backup/restore, and manifest tracking (`scripts/`). *(Done)*
- **Pre-Release UI/UX & Performance Pass**: Contrast fix (`fg.onDanger`), compressed CSS, zero-dither 4K PNGs, lazy applet rebuilds, and `40ms` slider throttling. *(Done)*
- **Phase 8 — Final Testing & Release Prep**: Isolated fake-HOME tests, full security/accessibility/compatibility/performance checks, README, install guide, screenshots checklist, and GitHub CI/release layout. *(Done)*
