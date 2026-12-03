const { DialogMode, EndSessionHelper } = imports.endSessionHelper;

function assert(cond, msg) {
    if (!cond) {
        throw new Error("Assertion failed: " + msg);
    }
}

function assertEqual(actual, expected, msg) {
    if (actual !== expected) {
        throw new Error(`${msg}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
    }
}

// 1. Mode normalization & metadata
assertEqual(EndSessionHelper.normalizeMode(DialogMode.REBOOT), DialogMode.REBOOT, "REBOOT preserved");
assertEqual(EndSessionHelper.normalizeMode(DialogMode.SHUTDOWN), DialogMode.SHUTDOWN, "SHUTDOWN preserved");
assertEqual(EndSessionHelper.normalizeMode(DialogMode.LOGOUT), DialogMode.LOGOUT, "LOGOUT preserved");
assertEqual(EndSessionHelper.normalizeMode(99), DialogMode.SHUTDOWN, "unknown mode falls back to SHUTDOWN");

const shutdownMeta = EndSessionHelper.getModeMeta(DialogMode.SHUTDOWN);
assertEqual(shutdownMeta.primaryLabel, "Shut Down", "shutdown primary label");
assert(shutdownMeta.title.includes("shut down"), "shutdown title wording");

const rebootMeta = EndSessionHelper.getModeMeta(DialogMode.REBOOT);
assertEqual(rebootMeta.primaryLabel, "Restart", "reboot primary label");

const logoutMeta = EndSessionHelper.getModeMeta(DialogMode.LOGOUT);
assertEqual(logoutMeta.primaryLabel, "Log Out", "logout primary label");

// 2. Countdown formatting (singular & plural + floor clamping)
assertEqual(
    EndSessionHelper.formatCountdown(DialogMode.SHUTDOWN, 1),
    "If you do nothing, the system will shut down automatically in 1 second.",
    "singular second wording"
);
assertEqual(
    EndSessionHelper.formatCountdown(DialogMode.SHUTDOWN, 60),
    "If you do nothing, the system will shut down automatically in 60 seconds.",
    "plural seconds wording"
);
assertEqual(
    EndSessionHelper.formatCountdown(DialogMode.REBOOT, -5),
    "If you do nothing, the system will restart automatically in 0 seconds.",
    "negative seconds clamped to 0"
);

// 3. Action specs per dialog mode & capabilities
const shutdownSpecs = EndSessionHelper.buildActionSpecs(DialogMode.SHUTDOWN, {
    canStop: true,
    canRestart: true,
    canSuspend: true,
    canHibernate: false,
});
assertEqual(
    shutdownSpecs.map((s) => s.id).join(","),
    "suspend,restart,cancel,shutdown",
    "macOS shutdown button ordering without hibernate"
);
assert(shutdownSpecs[3].isDefault && shutdownSpecs[3].isDestructive, "shutdown is default destructive");

const shutdownWithHibernate = EndSessionHelper.buildActionSpecs(DialogMode.SHUTDOWN, {
    canStop: true,
    canRestart: true,
    canSuspend: true,
    canHibernate: true,
});
assertEqual(
    shutdownWithHibernate.map((s) => s.id).join(","),
    "suspend,hibernate,restart,cancel,shutdown",
    "shutdown includes hibernate when supported"
);

const rebootBlocked = EndSessionHelper.buildActionSpecs(DialogMode.REBOOT, { canRestart: false });
assertEqual(rebootBlocked.length, 0, "reboot returns empty when disallowed");

const logoutSpecs = EndSessionHelper.buildActionSpecs(DialogMode.LOGOUT, { canSwitchUser: true });
assertEqual(
    logoutSpecs.map((s) => s.id).join(","),
    "switch-user,cancel,logout",
    "logout includes switch user when available"
);

// 4. Inhibitor normalization
const inhibitors = EndSessionHelper.normalizeInhibitors([
    ["none", "none", ""],
    ["firefox", "firefox", "Playing media"],
    "invalid",
]);
assertEqual(inhibitors.length, 2, "filters malformed inhibitor entries");
assertEqual(inhibitors[0].name, "Unknown Application", "fallback app name");
assertEqual(inhibitors[0].iconName, "application-x-executable", "fallback app icon");
assertEqual(inhibitors[1].name, "firefox", "valid app name preserved");
assertEqual(inhibitors[1].reason, "Playing media", "valid reason preserved");

print("OK: EndSessionHelper unit tests passed (4/4 suites).");
