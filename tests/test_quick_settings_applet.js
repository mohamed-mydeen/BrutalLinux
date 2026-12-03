const Gio = imports.gi.Gio;
const ByteArray = imports.byteArray;
const { QuickSettingsHelper } = imports.quickSettingsHelper;

function assert(cond, msg) {
    if (!cond) {
        throw new Error("Assertion failed: " + msg);
    }
}

function assertEq(actual, expected, msg) {
    if (actual !== expected) {
        throw new Error(`${msg}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
    }
}

function assertThrows(fn, msg) {
    let threw = false;
    try {
        fn();
    } catch (_e) {
        threw = true;
    }
    assert(threw, msg);
}

function readText(path) {
    const file = Gio.File.new_for_path(path);
    const [ok, contents] = file.load_contents(null);
    assert(ok, "Failed to read " + path);
    return ByteArray.toString(contents);
}

// 1. Metadata check
const appletDir = "applets/brutal-quick-settings@brutalinux";
const metadata = JSON.parse(readText(`${appletDir}/metadata.json`));
assertEq(metadata.uuid, "brutal-quick-settings@brutalinux", "metadata uuid");
assert(metadata.name && metadata.description, "metadata name & description");

// 2. JS syntax check on applet files
if (typeof Reflect !== "undefined" && typeof Reflect.parse === "function") {
    Reflect.parse(readText(`${appletDir}/quickSettingsHelper.js`));
    Reflect.parse(readText(`${appletDir}/applet.js`));
}

// 3. Input validation & clamping
assertEq(QuickSettingsHelper.clampPercent(54.6), 55, "round finite number");
assertEq(QuickSettingsHelper.clampPercent(-10, 0, 100), 0, "clamp low");
assertEq(QuickSettingsHelper.clampPercent(150, 0, 100), 100, "clamp high");
assertEq(QuickSettingsHelper.clampPercent(1, 5, 100), 5, "brightness floor");
assertThrows(() => QuickSettingsHelper.clampPercent(NaN), "reject NaN");
assertThrows(() => QuickSettingsHelper.clampPercent(Infinity), "reject Infinity");
assertThrows(() => QuickSettingsHelper.clampPercent("50"), "reject string");

assertEq(QuickSettingsHelper.fromSliderFraction(0.75, 0, 100), 75, "slider to percent");
assertEq(QuickSettingsHelper.fromSliderFraction(0.0, 5, 100), 5, "slider brightness floor");
assertEq(QuickSettingsHelper.toSliderFraction(80, 0, 100), 0.8, "percent to slider");
assertThrows(() => QuickSettingsHelper.fromSliderFraction("0.5"), "reject non-number slider");

// 4. Safe argv command builders
assertEq(
    QuickSettingsHelper.buildVolumeSetArgs(65).join(" "),
    "pactl set-sink-volume @DEFAULT_SINK@ 65%",
    "volume set argv"
);
assertEq(
    QuickSettingsHelper.buildMuteSetArgs(true).join(" "),
    "pactl set-sink-mute @DEFAULT_SINK@ 1",
    "mute on argv"
);
assertEq(
    QuickSettingsHelper.buildWifiSetArgs(false).join(" "),
    "nmcli radio wifi off",
    "wifi off argv"
);
assertEq(
    QuickSettingsHelper.buildWifiSettingsArgs().join(" "),
    "cinnamon-settings network",
    "wifi settings argv"
);
assertThrows(() => QuickSettingsHelper.buildMuteSetArgs("1"), "reject non-boolean mute");
assertThrows(() => QuickSettingsHelper.buildWifiSetArgs(1), "reject non-boolean wifi");

// 5. Output parsers
assertEq(
    QuickSettingsHelper.parseVolumePercent("Volume: front-left: 42600 /  65% / -11.20 dB"),
    65,
    "parse pactl volume"
);
assertEq(QuickSettingsHelper.parseVolumePercent("Volume: front-left: 150%"), 100, "clamp parsed volume");
assertEq(QuickSettingsHelper.parseVolumePercent("invalid"), null, "invalid volume returns null");
assertEq(QuickSettingsHelper.parseMuteState("Mute: yes\n"), true, "parse mute yes");
assertEq(QuickSettingsHelper.parseMuteState("Mute: no\n"), false, "parse mute no");
assertEq(QuickSettingsHelper.parseWifiEnabled("enabled\n"), true, "parse wifi enabled");
assertEq(QuickSettingsHelper.parseWifiEnabled("disabled\n"), false, "parse wifi disabled");
assertEq(QuickSettingsHelper.parseWifiEnabled("unknown"), null, "invalid wifi returns null");

print("OK: BRUTALinux Quick Settings tests passed.");
