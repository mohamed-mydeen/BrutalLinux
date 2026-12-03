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
        return QuickSettingsHelper.clampPercent(fraction * 100, min, max);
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

    static buildWifiSetArgs(enabled) {
        if (typeof enabled !== "boolean") {
            throw new TypeError("Wi-Fi enabled flag must be boolean");
        }
        return ["nmcli", "radio", "wifi", enabled ? "on" : "off"];
    }

    static buildWifiSettingsArgs() {
        return ["cinnamon-settings", "network"];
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
};
