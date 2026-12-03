// Pure input validation, command argv builders, and output parsers (no shell strings).
var QuickSettingsHelper = class QuickSettingsHelper {
    static clampPercent(value, min = 0, max = 100) {
        if (typeof value !== "number" || !Number.isFinite(value)) {
            throw new TypeError("Percent value must be a finite number");
        }
        const rounded = Math.round(value);
        return Math.min(max, Math.max(min, rounded));
    }

    static fromSliderFraction(fraction, min = 0, max = 100) {
        if (typeof fraction !== "number" || !Number.isFinite(fraction)) {
            throw new TypeError("Slider fraction must be a finite number");
        }
        const bounded = Math.min(1, Math.max(0, fraction));
        return QuickSettingsHelper.clampPercent(bounded * 100, min, max);
    }

    static toSliderFraction(percent, min = 0, max = 100) {
        const clamped = QuickSettingsHelper.clampPercent(percent, min, max);
        return clamped / 100;
    }

    static buildVolumeGetArgs() {
        return ["pactl", "get-sink-volume", "@DEFAULT_SINK@"];
    }

    static buildMuteGetArgs() {
        return ["pactl", "get-sink-mute", "@DEFAULT_SINK@"];
    }

    static buildVolumeSetArgs(percent) {
        const safe = QuickSettingsHelper.clampPercent(percent, 0, 100);
        return ["pactl", "set-sink-volume", "@DEFAULT_SINK@", `${safe}%`];
    }

    static buildMuteSetArgs(muted) {
        if (typeof muted !== "boolean") {
            throw new TypeError("Muted flag must be boolean");
        }
        return ["pactl", "set-sink-mute", "@DEFAULT_SINK@", muted ? "1" : "0"];
    }

    static buildWifiGetArgs() {
        return ["nmcli", "radio", "wifi"];
    }

    static buildWifiActiveSsidArgs() {
        return ["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"];
    }

    static buildWifiSetArgs(enabled) {
        if (typeof enabled !== "boolean") {
            throw new TypeError("Wi-Fi enabled flag must be boolean");
        }
        return ["nmcli", "radio", "wifi", enabled ? "on" : "off"];
    }

    static buildWifiSettingsArgs() {
        return ["cinnamon-settings", "network"];
    }

    static buildBluetoothShowArgs() {
        return ["bluetoothctl", "show"];
    }

    static buildBluetoothPowerArgs(enabled) {
        if (typeof enabled !== "boolean") {
            throw new TypeError("Bluetooth enabled flag must be boolean");
        }
        return ["bluetoothctl", "power", enabled ? "on" : "off"];
    }

    static buildBluetoothSettingsArgs() {
        return ["cinnamon-settings", "bluetooth"];
    }

    static buildWarpinatorCheckArgs() {
        return ["pgrep", "-x", "warpinator"];
    }

    static buildWarpinatorLaunchArgs() {
        return ["warpinator"];
    }

    static buildDisplaySettingsArgs() {
        return ["cinnamon-settings", "display"];
    }

    static buildSoundSettingsArgs() {
        return ["cinnamon-settings", "sound"];
    }

    static buildXrandrMonitorsArgs() {
        return ["xrandr", "--listmonitors"];
    }

    static parseVolumePercent(stdout) {
        if (typeof stdout !== "string") {
            return null;
        }
        const match = stdout.match(/(\d{1,3})%/);
        if (!match) {
            return null;
        }
        return QuickSettingsHelper.clampPercent(Number(match[1]), 0, 100);
    }

    static parseMuteState(stdout) {
        if (typeof stdout !== "string") {
            return null;
        }
        const match = stdout.match(/Mute:\s*(yes|no)/i);
        if (!match) {
            return null;
        }
        return match[1].toLowerCase() === "yes";
    }

    static parseWifiEnabled(stdout) {
        if (typeof stdout !== "string") {
            return null;
        }
        const val = stdout.trim().toLowerCase();
        if (val === "enabled") {
            return true;
        }
        if (val === "disabled") {
            return false;
        }
        return null;
    }

    static parseActiveWifiSsid(stdout) {
        if (typeof stdout !== "string") {
            return null;
        }
        for (const line of stdout.split(/\r?\n/)) {
            if (line.startsWith("yes:")) {
                const ssid = line.slice(4).trim();
                return ssid.length > 0 ? ssid : null;
            }
        }
        return null;
    }

    static parseBluetoothPowered(stdout) {
        if (typeof stdout !== "string") {
            return null;
        }
        const match = stdout.match(/Powered:\s*(yes|no)/i);
        if (!match) {
            return null;
        }
        return match[1].toLowerCase() === "yes";
    }

    static parseMonitorCount(stdout) {
        if (typeof stdout !== "string") {
            return null;
        }
        const match = stdout.match(/Monitors:\s*(\d+)/i);
        if (!match) {
            return null;
        }
        return Number(match[1]);
    }

    static formatMediaTitle(title, fallback = "Music") {
        if (typeof title !== "string" || !title.trim()) {
            return fallback;
        }
        const clean = title.trim();
        return clean.length > 26 ? clean.slice(0, 25) + "…" : clean;
    }

    static normalizeAccentPreset(preset) {
        const valid = ["sea-blue", "lavender", "mint-green", "rose-pink", "amber", "graphite"];
        if (typeof preset === "string" && valid.includes(preset)) {
            return preset;
        }
        return "sea-blue";
    }
};
