const Applet = imports.ui.applet;
const GLib = imports.gi.GLib;
const PopupMenu = imports.ui.popupMenu;
const St = imports.gi.St;
const { ClipboardStore } = require('./clipboardStore');

const POLL_INTERVAL_MS = 1500;
const MAX_HISTORY_ITEMS = 20;

class BrutalClipboardApplet extends Applet.IconApplet {
    constructor(orientation, panel_height, instance_id) {
        super(orientation, panel_height, instance_id);

        this.set_applet_icon_symbolic_name("edit-paste-symbolic");
        this._store = new ClipboardStore(MAX_HISTORY_ITEMS);
        this._clipboard = St.Clipboard.get_default();
        this._lastSeen = null;
        this._pollId = 0;
        this._dirty = true;

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menuManager.addMenu(this.menu);

        this._buildStaticMenu();
        this._menuOpenId = this.menu.connect("open-state-changed", (_menu, isOpen) => {
            if (isOpen) {
                this._pollClipboard();
                if (this._dirty) {
                    this._rebuildHistorySection();
                }
            }
        });
        this._updateTooltip();
        this._startPolling();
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
        const count = this._store.getItems().length;
        this.set_applet_tooltip(`BRUTALinux Clipboard (${state}, ${count} items)`);
    }

    _markDirtyOrRebuild() {
        if (this.menu.isOpen) {
            this._rebuildHistorySection();
        } else {
            this._dirty = true;
        }
    }

    _startPolling() {
        if (this._pollId !== 0 || !this._store.isEnabled()) {
            return;
        }
        this._pollClipboard();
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

    _copyItem(text) {
        this._lastSeen = text;
        this._clipboard.set_text(St.ClipboardType.CLIPBOARD, text);
        if (this._store.add(text)) {
            this._updateTooltip();
            this._dirty = true;
        }
        this.menu.close();
    }

    _clearHistory() {
        this._store.clear();
        this._updateTooltip();
        this._markDirtyOrRebuild();
    }

    _rebuildHistorySection() {
        this._dirty = false;
        this._historySection.removeAll();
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
        this._stopPolling();
        this._store.clear();
    }
}

function main(metadata, orientation, panel_height, instance_id) {
    return new BrutalClipboardApplet(orientation, panel_height, instance_id);
}
