const Applet = imports.ui.applet;
const Gdk = imports.gi.Gdk;
const GdkPixbuf = imports.gi.GdkPixbuf;
const GLib = imports.gi.GLib;
const Gtk = imports.gi.Gtk;
const PopupMenu = imports.ui.popupMenu;
const Settings = imports.ui.settings;
const St = imports.gi.St;
const { ClipboardStore, ImageHistoryStore } = require("./clipboardStore");

const POLL_INTERVAL_MS = 1500;
const MAX_HISTORY_ITEMS = 20;
const MAX_IMAGE_ITEMS = 5;
const IMAGE_TTL_MS = 10 * 60 * 1000;
const MAX_STORED_WIDTH = 1920;
const MAX_STORED_HEIGHT = 1080;
const THUMB_MAX_WIDTH = 56;
const THUMB_MAX_HEIGHT = 36;

function computePixbufSignature(pixbuf) {
    const w = pixbuf.get_width();
    const h = pixbuf.get_height();
    const ch = pixbuf.get_n_channels();
    const pixels = pixbuf.get_pixels();
    const len = pixels ? pixels.length : 0;
    if (!pixels || len === 0) {
        return `${w}x${h}x${ch}:0`;
    }
    const samples = [];
    const steps = 24;
    const stride = Math.max(1, Math.floor(len / steps));
    for (let i = 0; i < len && samples.length < steps; i += stride) {
        samples.push(pixels[i]);
    }
    return `${w}x${h}x${ch}:${len}:${samples.join(",")}`;
}

class BrutalClipboardApplet extends Applet.IconApplet {
    constructor(metadata, orientation, panel_height, instance_id) {
        super(orientation, panel_height, instance_id);

        this.set_applet_icon_symbolic_name("edit-paste-symbolic");
        this._store = new ClipboardStore(MAX_HISTORY_ITEMS);
        this._imageStore = new ImageHistoryStore(MAX_IMAGE_ITEMS, IMAGE_TTL_MS);
        this._clipboard = St.Clipboard.get_default();
        this._gtkClipboard = null;
        try {
            const display = Gdk.Display.get_default();
            this._gtkClipboard = display
                ? Gtk.Clipboard.get_default(display)
                : Gtk.Clipboard.get(Gdk.Atom.intern("CLIPBOARD", false));
        } catch (_err) {
            this._gtkClipboard = null;
        }
        this._lastSeen = null;
        this._lastImageSig = null;
        this._pollId = 0;
        this._expiryTimerId = 0;
        this._dirty = true;
        this._ownerChangeId = 0;

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menuManager.addMenu(this.menu);

        this.enableImageHistory = true;
        try {
            this.settings = new Settings.AppletSettings(this, metadata.uuid, instance_id);
            this.settings.bind("enableImageHistory", "enableImageHistory", this._onImageSettingChanged);
        } catch (_err) {
            this.settings = null;
        }
        this._imageStore.setEnabled(this.enableImageHistory);

        this._buildStaticMenu();
        this._menuOpenId = this.menu.connect("open-state-changed", (_menu, isOpen) => {
            if (isOpen) {
                this._imageStore.pruneExpired();
                this._pollClipboard();
                this._pollClipboardImage();
                this._rebuildHistorySection();
            }
        });

        if (this._gtkClipboard) {
            this._ownerChangeId = this._gtkClipboard.connect("owner-change", () => {
                this._pollClipboard();
                this._pollClipboardImage();
            });
        }

        this._updateTooltip();
        this._startPolling();
    }

    _onImageSettingChanged() {
        const enabled = Boolean(this.enableImageHistory);
        this._imageStore.setEnabled(enabled);
        if (this._imageToggleItem) {
            this._imageToggleItem.setToggleState(enabled);
        }
        if (enabled) {
            this._pollClipboardImage();
        }
        this._updateTooltip();
        this._markDirtyOrRebuild();
    }

    _buildStaticMenu() {
        const titleItem = new PopupMenu.PopupMenuItem("BRUTAL CLIPBOARD", {
            reactive: false,
            style_class: "brutal-clipboard-header",
        });
        this.menu.addMenuItem(titleItem);

        this._toggleItem = new PopupMenu.PopupSwitchMenuItem(
            "Enable Clipboard History",
            this._store.isEnabled()
        );
        this._toggleItem.connect("toggled", (_item, state) => {
            this._store.setEnabled(state);
            if (state) {
                this._startPolling();
            } else {
                this._stopPolling();
            }
            this._updateTooltip();
            this._markDirtyOrRebuild();
        });
        this.menu.addMenuItem(this._toggleItem);

        this._imageToggleItem = new PopupMenu.PopupSwitchMenuItem(
            "Capture Images (Latest 5 · 10m)",
            this._imageStore.isEnabled()
        );
        this._imageToggleItem.connect("toggled", (_item, state) => {
            this.enableImageHistory = Boolean(state);
            this._imageStore.setEnabled(this.enableImageHistory);
            if (this.enableImageHistory) {
                this._pollClipboardImage();
            }
            this._updateTooltip();
            this._markDirtyOrRebuild();
        });
        this.menu.addMenuItem(this._imageToggleItem);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._imageSection = new PopupMenu.PopupMenuSection();
        this.menu.addMenuItem(this._imageSection);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._historySection = new PopupMenu.PopupMenuSection();
        this.menu.addMenuItem(this._historySection);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._clearItem = new PopupMenu.PopupMenuItem("Clear History", {
            style_class: "brutal-clipboard-clear",
        });
        this._clearItem.connect("activate", () => this._clearHistory());
        this.menu.addMenuItem(this._clearItem);

        this._rebuildHistorySection();
    }

    _updateTooltip() {
        const state = this._store.isEnabled() ? "Active" : "Paused";
        const textCount = this._store.getItems().length;
        const imgCount = this._imageStore.getItems().length;
        this.set_applet_tooltip(
            `BRUTALinux Clipboard (${state}, ${textCount} text, ${imgCount} images)`
        );
    }

    _markDirtyOrRebuild() {
        if (this.menu.isOpen) {
            this._rebuildHistorySection();
        } else {
            this._dirty = true;
        }
    }

    _scheduleExpiryTimer() {
        if (this._expiryTimerId !== 0) {
            GLib.Source.remove(this._expiryTimerId);
            this._expiryTimerId = 0;
        }
        const delayMs = this._imageStore.getEarliestExpiryDelayMs();
        if (delayMs === null) {
            return;
        }
        this._expiryTimerId = GLib.timeout_add(GLib.PRIORITY_LOW, delayMs, () => {
            this._expiryTimerId = 0;
            if (this._imageStore.pruneExpired()) {
                this._updateTooltip();
                this._markDirtyOrRebuild();
            }
            this._scheduleExpiryTimer();
            return GLib.SOURCE_REMOVE;
        });
    }

    _startPolling() {
        if (this._pollId !== 0 || !this._store.isEnabled()) {
            return;
        }
        this._pollClipboard();
        this._pollClipboardImage();
        this._pollId = GLib.timeout_add(GLib.PRIORITY_LOW, POLL_INTERVAL_MS, () => {
            this._pollClipboard();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _stopPolling() {
        if (this._pollId !== 0) {
            GLib.Source.remove(this._pollId);
            this._pollId = 0;
        }
    }

    _pollClipboard() {
        if (!this._store.isEnabled()) {
            return;
        }
        this._clipboard.get_text(St.ClipboardType.CLIPBOARD, (_cb, text) => {
            if (typeof text !== "string" || text === this._lastSeen) {
                return;
            }
            this._lastSeen = text;
            if (this._store.add(text)) {
                this._updateTooltip();
                this._markDirtyOrRebuild();
            }
        });
    }

    _pollClipboardImage() {
        if (!this._store.isEnabled() || !this._imageStore.isEnabled() || !this._gtkClipboard) {
            return;
        }
        this._gtkClipboard.request_image((_cb2, pixbuf) => {
            try {
                if (!pixbuf) {
                    return;
                }
                const origW = pixbuf.get_width();
                const origH = pixbuf.get_height();
                const pixels = pixbuf.get_pixels();
                const byteLength = pixels ? pixels.length : (pixbuf.get_byte_length ? pixbuf.get_byte_length() : 0);
                if (!ImageHistoryStore.isWithinBounds(origW, origH, byteLength)) {
                    return;
                }

                const sig = computePixbufSignature(pixbuf);
                if (sig === this._lastImageSig) {
                    return;
                }

                let storedPixbuf = pixbuf;
                const storedDim = ImageHistoryStore.computeScaledDimensions(
                    origW,
                    origH,
                    MAX_STORED_WIDTH,
                    MAX_STORED_HEIGHT
                );
                if (storedDim.width !== origW || storedDim.height !== origH) {
                    storedPixbuf = pixbuf.scale_simple(
                        storedDim.width,
                        storedDim.height,
                        GdkPixbuf.InterpType.BILINEAR
                    );
                }

                const thumbDim = ImageHistoryStore.computeScaledDimensions(
                    origW,
                    origH,
                    THUMB_MAX_WIDTH,
                    THUMB_MAX_HEIGHT
                );
                const thumbPixbuf = storedPixbuf.scale_simple(
                    thumbDim.width,
                    thumbDim.height,
                    GdkPixbuf.InterpType.BILINEAR
                );

                this._lastImageSig = sig;
                const added = this._imageStore.add({
                    pixbuf: storedPixbuf,
                    thumbPixbuf,
                    width: origW,
                    height: origH,
                    byteLength,
                    signature: sig,
                });
                if (added) {
                    this._scheduleExpiryTimer();
                    this._updateTooltip();
                    this._markDirtyOrRebuild();
                }
            } catch (err) {
                global.logError(err);
            }
        });
    }

    _copyItem(text) {
        this._lastSeen = text;
        this._clipboard.set_text(St.ClipboardType.CLIPBOARD, text);
        if (this._store.add(text)) {
            this._updateTooltip();
            this._dirty = true;
        }
        this.menu.close();
    }

    _copyImageItem(entry) {
        if (!this._gtkClipboard || !entry || !entry.pixbuf) {
            return;
        }
        this._lastImageSig = entry.signature;
        this._gtkClipboard.set_image(entry.pixbuf);
        this.menu.close();
    }

    _clearImages() {
        this._imageStore.clear();
        this._lastImageSig = null;
        this._scheduleExpiryTimer();
        this._updateTooltip();
        this._markDirtyOrRebuild();
    }

    _clearHistory() {
        this._store.clear();
        this._imageStore.clear();
        this._lastSeen = null;
        this._lastImageSig = null;
        this._scheduleExpiryTimer();
        this._updateTooltip();
        this._markDirtyOrRebuild();
    }

    _createImageMenuItem(entry, nowMs) {
        const item = new PopupMenu.PopupBaseMenuItem({
            style_class: "brutal-clipboard-item",
        });

        const row = new St.BoxLayout({ style_class: "brutal-clipboard-image-row" });
        const thumbW = entry.thumbPixbuf ? entry.thumbPixbuf.get_width() : THUMB_MAX_WIDTH;
        const thumbH = entry.thumbPixbuf ? entry.thumbPixbuf.get_height() : THUMB_MAX_HEIGHT;
        const thumbArea = new St.DrawingArea({
            width: thumbW,
            height: thumbH,
            style_class: "brutal-clipboard-thumb",
        });
        thumbArea.connect("repaint", (area) => {
            if (!entry.thumbPixbuf) {
                return;
            }
            const cr = area.get_context();
            Gdk.cairo_set_source_pixbuf(cr, entry.thumbPixbuf, 0, 0);
            cr.paint();
            cr.$dispose();
        });

        const label = new St.Label({
            text: ImageHistoryStore.formatImageLabel(entry, nowMs),
        });
        row.add_child(thumbArea);
        row.add_child(label);
        item.addActor(row);
        item.connect("activate", () => this._copyImageItem(entry));
        return item;
    }

    _rebuildHistorySection() {
        this._dirty = false;
        this._imageSection.removeAll();
        this._historySection.removeAll();

        const nowMs = Date.now();
        const images = this._imageStore.getItems(nowMs);
        const imageTitle = new PopupMenu.PopupMenuItem("IMAGES (LATEST 5 · 10M)", {
            reactive: false,
            style_class: "brutal-clipboard-subheader",
        });
        this._imageSection.addMenuItem(imageTitle);

        if (!this._imageStore.isEnabled()) {
            this._imageSection.addMenuItem(
                new PopupMenu.PopupMenuItem("Image history disabled", {
                    reactive: false,
                    style_class: "brutal-clipboard-empty",
                })
            );
        } else if (images.length === 0) {
            this._imageSection.addMenuItem(
                new PopupMenu.PopupMenuItem("No copied images yet", {
                    reactive: false,
                    style_class: "brutal-clipboard-empty",
                })
            );
        } else {
            for (const entry of images) {
                this._imageSection.addMenuItem(this._createImageMenuItem(entry, nowMs));
            }
            const clearImagesItem = new PopupMenu.PopupMenuItem("Clear Images", {
                style_class: "brutal-clipboard-clear",
            });
            clearImagesItem.connect("activate", () => this._clearImages());
            this._imageSection.addMenuItem(clearImagesItem);
        }

        const items = this._store.getItems();
        if (items.length === 0) {
            const msg = this._store.isEnabled()
                ? "No copied text yet"
                : "Clipboard history paused";
            const emptyItem = new PopupMenu.PopupMenuItem(msg, {
                reactive: false,
                style_class: "brutal-clipboard-empty",
            });
            this._historySection.addMenuItem(emptyItem);
            return;
        }

        for (const text of items) {
            const label = ClipboardStore.formatPreview(text);
            const item = new PopupMenu.PopupMenuItem(label, {
                style_class: "brutal-clipboard-item",
            });
            item.connect("activate", () => this._copyItem(text));
            this._historySection.addMenuItem(item);
        }
    }

    on_applet_clicked() {
        this.menu.toggle();
    }

    on_applet_removed_from_panel() {
        if (this._menuOpenId) {
            this.menu.disconnect(this._menuOpenId);
            this._menuOpenId = 0;
        }
        if (this._ownerChangeId && this._gtkClipboard) {
            this._gtkClipboard.disconnect(this._ownerChangeId);
            this._ownerChangeId = 0;
        }
        if (this._expiryTimerId !== 0) {
            GLib.Source.remove(this._expiryTimerId);
            this._expiryTimerId = 0;
        }
        this._stopPolling();
        this._store.clear();
        this._imageStore.clear();
    }
}

function main(metadata, orientation, panel_height, instance_id) {
    return new BrutalClipboardApplet(metadata, orientation, panel_height, instance_id);
}
