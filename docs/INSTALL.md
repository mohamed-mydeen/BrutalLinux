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

## 3. Optional Applets

Both optional applets (`brutal-clipboard@brutalinux`, `brutal-quick-settings@brutalinux`) are copied to `~/.local/share/cinnamon/applets/`. Enable them anytime in **System Settings → Applets**.

## 4. Uninstall & Restore

Preview removal:

```sh
python3 scripts/uninstall.py --dry-run
```

Restore your previous desktop settings and remove only BRUTALinux files:

```sh
python3 scripts/uninstall.py --apply
```
