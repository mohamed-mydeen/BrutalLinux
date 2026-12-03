const Applet = imports.ui.applet;
const Gio = imports.gi.Gio;
const GLib = imports.gi.GLib;
const Interfaces = imports.misc.interfaces;
const PopupMenu = imports.ui.popupMenu;
const Util = imports.misc.util;
const { QuickSettingsHelper } = require('./quickSettingsHelper');

const BRIGHTNESS_BUS_NAME = "org.cinnamon.SettingsDaemon.Power.Screen";
const MIN_BRIGHTNESS_PERCENT = 5;
const SLIDER_THROTTLE_MS = 40;

class BrutalQuickSettingsApplet extends Applet.IconApplet {
    constructor(orientation, panel_height, instance_id) {
        super(orientation, panel_height, instance_id);

        this.set_applet_icon_symbolic_name("preferences-system-symbolic");
        this.set_applet_tooltip("BRUTALinux Quick Settings");

        this._brightnessProxy = null;
        this._brightnessChangedId = 0;
        this._syncingVolume = false;
        this._syncingBrightness = false;
        this._syncingWifi = false;
        this._seekingVolume = false;
        this._seekingBrightness = false;
        this._pendingVolume = null;
        this._pendingBrightness = null;
        this._volumeTimerId = 0;
        this._brightnessTimerId = 0;

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menuManager.addMenu(this.menu);

        this._buildMenu();
        this._initBrightnessProxy();

        this._menuOpenId = this.menu.connect("open-state-changed", (_menu, isOpen) => {
            if (isOpen) {
                this._refreshAll();
            }
        });
    }

    _buildMenu() {
        this.menu.addMenuItem(
            new PopupMenu.PopupMenuItem("BRUTAL QUICK SETTINGS", {
                reactive: false,
                style_class: "brutal-qs-header",
            })
        );

        // Volume section
        this._volumeLabel = new PopupMenu.PopupMenuItem("Volume: --%", {
            reactive: false,
            style_class: "brutal-qs-label",
        });
        this.menu.addMenuItem(this._volumeLabel);

        this._volumeSlider = new PopupMenu.PopupSliderMenuItem(0);
        this._volumeSlider.connect("drag-begin", () => {
            this._seekingVolume = true;
        });
        this._volumeSlider.connect("drag-end", () => {
            this._seekingVolume = false;
            this._flushVolumeApply();
        });
        this._volumeSlider.connect("value-changed", (_slider, value) => {
            if (this._syncingVolume) {
                return;
            }
            const percent = QuickSettingsHelper.fromSliderFraction(value, 0, 100);
            this._volumeLabel.setLabel(`Volume: ${percent}%`);
            this._pendingVolume = percent;
            if (!this._seekingVolume) {
                this._flushVolumeApply();
            } else if (this._volumeTimerId === 0) {
                this._volumeTimerId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SLIDER_THROTTLE_MS, () => {
                    this._volumeTimerId = 0;
                    this._flushVolumeApply();
                    return GLib.SOURCE_REMOVE;
                });
            }
        });
        this.menu.addMenuItem(this._volumeSlider);

        this._muteSwitch = new PopupMenu.PopupSwitchMenuItem("Mute Audio", false);
        this._muteSwitch.connect("toggled", (_item, muted) => {
            if (this._syncingVolume) {
                return;
            }
            this._runArgs(QuickSettingsHelper.buildMuteSetArgs(Boolean(muted)));
        });
        this.menu.addMenuItem(this._muteSwitch);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        // Brightness section
        this._brightnessLabel = new PopupMenu.PopupMenuItem("Brightness: --%", {
            reactive: false,
            style_class: "brutal-qs-label",
        });
        this.menu.addMenuItem(this._brightnessLabel);

        this._brightnessSlider = new PopupMenu.PopupSliderMenuItem(0.5);
        this._brightnessSlider.connect("drag-begin", () => {
            this._seekingBrightness = true;
        });
        this._brightnessSlider.connect("drag-end", () => {
            this._seekingBrightness = false;
            this._flushBrightnessApply();
        });
        this._brightnessSlider.connect("value-changed", (_slider, value) => {
            if (this._syncingBrightness || !this._brightnessProxy) {
                return;
            }
            const percent = QuickSettingsHelper.fromSliderFraction(
                value,
                MIN_BRIGHTNESS_PERCENT,
                100
            );
            this._brightnessLabel.setLabel(`Brightness: ${percent}%`);
            this._pendingBrightness = percent;
            if (!this._seekingBrightness) {
                this._flushBrightnessApply();
            } else if (this._brightnessTimerId === 0) {
                this._brightnessTimerId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SLIDER_THROTTLE_MS, () => {
                    this._brightnessTimerId = 0;
                    this._flushBrightnessApply();
                    return GLib.SOURCE_REMOVE;
                });
            }
        });
        this.menu.addMenuItem(this._brightnessSlider);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        // Wi-Fi section
        this._wifiSwitch = new PopupMenu.PopupSwitchMenuItem("Wi-Fi", false);
        this._wifiSwitch.connect("toggled", (_item, enabled) => {
            if (this._syncingWifi) {
                return;
            }
            this._runArgs(QuickSettingsHelper.buildWifiSetArgs(Boolean(enabled)), () => {
                this._refreshWifi();
            });
        });
        this.menu.addMenuItem(this._wifiSwitch);

        const wifiShortcut = new PopupMenu.PopupMenuItem("Wi-Fi Settings...", {
            style_class: "brutal-qs-shortcut",
        });
        wifiShortcut.connect("activate", () => {
            Util.spawn(QuickSettingsHelper.buildWifiSettingsArgs());
            this.menu.close();
        });
        this.menu.addMenuItem(wifiShortcut);
    }

    _flushVolumeApply() {
        if (this._volumeTimerId !== 0) {
            GLib.Source.remove(this._volumeTimerId);
            this._volumeTimerId = 0;
        }
        if (this._pendingVolume !== null) {
            const percent = this._pendingVolume;
            this._pendingVolume = null;
            this._runArgs(QuickSettingsHelper.buildVolumeSetArgs(percent));
        }
    }

    _flushBrightnessApply() {
        if (this._brightnessTimerId !== 0) {
            GLib.Source.remove(this._brightnessTimerId);
            this._brightnessTimerId = 0;
        }
        if (this._pendingBrightness !== null && this._brightnessProxy) {
            const percent = this._pendingBrightness;
            this._pendingBrightness = null;
            this._brightnessProxy.SetPercentageRemote(percent, () => {});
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
                    // Ignore transient subprocess errors safely
                }
            });
        } catch (_err) {
            // Ignore missing optional tools cleanly
        }
    }

    _initBrightnessProxy() {
        Interfaces.getDBusProxyAsync(BRIGHTNESS_BUS_NAME, (proxy, error) => {
            if (error || !proxy) {
                this._brightnessLabel.actor.hide();
                this._brightnessSlider.actor.hide();
                return;
            }
            this._brightnessProxy = proxy;
            this._brightnessChangedId = proxy.connectSignal("Changed", () => {
                if (!this._seekingBrightness) {
                    this._refreshBrightness();
                }
            });
            this._refreshBrightness();
        });
    }

    _refreshAll() {
        this._refreshVolume();
        this._refreshBrightness();
        this._refreshWifi();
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
            this._syncingVolume = true;
            this._volumeLabel.setLabel(`Volume: ${percent}%`);
            this._volumeSlider.setValue(
                QuickSettingsHelper.toSliderFraction(percent, 0, 100)
            );
            this._syncingVolume = false;
        });

        this._runArgs(QuickSettingsHelper.buildMuteGetArgs(), (stdout) => {
            const muted = QuickSettingsHelper.parseMuteState(stdout);
            if (muted === null) {
                return;
            }
            this._syncingVolume = true;
            this._muteSwitch.setToggleState(muted);
            this._syncingVolume = false;
        });
    }

    _refreshBrightness() {
        if (!this._brightnessProxy || this._seekingBrightness) {
            return;
        }
        this._brightnessProxy.GetPercentageRemote((percent, error) => {
            if (error || typeof percent !== "number" || this._seekingBrightness) {
                return;
            }
            const safe = QuickSettingsHelper.clampPercent(percent, MIN_BRIGHTNESS_PERCENT, 100);
            this._syncingBrightness = true;
            this._brightnessLabel.setLabel(`Brightness: ${safe}%`);
            this._brightnessSlider.setValue(
                QuickSettingsHelper.toSliderFraction(safe, MIN_BRIGHTNESS_PERCENT, 100)
            );
            this._syncingBrightness = false;
        });
    }

    _refreshWifi() {
        this._runArgs(QuickSettingsHelper.buildWifiGetArgs(), (stdout) => {
            const enabled = QuickSettingsHelper.parseWifiEnabled(stdout);
            if (enabled === null) {
                return;
            }
            this._syncingWifi = true;
            this._wifiSwitch.setToggleState(enabled);
            this._syncingWifi = false;
        });
    }

    on_applet_clicked() {
        this.menu.toggle();
    }

    on_applet_removed_from_panel() {
        if (this._volumeTimerId !== 0) {
            GLib.Source.remove(this._volumeTimerId);
            this._volumeTimerId = 0;
        }
        if (this._brightnessTimerId !== 0) {
            GLib.Source.remove(this._brightnessTimerId);
            this._brightnessTimerId = 0;
        }
        if (this._menuOpenId) {
            this.menu.disconnect(this._menuOpenId);
            this._menuOpenId = 0;
        }
        if (this._brightnessProxy && this._brightnessChangedId) {
            this._brightnessProxy.disconnectSignal(this._brightnessChangedId);
            this._brightnessChangedId = 0;
        }
        this._brightnessProxy = null;
    }
}

function main(metadata, orientation, panel_height, instance_id) {
    return new BrutalQuickSettingsApplet(orientation, panel_height, instance_id);
}
