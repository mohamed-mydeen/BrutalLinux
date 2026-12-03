// BRUTALinux macOS-style End-Session Dialog Extension for Cinnamon.

const Clutter = imports.gi.Clutter;
const Gio = imports.gi.Gio;
const GLib = imports.gi.GLib;
const Pango = imports.gi.Pango;
const St = imports.gi.St;

const Dialog = imports.ui.dialog;
const Main = imports.ui.main;
const ModalDialog = imports.ui.modalDialog;

const { DialogMode, EndSessionHelper } = require("./endSessionHelper");

const SessionDialogInterface =
    "<node> \
      <interface name='org.cinnamon.SessionManager.EndSessionDialog'> \
        <method name='Suspend'/> \
        <method name='Hibernate'/> \
        <method name='Restart'/> \
        <method name='Shutdown'/> \
        <method name='SwitchUser'/> \
        <method name='Logout'/> \
        <method name='Cancel'/> \
        <method name='IgnoreInhibitors'/> \
        <method name='GetCapabilities'> \
          <arg type='(bbbbbbb)' name='capabilities' direction='out'/> \
        </method> \
        <signal name='InhibitorsChanged'> \
          <arg type='a(ssss)' name='capabilities'/> \
        </signal> \
      </interface> \
    </node>";

const SessionDialogInfo = Gio.DBusInterfaceInfo.new_for_xml(SessionDialogInterface);

let _origShowEndSessionDialog = null;
let _origCloseEndSessionDialog = null;
let _activeDialog = null;

class BrutalEndSessionDialog {
    constructor(mode) {
        const meta = EndSessionHelper.getModeMeta(mode);
        this._mode = meta.mode;
        this._modeMeta = meta;
        this._inhibited = false;
        this._closed = false;
        this._settings = new Gio.Settings({ schema_id: "org.cinnamon.SessionManager" });
        this._currentTime = Math.max(0, this._settings.get_int("quit-time-delay"));
        this._progressTimerId = 0;
        this._defaultAction = null;

        this._dialog = new ModalDialog.ModalDialog({
            styleClass: "brutal-end-session-dialog end-session-dialog",
        });
        this._dialog.dialogLayout.buttonLayout.set_layout_manager(
            new Clutter.BoxLayout({
                homogeneous: false,
                spacing: 10,
            })
        );
        this._destroyId = this._dialog.connect("destroy", () => {
            this._cleanup();
        });

        this._heroBox = new St.BoxLayout({
            vertical: true,
            style_class: "brutal-end-session-hero",
            x_align: Clutter.ActorAlign.CENTER,
            x_expand: true,
        });

        this._iconBadge = new St.Bin({
            style_class: `brutal-end-session-badge ${meta.badgeClass}`,
            x_expand: false,
            y_expand: false,
            x_align: St.Align.MIDDLE,
            y_align: St.Align.MIDDLE,
            child: new St.Icon({
                icon_name: meta.iconName,
                icon_size: 28,
                style_class: "brutal-end-session-icon",
            }),
        });
        const badgeWrap = new St.Bin({
            x_expand: true,
            x_align: St.Align.MIDDLE,
            child: this._iconBadge,
        });
        this._heroBox.add_child(badgeWrap);

        this._titleLabel = new St.Label({
            style_class: "brutal-end-session-title message-dialog-title",
            text: meta.title,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._titleLabel.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
        this._titleLabel.clutter_text.line_wrap = true;
        this._titleLabel.clutter_text.set_line_alignment(Pango.Alignment.CENTER);
        this._heroBox.add_child(this._titleLabel);

        this._descriptionLabel = new St.Label({
            style_class: "brutal-end-session-description message-dialog-description",
            text: meta.staticSubtitle,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._descriptionLabel.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
        this._descriptionLabel.clutter_text.line_wrap = true;
        this._descriptionLabel.clutter_text.set_line_alignment(Pango.Alignment.CENTER);
        this._heroBox.add_child(this._descriptionLabel);

        this._dialog.contentLayout.add_child(this._heroBox);

        this._applicationsSection = new Dialog.ListSection({
            title: "Busy Applications",
        });
        this._applicationsSection.add_style_class_name("brutal-end-session-inhibitors");
        this._applicationsSection.visible = false;
        this._dialog.contentLayout.add_child(this._applicationsSection);

        this._dialogProxy = new Gio.DBusProxy({
            g_connection: Gio.DBus.session,
            g_interface_name: "org.cinnamon.SessionManager.EndSessionDialog",
            g_interface_info: SessionDialogInfo,
            g_name: "org.gnome.SessionManager",
            g_object_path: "/org/gnome/SessionManager",
            g_flags: Gio.DBusProxyFlags.DO_NOT_AUTO_START,
        });

        this._dialogProxy.init(null);
        this._proxySignalId = this._dialogProxy.connect("g-signal", this._onProxySignal.bind(this));
        this._capabilitiesCancellable = new Gio.Cancellable();
        this._dialogProxy.GetCapabilitiesRemote(
            this._onCapabilities.bind(this),
            this._capabilitiesCancellable
        );
    }

    open() {
        return this._dialog.open();
    }

    _onProxySignal(proxy, sender, signal, params) {
        if (signal !== "InhibitorsChanged") {
            return;
        }
        const inhibitors = params.deep_unpack()[0];
        if (inhibitors && inhibitors.length > 0) {
            this._inhibited = true;
            this._presentInhibitorInfo(inhibitors);
        } else if (this._inhibited && this._dialogProxy) {
            this._dialogProxy.IgnoreInhibitorsRemote(() => {});
        }
    }

    _invokeAction(actionId) {
        if (!this._dialogProxy) {
            this.close();
            return;
        }
        switch (actionId) {
            case "suspend":
                this._dialogProxy.SuspendRemote(() => {});
                this.close();
                break;
            case "hibernate":
                this._dialogProxy.HibernateRemote(() => {});
                this.close();
                break;
            case "restart":
                this._dialogProxy.RestartRemote(() => {});
                break;
            case "shutdown":
                this._dialogProxy.ShutdownRemote(() => {});
                break;
            case "switch-user":
                this._dialogProxy.SwitchUserRemote(() => {});
                this.close();
                break;
            case "logout":
                this._dialogProxy.LogoutRemote(() => {});
                break;
            case "cancel":
            default:
                this._dialogProxy.CancelRemote(() => {});
                this.close();
                break;
        }
    }

    _appendSpacerIfNeeded(hasSecondary) {
        if (!hasSecondary) {
            return;
        }
        const spacer = new St.Widget({
            style_class: "brutal-end-session-spacer",
            x_expand: true,
            reactive: false,
        });
        this._dialog.buttonLayout.add_child(spacer);
    }

    _addActionButton(spec) {
        const button = this._dialog.addButton({
            label: spec.label,
            action: () => this._invokeAction(spec.id),
            key: spec.id === "cancel" ? Clutter.KEY_Escape : undefined,
            default: spec.isDefault,
            destructive_action: spec.isDestructive,
        });
        button.x_expand = false;
        button.add_style_class_name(`brutal-end-session-btn-${spec.id}`);
        if (spec.group === "secondary") {
            button.add_style_class_name("brutal-end-session-btn-secondary");
        }
        if (spec.isDefault) {
            this._defaultAction = () => this._invokeAction(spec.id);
            button.grab_key_focus();
        }
        return button;
    }

    _onCapabilities(result, error) {
        if (error) {
            if (!error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED)) {
                global.logError("BRUTALinux EndSession error getting capabilities: " + error.message);
            }
            return;
        }

        const [canSwitchUser, canStop, canRestart, canHybridSleep, canSuspend, canHibernate, canLogout] = result[0];
        const specs = EndSessionHelper.buildActionSpecs(this._mode, {
            canSwitchUser,
            canStop,
            canRestart,
            canHybridSleep,
            canSuspend,
            canHibernate,
            canLogout,
        });

        if (this._mode === DialogMode.REBOOT && specs.length === 0) {
            global.logError("Restart not available");
            if (this._dialogProxy) {
                this._dialogProxy.CancelRemote(() => {});
            }
            this.close();
            return;
        }

        const secondarySpecs = specs.filter((s) => s.group === "secondary");
        const primarySpecs = specs.filter((s) => s.group !== "secondary");

        for (const spec of secondarySpecs) {
            this._addActionButton(spec);
        }
        this._appendSpacerIfNeeded(secondarySpecs.length > 0 && primarySpecs.length > 0);
        for (const spec of primarySpecs) {
            this._addActionButton(spec);
        }

        if (this._settings.get_boolean("quit-delay-toggle")) {
            this._addDelayTimer();
        }
    }

    _addDelayTimer() {
        this._updateProgress();
        this._progressTimerId = GLib.timeout_add(
            GLib.PRIORITY_DEFAULT,
            1000,
            this._updateProgress.bind(this)
        );
    }

    _removeDelayTimer() {
        if (this._progressTimerId) {
            GLib.source_remove(this._progressTimerId);
            this._progressTimerId = 0;
        }
    }

    _updateProgress() {
        if (this._currentTime <= 0) {
            if (this._defaultAction) {
                this._defaultAction();
            }
            this._progressTimerId = 0;
            return GLib.SOURCE_REMOVE;
        }

        this._descriptionLabel.text = EndSessionHelper.formatCountdown(this._mode, this._currentTime);
        this._currentTime--;
        return GLib.SOURCE_CONTINUE;
    }

    _presentInhibitorInfo(rawInhibitors) {
        this._removeDelayTimer();
        this._dialog.clearButtons();
        this._applicationsSection.list.destroy_all_children();

        this._titleLabel.text = "Some applications are still busy or have unsaved work.";
        this._descriptionLabel.text = "Save or close the apps below, or force the action to continue.";

        const items = EndSessionHelper.normalizeInhibitors(rawInhibitors);
        for (const item of items) {
            try {
                const icon = new St.Icon({
                    gicon: Gio.Icon.new_for_string(item.iconName),
                    icon_size: 24,
                });
                const row = new Dialog.ListSectionItem({
                    icon_actor: icon,
                    title: item.name,
                    description: item.reason,
                });
                this._applicationsSection.list.add_child(row);
                this._applicationsSection.visible = true;
            } catch (e) {
                global.logError(e);
            }
        }

        this._appendSpacerIfNeeded(true);
        const cancelBtn = this._dialog.addButton({
            label: "Cancel",
            action: () => this._invokeAction("cancel"),
            key: Clutter.KEY_Escape,
        });
        cancelBtn.x_expand = false;

        const forceBtn = this._dialog.addButton({
            label: "Ignore and Continue",
            action: () => {
                if (this._dialogProxy) {
                    this._dialogProxy.IgnoreInhibitorsRemote(() => {});
                }
            },
            destructive_action: true,
            default: true,
        });
        forceBtn.x_expand = false;
        forceBtn.grab_key_focus();
    }

    _cleanup() {
        if (this._proxySignalId > 0 && this._dialogProxy) {
            if (this._capabilitiesCancellable) {
                this._capabilitiesCancellable.cancel();
            }
            this._dialogProxy.disconnect(this._proxySignalId);
            this._proxySignalId = 0;
        }
        this._removeDelayTimer();
        this._dialogProxy = null;
        if (_activeDialog === this) {
            _activeDialog = null;
        }
    }

    close(timestamp) {
        if (this._closed) {
            return;
        }
        this._closed = true;
        this._cleanup();
        if (this._dialog) {
            if (this._destroyId) {
                this._dialog.disconnect(this._destroyId);
                this._destroyId = 0;
            }
            this._dialog.close(timestamp);
            this._dialog = null;
        }
    }
}

function _showBrutalEndSessionDialog(mode) {
    if (_activeDialog != null) {
        global.logWarning("BRUTALinux end session dialog already exists");
        return;
    }

    _activeDialog = new BrutalEndSessionDialog(mode);
    if (!_activeDialog.open()) {
        _activeDialog.close();
        _activeDialog = null;
        global.logWarning("Failed to open BRUTALinux end session dialog");
    }
}

function _closeBrutalEndSessionDialog() {
    if (_activeDialog == null) {
        return;
    }
    const dialog = _activeDialog;
    _activeDialog = null;
    dialog.close();
}

function init(_extensionMeta) {
    // Initialization handled dynamically in enable().
}

function enable() {
    if (_origShowEndSessionDialog === null) {
        _origShowEndSessionDialog = Main.showEndSessionDialog;
    }
    if (_origCloseEndSessionDialog === null) {
        _origCloseEndSessionDialog = Main.closeEndSessionDialog;
    }
    Main.showEndSessionDialog = _showBrutalEndSessionDialog;
    Main.closeEndSessionDialog = _closeBrutalEndSessionDialog;
}

function disable() {
    _closeBrutalEndSessionDialog();
    if (_origShowEndSessionDialog !== null) {
        Main.showEndSessionDialog = _origShowEndSessionDialog;
        _origShowEndSessionDialog = null;
    }
    if (_origCloseEndSessionDialog !== null) {
        Main.closeEndSessionDialog = _origCloseEndSessionDialog;
        _origCloseEndSessionDialog = null;
    }
}
