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
assertEq(QuickSettingsHelper.parseActiveWifiSsid("no:Other\nyes:Home_2.4\n"), "Home_2.4", "parse active wifi ssid");
assertEq(QuickSettingsHelper.parseActiveWifiSsid("no:Other\n"), null, "inactive wifi ssid null");
assertEq(QuickSettingsHelper.parseBluetoothPowered("Controller 00:11\n\tPowered: yes\n"), true, "parse bt powered yes");
assertEq(QuickSettingsHelper.parseBluetoothPowered("Controller 00:11\n\tPowered: no\n"), false, "parse bt powered no");
assertEq(QuickSettingsHelper.parseBluetoothPowered("No default controller available"), null, "missing bt controller null");
assertEq(QuickSettingsHelper.parseMonitorCount("Monitors: 2\n 0: +*eDP-1\n 1: HDMI-1\n"), 2, "parse monitor count");
assertEq(QuickSettingsHelper.buildBluetoothPowerArgs(true).join(" "), "bluetoothctl power on", "bt on argv");
assertEq(QuickSettingsHelper.buildBluetoothPowerArgs(false).join(" "), "bluetoothctl power off", "bt off argv");
assertEq(QuickSettingsHelper.buildDisplaySettingsArgs().join(" "), "cinnamon-settings display", "display settings argv");
assertEq(QuickSettingsHelper.buildSoundSettingsArgs().join(" "), "cinnamon-settings sound", "sound settings argv");
assertEq(QuickSettingsHelper.buildPowerSettingsArgs().join(" "), "cinnamon-settings power", "power settings argv");
assertEq(QuickSettingsHelper.formatMediaTitle(""), "Music", "empty media fallback");
assertEq(QuickSettingsHelper.formatMediaTitle("Long Song Title Exceeding Limit"), "Long Song Title Exceeding…", "truncate long title");

// 6. Verify zero Neo-Brutalist styling and all 6 accent presets in Control Center
const qsCss = readText(`${appletDir}/stylesheet.css`);
assert(!qsCss.includes("#FFE600"), "quick settings stylesheet must not contain Neo-Brutalist yellow");
assert(qsCss.includes(".menu.macos-cc-menu"), "quick settings stylesheet must define macos-cc-menu");
const schema = JSON.parse(readText(`${appletDir}/settings-schema.json`));
assertEq(schema.accentPreset.default, "sea-blue", "default accent preset is sea-blue");
for (const preset of ["sea-blue", "lavender", "mint-green", "rose-pink", "amber", "graphite"]) {
    assertEq(QuickSettingsHelper.normalizeAccentPreset(preset), preset, `valid preset ${preset}`);
    assert(qsCss.includes(`.macos-cc-palette-${preset}`), `stylesheet defines ${preset}`);
}
assertEq(QuickSettingsHelper.normalizeAccentPreset("invalid"), "sea-blue", "invalid preset falls back to sea-blue");

// 7. Status strip visual selectors
assertEq(QuickSettingsHelper.formatBatteryPercent(55.4), "55%", "format battery percent");
assertEq(QuickSettingsHelper.formatBatteryPercent(NaN), null, "reject invalid battery percent");

const batDischarging = QuickSettingsHelper.selectBatteryVisual(55, 2, true);
assert(batDischarging.visible, "battery visible when present");
assertEq(batDischarging.iconName, "battery-level-50-symbolic", "55% discharging icon");
assertEq(batDischarging.label, "55%", "55% label");
assertEq(batDischarging.tone, "neutral", "55% tone");

const batCharging = QuickSettingsHelper.selectBatteryVisual(82, 1, true);
assertEq(batCharging.iconName, "battery-level-80-charging-symbolic", "82% charging icon");
assertEq(batCharging.tone, "charging", "charging tone");

const batLow = QuickSettingsHelper.selectBatteryVisual(12, 2, true);
assertEq(batLow.tone, "critical", "critical low battery tone");

const batAbsent = QuickSettingsHelper.selectBatteryVisual(0, 0, false);
assert(!batAbsent.visible, "hide battery indicator when absent");

const wifiConn = QuickSettingsHelper.selectWifiVisual(true, "Home_5G");
assert(wifiConn.active, "wifi active when connected");
assertEq(wifiConn.iconName, "network-wireless-signal-excellent-symbolic", "wifi connected icon");

const wifiOff = QuickSettingsHelper.selectWifiVisual(false, null);
assert(!wifiOff.active, "wifi inactive when off");
assertEq(wifiOff.iconName, "network-wireless-offline-symbolic", "wifi offline icon");

const btOn = QuickSettingsHelper.selectBluetoothVisual(true, true);
assert(btOn.visible && btOn.active, "bluetooth active state");
assertEq(btOn.iconName, "bluetooth-active-symbolic", "bluetooth on icon");

const btUnavailable = QuickSettingsHelper.selectBluetoothVisual(false, false);
assert(!btUnavailable.visible, "bluetooth hidden when unsupported");

assertEq(QuickSettingsHelper.selectVolumeVisual(75, false).iconName, "audio-volume-high-symbolic", "high volume icon");
assertEq(QuickSettingsHelper.selectVolumeVisual(50, false).iconName, "audio-volume-medium-symbolic", "medium volume icon");
assertEq(QuickSettingsHelper.selectVolumeVisual(20, false).iconName, "audio-volume-low-symbolic", "low volume icon");
assertEq(QuickSettingsHelper.selectVolumeVisual(80, true).iconName, "audio-volume-muted-symbolic", "muted volume icon");

const dndOn = QuickSettingsHelper.selectDndVisual(true);
assert(dndOn.active, "dnd active state");
assertEq(dndOn.iconName, "notifications-disabled-symbolic", "dnd on icon");
assert(!QuickSettingsHelper.selectDndVisual(false).active, "dnd inactive state");

print("OK: BRUTALinux Quick Settings tests passed.");
