// Pure helpers for BRUTALinux macOS-style EndSessionDialog (unit-testable in CJS).

var DialogMode = Object.freeze({
    REBOOT: 0,
    SHUTDOWN: 1,
    LOGOUT: 2,
});

var EndSessionHelper = class EndSessionHelper {
    static normalizeMode(mode) {
        if (mode === DialogMode.REBOOT || mode === DialogMode.SHUTDOWN || mode === DialogMode.LOGOUT) {
            return mode;
        }
        return DialogMode.SHUTDOWN;
    }

    static getModeMeta(mode) {
        const safeMode = EndSessionHelper.normalizeMode(mode);
        switch (safeMode) {
            case DialogMode.REBOOT:
                return {
                    mode: DialogMode.REBOOT,
                    iconName: "system-reboot-symbolic",
                    badgeClass: "brutal-end-session-badge-warning",
                    title: "Are you sure you want to restart your computer now?",
                    staticSubtitle: "Save any unsaved documents before restarting your computer.",
                    primaryLabel: "Restart",
                };
            case DialogMode.LOGOUT:
                return {
                    mode: DialogMode.LOGOUT,
                    iconName: "system-log-out-symbolic",
                    badgeClass: "brutal-end-session-badge-info",
                    title: "Are you sure you want to log out now?",
                    staticSubtitle: "Any unsaved changes in open applications may be lost.",
                    primaryLabel: "Log Out",
                };
            case DialogMode.SHUTDOWN:
            default:
                return {
                    mode: DialogMode.SHUTDOWN,
                    iconName: "system-shutdown-symbolic",
                    badgeClass: "brutal-end-session-badge-danger",
                    title: "Are you sure you want to shut down your computer now?",
                    staticSubtitle: "You can put your computer to sleep or cancel to keep working.",
                    primaryLabel: "Shut Down",
                };
        }
    }

    static formatCountdown(mode, seconds) {
        const safeMode = EndSessionHelper.normalizeMode(mode);
        const safeSeconds = Math.max(0, Math.floor(Number.isFinite(seconds) ? seconds : 0));
        const unit = safeSeconds === 1 ? "second" : "seconds";
        switch (safeMode) {
            case DialogMode.REBOOT:
                return `If you do nothing, the system will restart automatically in ${safeSeconds} ${unit}.`;
            case DialogMode.LOGOUT:
                return `If you do nothing, you will be logged out automatically in ${safeSeconds} ${unit}.`;
            case DialogMode.SHUTDOWN:
            default:
                return `If you do nothing, the system will shut down automatically in ${safeSeconds} ${unit}.`;
        }
    }

    static buildActionSpecs(mode, caps) {
        const safeMode = EndSessionHelper.normalizeMode(mode);
        const c = caps || {};
        const actions = [];

        if (safeMode === DialogMode.SHUTDOWN) {
            if (c.canSuspend) {
                actions.push({ id: "suspend", label: "Sleep", group: "secondary", isDefault: false, isDestructive: false });
            }
            if (c.canHibernate) {
                actions.push({ id: "hibernate", label: "Hibernate", group: "secondary", isDefault: false, isDestructive: false });
            }
            if (c.canRestart) {
                actions.push({ id: "restart", label: "Restart", group: "secondary", isDefault: false, isDestructive: false });
            }
            actions.push({ id: "cancel", label: "Cancel", group: "primary", isDefault: false, isDestructive: false });
            if (c.canStop) {
                actions.push({ id: "shutdown", label: "Shut Down", group: "primary", isDefault: true, isDestructive: true });
            }
            return actions;
        }

        if (safeMode === DialogMode.REBOOT) {
            if (!c.canRestart) {
                return [];
            }
            actions.push({ id: "cancel", label: "Cancel", group: "primary", isDefault: false, isDestructive: false });
            actions.push({ id: "restart", label: "Restart", group: "primary", isDefault: true, isDestructive: true });
            return actions;
        }

        // DialogMode.LOGOUT
        if (c.canSwitchUser) {
            actions.push({ id: "switch-user", label: "Switch User", group: "secondary", isDefault: false, isDestructive: false });
        }
        actions.push({ id: "cancel", label: "Cancel", group: "primary", isDefault: false, isDestructive: false });
        actions.push({ id: "logout", label: "Log Out", group: "primary", isDefault: true, isDestructive: true });
        return actions;
    }

    static normalizeInhibitors(rawList) {
        if (!Array.isArray(rawList)) {
            return [];
        }
        const items = [];
        for (const entry of rawList) {
            if (!Array.isArray(entry) || entry.length < 3) {
                continue;
            }
            const [nameStr, giconStr, reasonStr] = entry;
            const name = !nameStr || nameStr === "none" ? "Unknown Application" : String(nameStr);
            const iconName = !giconStr || giconStr === "none" ? "application-x-executable" : String(giconStr);
            const reason = reasonStr ? String(reasonStr) : "Busy or has unsaved changes";
            items.push({ name, iconName, reason });
        }
        return items;
    }
};
