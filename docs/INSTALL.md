# BRUTALinux Installation Guide

BRUTALinux installs **only inside your home directory** (`~/.themes`, `~/.local/share/`) and never uses `sudo`.

## 0. Clone Repository

```sh
git clone https://github.com/mohamed-mydeen/BrutalLinux.git
cd BrutalLinux
```

## 1. Preview First (Dry Run)

```sh
python3 scripts/install.py --dry-run --variant dark --wallpaper blocks
```

## 2. Install & Apply

Choose `--variant dark` or `--variant light`, and any wallpaper (`blocks`, `grid`, `stripes`, `monolith`, `bauhaus`, `split`, `matrix`):

```sh
python3 scripts/install.py --apply --variant dark --wallpaper blocks
```

Your previous Cinnamon, GTK, icon, cursor, and wallpaper settings are saved to `~/.local/state/brutalinux/backup.json`.

## 3. Dock & Applets

- **Bottom Dock (Plank):** `install.py` configures `plank` (`BRUTALinux-Dock-Light` / `BRUTALinux-Dock-Dark`) with centered icons, hover zoom, and intelligent auto-hide.
- **Control Center (`brutal-quick-settings@brutalinux`):** Enabled on the top panel (replacing standalone Wi-Fi/Sound icons while keeping underlying services running). Right-click → **Configure** to switch accent presets (`Sea Blue`, `Lavender`, `Mint Green`, `Rose Pink`, `Amber`, `Graphite`).
- **Clipboard (`brutal-clipboard@brutalinux`):** Installed to `~/.local/share/cinnamon/applets/` and can be enabled anytime in **System Settings → Applets**.

## 4. Uninstall & Restore

Preview removal:

```sh
python3 scripts/uninstall.py --dry-run
```

Restore your previous desktop settings and remove only BRUTALinux files:

```sh
python3 scripts/uninstall.py --apply
```
