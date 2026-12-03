# Design Tokens

[tokens.json](./tokens.json) is the canonical source for shared **Light** and **Dark** Neo-Brutalist tokens.

- `css/brutal-tokens.css` — Combined primitives + `[data-theme="light"]`, `[data-theme="dark"]`, and `prefers-color-scheme: dark`.
- `css/brutal-light.css` / `css/brutal-dark.css` — Standalone CSS variable bundles.
- `gtk/brutal-light.css` / `gtk/brutal-dark.css` — GTK `@define-color` palettes for GTK 3 & GTK 4 themes.

Do not edit generated files in `css/` or `gtk/` directly; edit `tokens.json` and run `python3 scripts/sync-tokens.py --write`.
