const Applet = imports.ui.applet;
const Clutter = imports.gi.Clutter;
const Gio = imports.gi.Gio;
const GLib = imports.gi.GLib;
const Gtk = imports.gi.Gtk;
const Interfaces = imports.misc.interfaces;
const PopupMenu = imports.ui.popupMenu;
const Settings = imports.ui.settings;
const St = imports.gi.St;
const Tooltips = imports.ui.tooltips;
const Util = imports.misc.util;
const { QuickSettingsHelper } = require("./quickSettingsHelper");

const BRIGHTNESS_BUS_NAME = "org.cinnamon.SettingsDaemon.Power.Screen";
const KBD_BACKLIGHT_DEST = "org.freedesktop.UPower";
const KBD_BACKLIGHT_PATH = "/org/freedesktop/UPower/KbdBacklight";
const KBD_BACKLIGHT_IFACE = "org.freedesktop.UPower.KbdBacklight";
const NOTIF_SCHEMA = "org.cinnamon.desktop.notifications";
const UPOWER_BUS_NAME = "org.freedesktop.UPower";
const UPOWER_DISPLAY_PATH = "/org/freedesktop/UPower/devices/DisplayDevice";
const UPOWER_DEVICE_IFACE = "org.freedesktop.UPower.Device";
const NM_BUS_NAME = "org.freedesktop.NetworkManager";
const NM_OBJECT_PATH = "/org/freedesktop/NetworkManager";
const BLUEZ_BUS_NAME = "org.bluez";
const MIN_BRIGHTNESS_PERCENT = 5;
const SLIDER_THROTTLE_MS = 40;
const STATUS_POLL_SECONDS = 15;

function drawRoundedRect(cr, x, y, w, h, r) {
    const radius = Math.max(0, Math.min(r, w / 2, h / 2));
    cr.newSubPath();
    cr.arc(x + w - radius, y + radius, radius, -Math.PI / 2, 0);
    cr.arc(x + w - radius, y + h - radius, radius, 0, Math.PI / 2);
    cr.arc(x + radius, y + h - radius, radius, Math.PI / 2, Math.PI);
    cr.arc(x + radius, y + radius, radius, Math.PI, (3 * Math.PI) / 2);
    cr.closePath();
}

class MacOsPillSlider {
    constructor(iconName, onChange, onDragEnd, onDragBegin = null) {
        this._value = 0.5;
        this._dragging = false;
        this._stageCaptureId = 0;
        this._onChange = onChange;
        this._onDragEnd = onDragEnd;
        this._onDragBegin = onDragBegin;

        this.actor = new St.Widget({
            layout_manager: new Clutter.BinLayout(),
            reactive: true,
            can_focus: true,
            x_expand: true,
            style_class: "macos-cc-slider-wrap",
        });

        this._area = new St.DrawingArea({
            style_class: "macos-cc-slider-area",
            x_expand: true,
            y_expand: true,
        });
        this._area.connect("repaint", this._repaint.bind(this));
        this.actor.add_child(this._area);

        const icon = new St.Icon({
            icon_name: iconName,
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 12,
            x_align: Clutter.ActorAlign.START,
            y_align: Clutter.ActorAlign.CENTER,
            style_class: "macos-cc-slider-icon",
        });
        this.actor.add_child(icon);

        this.actor.connect("button-press-event", (_actor, event) => {
            if (event.get_button() !== 1) {
                return Clutter.EVENT_PROPAGATE;
            }
            this._startDrag(event);
            return Clutter.EVENT_STOP;
        });

        this.actor.connect("scroll-event", (_actor, event) => {
            const dir = event.get_scroll_direction();
            let delta = 0;
            if (dir === Clutter.ScrollDirection.UP || dir === Clutter.ScrollDirection.RIGHT) {
                delta = 0.05;
            } else if (dir === Clutter.ScrollDirection.DOWN || dir === Clutter.ScrollDirection.LEFT) {
                delta = -0.05;
            }
            if (delta !== 0) {
                this.setValue(this._value + delta);
                this._onChange(this._value, false);
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
    }

    setValue(val) {
        const clamped = Math.max(0, Math.min(1, Number(val) || 0));
        if (Math.abs(clamped - this._value) < 0.002) {
            return;
        }
        this._value = clamped;
        this._area.queue_repaint();
    }

    _updateFromEvent(event) {
        const [stageX] = event.get_coords();
        const [actorX] = this.actor.get_transformed_position();
        const [width] = this.actor.get_transformed_size();
        if (width <= 0) {
            return;
        }
        const height = this.actor.get_transformed_size()[1] || 24;
        const pad = height / 2;
        const usable = Math.max(1, width - height);
        const fraction = Math.max(0, Math.min(1, (stageX - actorX - pad) / usable));
        this.setValue(fraction);
        this._onChange(this._value, true);
    }

    _startDrag(event) {
        this._dragging = true;
        if (this._onDragBegin) {
            this._onDragBegin();
        }
        this._updateFromEvent(event);
        const stage = global.stage;
        if (!stage || this._stageCaptureId !== 0) {
            return;
        }
        this._stageCaptureId = stage.connect("captured-event", (_stage, ev) => {
            if (!this._dragging) {
                return Clutter.EVENT_PROPAGATE;
            }
            const t = ev.type();
            if (t === Clutter.EventType.MOTION) {
                if ((ev.get_state() & Clutter.ModifierType.BUTTON1_MASK) === 0) {
                    this._endDrag();
                    return Clutter.EVENT_PROPAGATE;
                }
                this._updateFromEvent(ev);
                return Clutter.EVENT_STOP;
            }
            if (t === Clutter.EventType.BUTTON_RELEASE) {
                this._endDrag();
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
    }

    _endDrag() {
        this._dragging = false;
        if (this._stageCaptureId !== 0 && global.stage) {
            global.stage.disconnect(this._stageCaptureId);
            this._stageCaptureId = 0;
        }
        if (this._onDragEnd) {
            this._onDragEnd();
        }
    }

    destroy() {
        this._endDrag();
    }

    _repaint(area) {
        const [width, height] = area.get_surface_size();
        if (width <= 0 || height <= 0) {
            return;
        }
        const cr = area.get_context();
        const r = height / 2;
        const knobR = Math.max(4, (height - 2) / 2);
        const travel = Math.max(0, width - height);
        const cx = r + this._value * travel;
        const fillW = Math.min(width, Math.max(height, cx + r));

        // Translucent recessed pill trough
        drawRoundedRect(cr, 0.5, 0.5, width - 1, height - 1, r);
        cr.setSourceRGBA(0, 0, 0, 0.14);
        cr.fillPreserve();
        cr.setSourceRGBA(0, 0, 0, 0.10);
        cr.setLineWidth(1);
        cr.stroke();

        // Crisp white fill capsule up to the circular thumb
        drawRoundedRect(cr, 0.5, 0.5, fillW - 1, height - 1, r);
        cr.setSourceRGBA(1, 1, 1, 0.96);
        cr.fill();

        // Circular thumb shadow halo + solid white knob
        cr.newSubPath();
        cr.arc(cx - 0.5, height / 2, knobR, 0, 2 * Math.PI);
        cr.setSourceRGBA(0, 0, 0, 0.14);
        cr.setLineWidth(1.5);
        cr.stroke();

        cr.newSubPath();
        cr.arc(cx, height / 2, knobR - 0.5, 0, 2 * Math.PI);
        cr.setSourceRGBA(1, 1, 1, 1);
        cr.fill();

        cr.$dispose();
    }
}

class BrutalQuickSettingsApplet extends Applet.Applet {
    constructor(metadata, orientation, panel_height, instance_id) {
        super(orientation, panel_height, instance_id);

        this._metadata = metadata;
        this._registerCustomIconPath();
        this.set_applet_tooltip("");

        this._brightnessProxy = null;
        this._brightnessChangedId = 0;
        this._kbdMax = 0;
        this._kbdLevel = 0;
        this._kbdSupported = false;

        this._wifiEnabled = false;
        this._wifiSsid = null;
        this._bluetoothEnabled = false;
        this._bluetoothSupported = true;
        this._volumePercent = 100;
        this._muted = false;
        this._dndEnabled = false;
        this._batteryVisual = QuickSettingsHelper.selectBatteryVisual(0, 0, false);

        this._mprisBusName = null;
        this._hasWarpinator = Boolean(GLib.find_program_in_path("warpinator"));

        this._seekingVolume = false;
        this._seekingBrightness = false;
        this._brightnessLockUntil = 0;
        this._pendingVolume = null;
        this._pendingBrightness = null;
        this._volumeTimerId = 0;
        this._brightnessTimerId = 0;
        this._refreshIdleId = 0;
        this._stripTimerId = 0;
        this._upowerChangedId = 0;
        this._nmChangedId = 0;
        this._bluezChangedId = 0;
        this._cache = {};

        this._notifSettings = null;
        this._notifChangedId = 0;
        try {
            this._notifSettings = new Gio.Settings({ schema_id: NOTIF_SCHEMA });
        } catch (_err) {
            this._notifSettings = null;
        }

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menu.setCustomStyleClass("macos-cc-menu");
        this.menuManager.addMenu(this.menu);

        this.accentPreset = "sea-blue";
        this.settings = new Settings.AppletSettings(this, metadata.uuid, instance_id);
        this.settings.bind("accentPreset", "accentPreset", this._applyAccentPreset);
        this._applyAccentPreset();

        this._buildPanelStrip();
        this._buildMenu();
        this._initBrightnessProxy();
        this._initKbdBacklightProbe();
        this._initNotifWatcher();
        this._initStatusSignals();
        this._refreshStatusStrip();

        this._menuOpenId = this.menu.connect("open-state-changed", (_menu, isOpen) => {
            if (!isOpen) {
                if (this._brightnessSlider) {
                    this._brightnessSlider._endDrag();
                }
                if (this._volumeSlider) {
                    this._volumeSlider._endDrag();
                }
                return;
            }
            if (this._refreshIdleId === 0) {
                this._refreshIdleId = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
                    this._refreshIdleId = 0;
                    this._refreshAll();
                    return GLib.SOURCE_REMOVE;
                });
            }
        });
    }

    _makeStripButton(child, tooltipText, onClick, extraClass = "") {
        const btn = new St.Button({
            style_class: extraClass ? `brutal-status-btn ${extraClass}` : "brutal-status-btn",
            reactive: true,
            track_hover: true,
            can_focus: true,
            button_mask: St.ButtonMask.ONE,
            y_align: Clutter.ActorAlign.CENTER,
        });
        btn.set_child(child);
        btn._tooltip = new Tooltips.Tooltip(btn, tooltipText);
        btn.connect_after("button-press-event", (_actor, event) => {
            if (event.get_button() === 1 && this._draggable.inhibit) {
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
        btn.connect("clicked", () => {
            onClick();
        });
        return btn;
    }

    _launchSettingsPanel(argv) {
        if (this.menu.isOpen) {
            this.menu.close();
        }
        Util.spawn(argv);
    }

    _buildPanelStrip() {
        this._statusStrip = new St.BoxLayout({
            style_class: "brutal-status-strip",
            y_align: Clutter.ActorAlign.CENTER,
        });

        this._panelBatteryLabel = new St.Label({
            style_class: "brutal-status-battery-label",
            text: "",
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelBatteryIcon = new St.Icon({
            style_class: "brutal-status-icon brutal-status-battery-icon",
            icon_name: "battery-good-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 16,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelBatteryBox = new St.BoxLayout({
            style_class: "brutal-status-battery",
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelBatteryBox.add_child(this._panelBatteryLabel);
        this._panelBatteryBox.add_child(this._panelBatteryIcon);
        this._panelBatteryBtn = this._makeStripButton(
            this._panelBatteryBox,
            "Battery",
            () => this._launchSettingsPanel(QuickSettingsHelper.buildPowerSettingsArgs()),
            "brutal-status-btn-battery"
        );
        this._panelBatteryBtn.hide();

        this._panelDndIcon = new St.Icon({
            style_class: "brutal-status-icon brutal-status-dnd-icon brutal-status-icon-muted",
            icon_name: "weather-clear-night-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 14,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelDndBtn = this._makeStripButton(
            this._panelDndIcon,
            "Do Not Disturb",
            () => {
                if (!this._notifSettings) {
                    return;
                }
                const currentDisplay = this._notifSettings.get_boolean("display-notifications");
                this._notifSettings.set_boolean("display-notifications", !currentDisplay);
                this._refreshDnd();
            },
            "brutal-status-btn-dnd"
        );

        this._panelBtIcon = new St.Icon({
            style_class: "brutal-status-icon brutal-status-bt-icon",
            icon_name: "bluetooth-active-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 15,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelBtBtn = this._makeStripButton(
            this._panelBtIcon,
            "Bluetooth",
            () => this._launchSettingsPanel(QuickSettingsHelper.buildBluetoothSettingsArgs()),
            "brutal-status-btn-bt"
        );

        this._panelWifiIcon = new St.Icon({
            style_class: "brutal-status-icon brutal-status-wifi-icon",
            icon_name: "network-wireless-signal-excellent-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 15,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelWifiBtn = this._makeStripButton(
            this._panelWifiIcon,
            "Wi-Fi",
            () => this._launchSettingsPanel(QuickSettingsHelper.buildWifiSettingsArgs()),
            "brutal-status-btn-wifi"
        );

        this._panelVolumeIcon = new St.Icon({
            style_class: "brutal-status-icon brutal-status-volume-icon",
            icon_name: "audio-volume-high-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 15,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelVolumeBtn = this._makeStripButton(
            this._panelVolumeIcon,
            "Sound",
            () => this._launchSettingsPanel(QuickSettingsHelper.buildSoundSettingsArgs()),
            "brutal-status-btn-volume"
        );

        this._panelCcIcon = new St.Icon({
            style_class: "brutal-status-icon brutal-status-cc-icon",
            icon_name: "control-center-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 15,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._panelCcBtn = this._makeStripButton(
            this._panelCcIcon,
            "Control Center",
            () => {
                this.menu.toggle();
            },
            "brutal-status-btn-cc"
        );

        this._statusStrip.add_child(this._panelBatteryBtn);
        this._statusStrip.add_child(this._panelDndBtn);
        this._statusStrip.add_child(this._panelBtBtn);
        this._statusStrip.add_child(this._panelWifiBtn);
        this._statusStrip.add_child(this._panelVolumeBtn);
        this._statusStrip.add_child(this._panelCcBtn);

        this.actor.add_style_class_name("brutal-status-applet");
        this.actor.add_child(this._statusStrip);
    }

    _applyAccentPreset() {
        const preset = QuickSettingsHelper.normalizeAccentPreset(this.accentPreset);
        const allPresets = ["sea-blue", "lavender", "mint-green", "rose-pink", "amber", "graphite"];
        for (const p of allPresets) {
            this.menu.actor.remove_style_class_name(`macos-cc-palette-${p}`);
        }
        this.menu.actor.add_style_class_name(`macos-cc-palette-${preset}`);
    }

    _registerCustomIconPath() {
        try {
            const iconDir = `${this._metadata.path}/icons`;
            if (GLib.file_test(iconDir, GLib.FileTest.IS_DIR)) {
                Gtk.IconTheme.get_default().append_search_path(iconDir);
            }
        } catch (_err) {
            // Fall back silently to system symbolic icon
        }
    }

    _makeCircleBadge(iconName, extraClass = "macos-cc-circle") {
        const icon = new St.Icon({
            icon_name: iconName,
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 14,
        });
        const badge = new St.Bin({
            style_class: `macos-cc-circle ${extraClass}`,
            x_align: St.Align.MIDDLE,
            y_align: St.Align.MIDDLE,
        });
        badge.set_child(icon);
        return { badge, icon };
    }

    _makeConnectivityRow(iconName, titleText, subtitleText, onPrimary, onSecondary) {
        const { badge, icon } = this._makeCircleBadge(iconName);
        const title = new St.Label({ text: titleText, style_class: "macos-cc-title" });
        const subtitle = new St.Label({ text: subtitleText, style_class: "macos-cc-subtitle" });

        const labelsBox = new St.BoxLayout({ vertical: true, style_class: "macos-cc-conn-labels" });
        labelsBox.add_child(title);
        labelsBox.add_child(subtitle);

        const rowBox = new St.BoxLayout({ style_class: "macos-cc-conn-row" });
        rowBox.add_child(badge);
        rowBox.add_child(labelsBox);

        const btn = new St.Button({
            style_class: "macos-cc-conn-btn",
            x_align: St.Align.START,
            x_fill: true,
        });
        btn.set_child(rowBox);
        btn.connect("clicked", () => {
            onPrimary();
        });
        if (onSecondary) {
            btn.connect("button-press-event", (_actor, ev) => {
                if (ev.get_button() === 3) {
                    onSecondary();
                    return Clutter.EVENT_STOP;
                }
                return Clutter.EVENT_PROPAGATE;
            });
        }
        return { btn, badge, icon, subtitle };
    }

    _buildMenu() {
        const root = new St.BoxLayout({ vertical: true, style_class: "macos-cc-root" });

        // Top row: Left Connectivity card + Right DND & Screen/Kbd grid
        const topRow = new St.BoxLayout({ style_class: "macos-cc-top-row" });

        const connCard = new St.BoxLayout({
            vertical: true,
            x_expand: true,
            style_class: "macos-cc-card macos-cc-connectivity-card",
        });

        this._wifiRow = this._makeConnectivityRow(
            "network-wireless-symbolic",
            "Wi-Fi",
            "Checking…",
            () => {
                const nextState = !this._wifiEnabled;
                this._runArgs(QuickSettingsHelper.buildWifiSetArgs(nextState), () => {
                    this._refreshWifi();
                });
            },
            () => {
                Util.spawn(QuickSettingsHelper.buildWifiSettingsArgs());
                this.menu.close();
            }
        );
        connCard.add_child(this._wifiRow.btn);

        this._btRow = this._makeConnectivityRow(
            "bluetooth-active-symbolic",
            "Bluetooth",
            "Checking…",
            () => {
                if (!this._bluetoothSupported) {
                    return;
                }
                const nextState = !this._bluetoothEnabled;
                this._runArgs(QuickSettingsHelper.buildBluetoothPowerArgs(nextState), () => {
                    this._refreshBluetooth();
                });
            },
            () => {
                Util.spawn(QuickSettingsHelper.buildBluetoothSettingsArgs());
                this.menu.close();
            }
        );
        connCard.add_child(this._btRow.btn);

        if (this._hasWarpinator) {
            this._warpRow = this._makeConnectivityRow(
                "emblem-shared-symbolic",
                "Local Share",
                "Ready",
                () => {
                    Util.spawn(QuickSettingsHelper.buildWarpinatorLaunchArgs());
                    this.menu.close();
                },
                null
            );
            connCard.add_child(this._warpRow.btn);
        } else {
            this._warpRow = null;
        }

        topRow.add_child(connCard);

        const rightCol = new St.BoxLayout({
            vertical: true,
            x_expand: true,
            style_class: "macos-cc-right-col",
        });

        // Do Not Disturb card
        const dndBadgeObj = this._makeCircleBadge("weather-clear-night-symbolic", "macos-cc-circle-dnd");
        this._dndBadge = dndBadgeObj.badge;
        const dndBadgeWrap = new St.Bin({
            x_align: St.Align.MIDDLE,
            y_align: St.Align.MIDDLE,
        });
        dndBadgeWrap.set_child(this._dndBadge);
        const dndLabel = new St.Label({
            text: "Do Not\nDisturb",
            style_class: "macos-cc-title",
            y_align: Clutter.ActorAlign.CENTER,
        });
        const dndRow = new St.BoxLayout({ style_class: "macos-cc-dnd-row" });
        dndRow.add_child(dndBadgeWrap);
        dndRow.add_child(dndLabel);

        this._dndBtn = new St.Button({
            style_class: "macos-cc-card macos-cc-dnd-card",
            x_expand: true,
            x_fill: true,
            y_expand: true,
            y_fill: true,
        });
        this._dndBtn.set_child(dndRow);
        this._dndBtn.connect("clicked", () => {
            if (!this._notifSettings) {
                return;
            }
            const currentDisplay = this._notifSettings.get_boolean("display-notifications");
            this._notifSettings.set_boolean("display-notifications", !currentDisplay);
            this._refreshDnd();
        });
        rightCol.add_child(this._dndBtn);

        // Bottom-right tile(s): Keyboard Brightness (if hardware exists) + Screen Mirroring
        this._bottomRightRow = new St.BoxLayout({
            style_class: "macos-cc-bottom-right-row",
            x_expand: true,
            y_expand: true,
        });

        const kbdIcon = new St.Icon({
            icon_name: "keyboard-brightness-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 16,
        });
        const kbdText = new St.Label({ text: "Keyboard\nBrightness", style_class: "macos-cc-tile-title" });
        const kbdBox = new St.BoxLayout({ vertical: true, style_class: "macos-cc-tile-box" });
        kbdBox.add_child(kbdIcon);
        kbdBox.add_child(kbdText);
        this._kbdBtn = new St.Button({
            style_class: "macos-cc-card macos-cc-tile-card",
            x_expand: true,
            x_fill: true,
        });
        this._kbdBtn.set_child(kbdBox);
        this._kbdBtn.hide();
        this._kbdBtn.connect("clicked", () => {
            this._cycleKbdBacklight();
        });
        this._bottomRightRow.add_child(this._kbdBtn);

        const mirrorIcon = new St.Icon({
            icon_name: "video-display-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 17,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._mirrorTitle = new St.Label({
            text: "Screen\nMirroring",
            style_class: "macos-cc-tile-title",
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._mirrorSub = new St.Label({
            text: "Built-in",
            style_class: "macos-cc-subtitle",
            x_align: Clutter.ActorAlign.CENTER,
        });
        const mirrorBox = new St.BoxLayout({
            vertical: true,
            style_class: "macos-cc-tile-box",
            x_align: Clutter.ActorAlign.CENTER,
            y_align: Clutter.ActorAlign.CENTER,
        });
        mirrorBox.add_child(mirrorIcon);
        mirrorBox.add_child(this._mirrorTitle);
        mirrorBox.add_child(this._mirrorSub);
        this._mirrorBtn = new St.Button({
            style_class: "macos-cc-card macos-cc-tile-card",
            x_expand: true,
            x_fill: true,
            y_expand: true,
            y_fill: true,
        });
        this._mirrorBtn.set_child(mirrorBox);
        this._mirrorBtn.connect("clicked", () => {
            Util.spawn(QuickSettingsHelper.buildDisplaySettingsArgs());
            this.menu.close();
        });
        this._bottomRightRow.add_child(this._mirrorBtn);

        rightCol.add_child(this._bottomRightRow);
        topRow.add_child(rightCol);
        root.add_child(topRow);

        // Display Card
        this._displayCard = new St.BoxLayout({
            vertical: true,
            style_class: "macos-cc-card macos-cc-slider-card",
        });
        this._displayCard.add_child(new St.Label({ text: "Display", style_class: "macos-cc-title" }));
        this._brightnessSlider = new MacOsPillSlider(
            "display-brightness-symbolic",
            (fraction, isDragging) => {
                const percent = QuickSettingsHelper.fromSliderFraction(fraction, MIN_BRIGHTNESS_PERCENT, 100);
                this._pendingBrightness = percent;
                if (!isDragging) {
                    this._flushBrightnessApply();
                } else if (this._brightnessTimerId === 0) {
                    this._brightnessTimerId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SLIDER_THROTTLE_MS, () => {
                        this._brightnessTimerId = 0;
                        this._flushBrightnessApply();
                        return GLib.SOURCE_REMOVE;
                    });
                }
            },
            () => {
                this._seekingBrightness = false;
                this._flushBrightnessApply();
            },
            () => {
                this._seekingBrightness = true;
            }
        );
        this._displayCard.add_child(this._brightnessSlider.actor);
        root.add_child(this._displayCard);

        // Sound Card
        const soundCard = new St.BoxLayout({
            vertical: true,
            style_class: "macos-cc-card macos-cc-slider-card",
        });
        soundCard.add_child(new St.Label({ text: "Sound", style_class: "macos-cc-title" }));
        const soundRow = new St.BoxLayout({ style_class: "macos-cc-slider-row" });
        this._volumeSlider = new MacOsPillSlider(
            "audio-volume-high-symbolic",
            (fraction, isDragging) => {
                const percent = QuickSettingsHelper.fromSliderFraction(fraction, 0, 100);
                this._pendingVolume = percent;
                if (!isDragging) {
                    this._flushVolumeApply();
                } else if (this._volumeTimerId === 0) {
                    this._volumeTimerId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SLIDER_THROTTLE_MS, () => {
                        this._volumeTimerId = 0;
                        this._flushVolumeApply();
                        return GLib.SOURCE_REMOVE;
                    });
                }
            },
            () => {
                this._seekingVolume = false;
                this._flushVolumeApply();
            },
            () => {
                this._seekingVolume = true;
            }
        );
        soundRow.add_child(this._volumeSlider.actor);

        const outIcon = new St.Icon({
            icon_name: "audio-headphones-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 13,
        });
        const outputBtn = new St.Button({ style_class: "macos-cc-output-btn" });
        outputBtn.set_child(outIcon);
        outputBtn.connect("clicked", () => {
            Util.spawn(QuickSettingsHelper.buildSoundSettingsArgs());
            this.menu.close();
        });
        outputBtn.connect("button-press-event", (_actor, ev) => {
            if (ev.get_button() === 3) {
                this._runArgs(QuickSettingsHelper.buildMuteSetArgs(!this._muted), () => {
                    this._refreshVolume();
                });
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
        soundRow.add_child(outputBtn);
        soundCard.add_child(soundRow);
        root.add_child(soundCard);

        // Music Card (MPRIS2)
        const musicCard = new St.BoxLayout({
            vertical: false,
            style_class: "macos-cc-card macos-cc-music-card",
        });
        const musicRow = new St.BoxLayout({ style_class: "macos-cc-music-row", x_expand: true });

        const artBadge = new St.Bin({
            style_class: "macos-cc-art-badge",
            x_align: St.Align.MIDDLE,
            y_align: St.Align.MIDDLE,
        });
        artBadge.set_child(
            new St.Icon({
                icon_name: "audio-x-generic-symbolic",
                icon_type: St.IconType.SYMBOLIC,
                icon_size: 14,
            })
        );
        this._artFrame = new St.Bin({
            style_class: "macos-cc-art-frame",
            x_align: St.Align.MIDDLE,
            y_align: St.Align.MIDDLE,
        });
        this._artFrame.set_child(artBadge);
        this._defaultArtBadge = artBadge;
        musicRow.add_child(this._artFrame);

        const mediaLabels = new St.BoxLayout({
            vertical: true,
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
            style_class: "macos-cc-media-labels",
        });
        this._mediaTitle = new St.Label({ text: "Music", style_class: "macos-cc-title" });
        this._mediaSubtitle = new St.Label({ text: "Not Playing", style_class: "macos-cc-subtitle" });
        mediaLabels.add_child(this._mediaTitle);
        mediaLabels.add_child(this._mediaSubtitle);
        musicRow.add_child(mediaLabels);

        const mediaControls = new St.BoxLayout({
            y_align: Clutter.ActorAlign.CENTER,
            style_class: "macos-cc-media-controls",
        });
        this._playIcon = new St.Icon({
            icon_name: "media-playback-start-symbolic",
            icon_type: St.IconType.SYMBOLIC,
            icon_size: 14,
        });
        this._playBtn = new St.Button({ style_class: "macos-cc-media-btn" });
        this._playBtn.set_child(this._playIcon);
        this._playBtn.connect("clicked", () => {
            this._callMprisMethod("PlayPause");
        });

        this._nextBtn = new St.Button({ style_class: "macos-cc-media-btn" });
        this._nextBtn.set_child(
            new St.Icon({
                icon_name: "media-skip-forward-symbolic",
                icon_type: St.IconType.SYMBOLIC,
                icon_size: 14,
            })
        );
        this._nextBtn.connect("clicked", () => {
            this._callMprisMethod("Next");
        });

        mediaControls.add_child(this._playBtn);
        mediaControls.add_child(this._nextBtn);
        musicRow.add_child(mediaControls);
        musicCard.add_child(musicRow);
        root.add_child(musicCard);

        this.menu.addActor(root);
    }

    _flushVolumeApply() {
        if (this._refreshIdleId !== 0) {
            GLib.Source.remove(this._refreshIdleId);
            this._refreshIdleId = 0;
        }
        if (this._volumeTimerId !== 0) {
            GLib.Source.remove(this._volumeTimerId);
            this._volumeTimerId = 0;
        }
        if (this._pendingVolume !== null) {
            const percent = this._pendingVolume;
            this._pendingVolume = null;
            this._volumePercent = percent;
            this._updateVolumeStrip();
            this._runArgs(QuickSettingsHelper.buildVolumeSetArgs(percent));
        }
    }

    _flushBrightnessApply() {
        if (this._brightnessTimerId !== 0) {
            GLib.Source.remove(this._brightnessTimerId);
            this._brightnessTimerId = 0;
        }
        if (this._pendingBrightness !== null) {
            const percent = this._pendingBrightness;
            this._pendingBrightness = null;
            this._brightnessLockUntil = GLib.get_monotonic_time() + 600000;
            Gio.DBus.session.call(
                "org.cinnamon.SettingsDaemon.Power",
                "/org/cinnamon/SettingsDaemon/Power",
                BRIGHTNESS_BUS_NAME,
                "SetPercentage",
                new GLib.Variant("(u)", [percent]),
                null,
                Gio.DBusCallFlags.NONE,
                -1,
                null,
                (conn, res) => {
                    this._brightnessLockUntil = GLib.get_monotonic_time() + 600000;
                    try {
                        conn.call_finish(res);
                    } catch (_err) {
                        // Ignore transient D-Bus errors
                    }
                }
            );
        }
    }

    _runArgs(argv, onDone = null) {
        try {
            const proc = Gio.Subprocess.new(
                argv,
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE
            );
            proc.communicate_utf8_async(null, null, (sub, res) => {
                try {
                    const [, stdout] = sub.communicate_utf8_finish(res);
                    if (onDone) {
                        onDone(stdout || "");
                    }
                } catch (_err) {
                    if (onDone) {
                        onDone("");
                    }
                }
            });
        } catch (_err) {
            // Ignore missing optional tools cleanly
        }
    }

    _initBrightnessProxy() {
        this._refreshBrightness();
    }

    _initKbdBacklightProbe() {
        Gio.DBus.system.call(
            KBD_BACKLIGHT_DEST,
            KBD_BACKLIGHT_PATH,
            KBD_BACKLIGHT_IFACE,
            "GetMaxBrightness",
            null,
            null,
            Gio.DBusCallFlags.NONE,
            -1,
            null,
            (conn, res) => {
                try {
                    const variant = conn.call_finish(res);
                    const maxVal = variant.deep_unpack()[0];
                    if (typeof maxVal === "number" && maxVal > 0) {
                        this._kbdMax = maxVal;
                        this._kbdSupported = true;
                        this._kbdBtn.show();
                    }
                } catch (_err) {
                    this._kbdSupported = false;
                    this._kbdBtn.hide();
                }
            }
        );
    }

    _cycleKbdBacklight() {
        if (!this._kbdSupported || this._kbdMax <= 0) {
            return;
        }
        const nextLevel = this._kbdLevel === 0 ? Math.max(1, Math.round(this._kbdMax / 2)) : this._kbdLevel < this._kbdMax ? this._kbdMax : 0;
        Gio.DBus.system.call(
            KBD_BACKLIGHT_DEST,
            KBD_BACKLIGHT_PATH,
            KBD_BACKLIGHT_IFACE,
            "SetBrightness",
            new GLib.Variant("(i)", [nextLevel]),
            null,
            Gio.DBusCallFlags.NONE,
            -1,
            null,
            () => {
                this._kbdLevel = nextLevel;
            }
        );
    }

    _initNotifWatcher() {
        if (!this._notifSettings) {
            this._dndBtn.hide();
            this._panelDndBtn.hide();
            return;
        }
        this._notifChangedId = this._notifSettings.connect("changed::display-notifications", () => {
            this._refreshDnd();
        });
        this._refreshDnd();
    }

    _initStatusSignals() {
        try {
            this._upowerChangedId = Gio.DBus.system.signal_subscribe(
                UPOWER_BUS_NAME,
                "org.freedesktop.DBus.Properties",
                "PropertiesChanged",
                UPOWER_DISPLAY_PATH,
                null,
                Gio.DBusSignalFlags.NONE,
                () => {
                    this._refreshBattery();
                }
            );
        } catch (_err) {
            this._upowerChangedId = 0;
        }

        try {
            this._nmChangedId = Gio.DBus.system.signal_subscribe(
                NM_BUS_NAME,
                NM_BUS_NAME,
                "StateChanged",
                NM_OBJECT_PATH,
                null,
                Gio.DBusSignalFlags.NONE,
                () => {
                    this._refreshWifi();
                }
            );
        } catch (_err) {
            this._nmChangedId = 0;
        }

        try {
            this._bluezChangedId = Gio.DBus.system.signal_subscribe(
                BLUEZ_BUS_NAME,
                "org.freedesktop.DBus.Properties",
                "PropertiesChanged",
                null,
                "org.bluez.Adapter1",
                Gio.DBusSignalFlags.NONE,
                () => {
                    this._refreshBluetooth();
                }
            );
        } catch (_err) {
            this._bluezChangedId = 0;
        }

        this._stripTimerId = GLib.timeout_add_seconds(
            GLib.PRIORITY_DEFAULT,
            STATUS_POLL_SECONDS,
            () => {
                this._refreshStatusStrip();
                return GLib.SOURCE_CONTINUE;
            }
        );
    }

    _refreshStatusStrip() {
        this._refreshBattery();
        this._refreshVolume();
        this._refreshWifi();
        this._refreshBluetooth();
        this._refreshDnd();
    }

    _updateBatteryStrip(visual) {
        this._batteryVisual = visual;
        if (!visual.visible) {
            this._panelBatteryBtn.hide();
            return;
        }
        this._panelBatteryBtn.show();
        this._setLabelIfChanged("bat_label", this._panelBatteryLabel, visual.label);
        this._panelBatteryIcon.set_icon_name(visual.iconName);
        for (const cls of [
            "brutal-status-tone-charging",
            "brutal-status-tone-low",
            "brutal-status-tone-critical",
        ]) {
            this._panelBatteryBox.remove_style_class_name(cls);
        }
        if (visual.tone !== "neutral") {
            this._panelBatteryBox.add_style_class_name(`brutal-status-tone-${visual.tone}`);
        }
        if (this._panelBatteryBtn._tooltip) {
            this._panelBatteryBtn._tooltip.set_text(visual.tooltip);
        }
    }

    _updateVolumeStrip() {
        const visual = QuickSettingsHelper.selectVolumeVisual(this._volumePercent, this._muted);
        this._panelVolumeIcon.set_icon_name(visual.iconName);
        if (visual.muted) {
            this._panelVolumeIcon.add_style_class_name("brutal-status-icon-muted");
        } else {
            this._panelVolumeIcon.remove_style_class_name("brutal-status-icon-muted");
        }
        if (this._panelVolumeBtn._tooltip) {
            this._panelVolumeBtn._tooltip.set_text(visual.tooltip);
        }
    }

    _updateWifiStrip() {
        const visual = QuickSettingsHelper.selectWifiVisual(this._wifiEnabled, this._wifiSsid);
        this._panelWifiIcon.set_icon_name(visual.iconName);
        if (visual.active) {
            this._panelWifiIcon.remove_style_class_name("brutal-status-icon-muted");
        } else {
            this._panelWifiIcon.add_style_class_name("brutal-status-icon-muted");
        }
        if (this._panelWifiBtn._tooltip) {
            this._panelWifiBtn._tooltip.set_text(visual.tooltip);
        }
    }

    _updateBluetoothStrip() {
        const visual = QuickSettingsHelper.selectBluetoothVisual(this._bluetoothSupported, this._bluetoothEnabled);
        if (!visual.visible) {
            this._panelBtBtn.hide();
            return;
        }
        this._panelBtBtn.show();
        this._panelBtIcon.set_icon_name(visual.iconName);
        if (visual.active) {
            this._panelBtIcon.remove_style_class_name("brutal-status-icon-muted");
            this._panelBtIcon.add_style_class_name("brutal-status-icon-accent");
        } else {
            this._panelBtIcon.remove_style_class_name("brutal-status-icon-accent");
            this._panelBtIcon.add_style_class_name("brutal-status-icon-muted");
        }
        if (this._panelBtBtn._tooltip) {
            this._panelBtBtn._tooltip.set_text(visual.tooltip);
        }
    }

    _updateDndStrip() {
        const visual = QuickSettingsHelper.selectDndVisual(this._dndEnabled);
        this._panelDndIcon.set_icon_name(visual.iconName);
        if (visual.active) {
            this._panelDndIcon.remove_style_class_name("brutal-status-icon-muted");
            this._panelDndIcon.add_style_class_name("brutal-status-icon-dnd");
        } else {
            this._panelDndIcon.remove_style_class_name("brutal-status-icon-dnd");
            this._panelDndIcon.add_style_class_name("brutal-status-icon-muted");
        }
        if (this._panelDndBtn._tooltip) {
            this._panelDndBtn._tooltip.set_text(visual.tooltip);
        }
    }

    _refreshBattery() {
        Gio.DBus.system.call(
            UPOWER_BUS_NAME,
            UPOWER_DISPLAY_PATH,
            "org.freedesktop.DBus.Properties",
            "GetAll",
            new GLib.Variant("(s)", [UPOWER_DEVICE_IFACE]),
            null,
            Gio.DBusCallFlags.NONE,
            -1,
            null,
            (conn, res) => {
                try {
                    const props = conn.call_finish(res).deep_unpack()[0];
                    const isPresent = Boolean(props.IsPresent ? props.IsPresent.deep_unpack() : false);
                    const devType = props.Type ? props.Type.deep_unpack() : 0;
                    const percentage = props.Percentage ? props.Percentage.deep_unpack() : 0;
                    const state = props.State ? props.State.deep_unpack() : 0;
                    const visual = QuickSettingsHelper.selectBatteryVisual(
                        percentage,
                        state,
                        isPresent && devType === 2
                    );
                    this._updateBatteryStrip(visual);
                } catch (_err) {
                    this._updateBatteryStrip(QuickSettingsHelper.selectBatteryVisual(0, 0, false));
                }
            }
        );
    }

    _setLabelIfChanged(key, label, text) {
        if (this._cache[key] === text) {
            return;
        }
        this._cache[key] = text;
        label.set_text(text);
    }

    _refreshAll() {
        this._refreshBattery();
        this._refreshVolume();
        this._refreshBrightness();
        this._refreshWifi();
        this._refreshBluetooth();
        this._refreshWarpinator();
        this._refreshDnd();
        this._refreshDisplays();
        this._refreshMpris();
    }

    _setBadgeActive(badge, active) {
        if (active) {
            badge.add_style_class_name("macos-cc-circle-active");
        } else {
            badge.remove_style_class_name("macos-cc-circle-active");
        }
    }

    _refreshDnd() {
        if (!this._notifSettings) {
            return;
        }
        this._dndEnabled = !this._notifSettings.get_boolean("display-notifications");
        if (this._dndEnabled) {
            this._dndBadge.add_style_class_name("macos-cc-circle-dnd-active");
        } else {
            this._dndBadge.remove_style_class_name("macos-cc-circle-dnd-active");
        }
        this._updateDndStrip();
    }

    _refreshVolume() {
        this._runArgs(QuickSettingsHelper.buildVolumeGetArgs(), (stdout) => {
            if (this._seekingVolume) {
                return;
            }
            const percent = QuickSettingsHelper.parseVolumePercent(stdout);
            if (percent === null) {
                return;
            }
            this._volumePercent = percent;
            this._volumeSlider.setValue(QuickSettingsHelper.toSliderFraction(percent, 0, 100));
            this._updateVolumeStrip();
        });

        this._runArgs(QuickSettingsHelper.buildMuteGetArgs(), (stdout) => {
            const muted = QuickSettingsHelper.parseMuteState(stdout);
            if (muted !== null) {
                this._muted = muted;
                this._updateVolumeStrip();
            }
        });
    }

    _refreshBrightness() {
        if (this._seekingBrightness || GLib.get_monotonic_time() < this._brightnessLockUntil) {
            return;
        }
        Gio.DBus.session.call(
            "org.cinnamon.SettingsDaemon.Power",
            "/org/cinnamon/SettingsDaemon/Power",
            BRIGHTNESS_BUS_NAME,
            "GetPercentage",
            null,
            null,
            Gio.DBusCallFlags.NONE,
            -1,
            null,
            (conn, res) => {
                try {
                    const percent = conn.call_finish(res).deep_unpack()[0];
                    if (typeof percent === "number" && !this._seekingBrightness) {
                        this._displayCard.show();
                        const safe = QuickSettingsHelper.clampPercent(percent, MIN_BRIGHTNESS_PERCENT, 100);
                        this._brightnessSlider.setValue(QuickSettingsHelper.toSliderFraction(safe, MIN_BRIGHTNESS_PERCENT, 100));
                    }
                } catch (_err) {
                    this._displayCard.hide();
                }
            }
        );
    }

    _refreshWifi() {
        this._runArgs(QuickSettingsHelper.buildWifiGetArgs(), (stdout) => {
            const enabled = QuickSettingsHelper.parseWifiEnabled(stdout);
            if (enabled === null) {
                return;
            }
            this._wifiEnabled = enabled;
            this._setBadgeActive(this._wifiRow.badge, enabled);
            if (!enabled) {
                this._wifiSsid = null;
                this._setLabelIfChanged("wifi", this._wifiRow.subtitle, "Off");
                this._updateWifiStrip();
                return;
            }
            this._runArgs(QuickSettingsHelper.buildWifiActiveSsidArgs(), (ssidOut) => {
                const ssid = QuickSettingsHelper.parseActiveWifiSsid(ssidOut);
                this._wifiSsid = ssid;
                this._setLabelIfChanged("wifi", this._wifiRow.subtitle, ssid || "On");
                this._updateWifiStrip();
            });
        });
    }

    _refreshBluetooth() {
        this._runArgs(QuickSettingsHelper.buildBluetoothShowArgs(), (stdout) => {
            const powered = QuickSettingsHelper.parseBluetoothPowered(stdout);
            if (powered === null) {
                this._bluetoothSupported = false;
                this._btRow.btn.hide();
                this._updateBluetoothStrip();
                return;
            }
            this._bluetoothSupported = true;
            this._btRow.btn.show();
            this._bluetoothEnabled = powered;
            this._setBadgeActive(this._btRow.badge, powered);
            this._setLabelIfChanged("bt", this._btRow.subtitle, powered ? "On" : "Off");
            this._updateBluetoothStrip();
        });
    }

    _refreshWarpinator() {
        if (!this._warpRow) {
            return;
        }
        this._runArgs(QuickSettingsHelper.buildWarpinatorCheckArgs(), (stdout) => {
            const running = Boolean(stdout && stdout.trim().length > 0);
            this._setBadgeActive(this._warpRow.badge, running);
            this._setLabelIfChanged("warp", this._warpRow.subtitle, running ? "Active" : "Ready");
        });
    }

    _refreshDisplays() {
        this._runArgs(QuickSettingsHelper.buildXrandrMonitorsArgs(), (stdout) => {
            const count = QuickSettingsHelper.parseMonitorCount(stdout);
            if (count === null) {
                return;
            }
            this._setLabelIfChanged("mirror", this._mirrorSub, count > 1 ? `${count} Displays` : "Built-in");
        });
    }

    _refreshMpris() {
        Gio.DBus.session.call(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "ListNames",
            null,
            null,
            Gio.DBusCallFlags.NONE,
            -1,
            null,
            (conn, res) => {
                try {
                    const names = conn.call_finish(res).deep_unpack()[0];
                    const players = names.filter((n) => n.startsWith("org.mpris.MediaPlayer2."));
                    if (players.length === 0) {
                        this._setNoPlayer();
                        return;
                    }
                    this._mprisBusName = players[0];
                    this._queryPlayerState(this._mprisBusName);
                } catch (_err) {
                    this._setNoPlayer();
                }
            }
        );
    }

    _setNoPlayer() {
        this._mprisBusName = null;
        this._mediaTitle.set_text("Music");
        this._mediaSubtitle.set_text("Not Playing");
        this._playIcon.set_icon_name("media-playback-start-symbolic");
        this._playBtn.set_reactive(false);
        this._nextBtn.set_reactive(false);
        this._playBtn.add_style_pseudo_class("insensitive");
        this._nextBtn.add_style_pseudo_class("insensitive");
        this._artFrame.set_child(this._defaultArtBadge);
    }

    _queryPlayerState(busName) {
        Gio.DBus.session.call(
            busName,
            "/org/mpris/MediaPlayer2",
            "org.freedesktop.DBus.Properties",
            "GetAll",
            new GLib.Variant("(s)", ["org.mpris.MediaPlayer2.Player"]),
            null,
            Gio.DBusCallFlags.NONE,
            -1,
            null,
            (conn, res) => {
                try {
                    const props = conn.call_finish(res).deep_unpack()[0];
                    const playback = props.PlaybackStatus ? props.PlaybackStatus.deep_unpack() : "Stopped";
                    const meta = props.Metadata ? props.Metadata.deep_unpack() : {};
                    const rawTitle = meta["xesam:title"] ? meta["xesam:title"].deep_unpack() : "";
                    const rawArtists = meta["xesam:artist"] ? meta["xesam:artist"].deep_unpack() : [];
                    const artist = Array.isArray(rawArtists) && rawArtists.length > 0 ? String(rawArtists[0]) : "";

                    this._mediaTitle.set_text(QuickSettingsHelper.formatMediaTitle(rawTitle, "Music"));
                    this._mediaSubtitle.set_text(artist || (playback === "Playing" ? "Playing" : "Paused"));
                    this._playIcon.set_icon_name(
                        playback === "Playing" ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"
                    );
                    this._playBtn.set_reactive(true);
                    this._nextBtn.set_reactive(true);
                    this._playBtn.remove_style_pseudo_class("insensitive");
                    this._nextBtn.remove_style_pseudo_class("insensitive");
                } catch (_err) {
                    this._setNoPlayer();
                }
            }
        );
    }

    _callMprisMethod(method) {
        if (!this._mprisBusName) {
            return;
        }
        Gio.DBus.session.call(
            this._mprisBusName,
            "/org/mpris/MediaPlayer2",
            "org.mpris.MediaPlayer2.Player",
            method,
            null,
            null,
            Gio.DBusCallFlags.NONE,
            -1,
            null,
            () => {
                GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => {
                    this._refreshMpris();
                    return GLib.SOURCE_REMOVE;
                });
            }
        );
    }

    on_applet_clicked() {
        // Individual status buttons handle left-clicks independently.
    }

    on_applet_removed_from_panel() {
        if (this._refreshIdleId !== 0) {
            GLib.Source.remove(this._refreshIdleId);
            this._refreshIdleId = 0;
        }
        if (this._volumeTimerId !== 0) {
            GLib.Source.remove(this._volumeTimerId);
            this._volumeTimerId = 0;
        }
        if (this._brightnessTimerId !== 0) {
            GLib.Source.remove(this._brightnessTimerId);
            this._brightnessTimerId = 0;
        }
        if (this._volumeSlider) {
            this._volumeSlider.destroy();
        }
        if (this._brightnessSlider) {
            this._brightnessSlider.destroy();
        }
        if (this._menuOpenId) {
            this.menu.disconnect(this._menuOpenId);
            this._menuOpenId = 0;
        }
        if (this._notifSettings && this._notifChangedId) {
            this._notifSettings.disconnect(this._notifChangedId);
            this._notifChangedId = 0;
        }
        if (this._brightnessChangedId) {
            Gio.DBus.session.signal_unsubscribe(this._brightnessChangedId);
            this._brightnessChangedId = 0;
        }
        if (this._stripTimerId !== 0) {
            GLib.Source.remove(this._stripTimerId);
            this._stripTimerId = 0;
        }
        if (this._upowerChangedId !== 0) {
            Gio.DBus.system.signal_unsubscribe(this._upowerChangedId);
            this._upowerChangedId = 0;
        }
        if (this._nmChangedId !== 0) {
            Gio.DBus.system.signal_unsubscribe(this._nmChangedId);
            this._nmChangedId = 0;
        }
        if (this._bluezChangedId !== 0) {
            Gio.DBus.system.signal_unsubscribe(this._bluezChangedId);
            this._bluezChangedId = 0;
        }
    }
}

function main(metadata, orientation, panel_height, instance_id) {
    return new BrutalQuickSettingsApplet(metadata, orientation, panel_height, instance_id);
}
