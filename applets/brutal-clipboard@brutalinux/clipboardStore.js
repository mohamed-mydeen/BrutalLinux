// Pure in-memory clipboard history store (never writes to disk).
var ClipboardStore = class ClipboardStore {
    constructor(maxItems = 20) {
        this.maxItems = maxItems;
        this.enabled = true;
        this.items = [];
    }

    setEnabled(enabled) {
        this.enabled = Boolean(enabled);
    }

    isEnabled() {
        return this.enabled;
    }

    add(text) {
        if (!this.enabled || typeof text !== "string") {
            return false;
        }
        if (text.trim().length === 0) {
            return false;
        }

        const existingIndex = this.items.indexOf(text);
        if (existingIndex === 0) {
            return false;
        }
        if (existingIndex > 0) {
            this.items.splice(existingIndex, 1);
        }

        this.items.unshift(text);
        if (this.items.length > this.maxItems) {
            this.items.length = this.maxItems;
        }
        return true;
    }

    clear() {
        this.items = [];
    }

    getItems() {
        return this.items.slice();
    }

    static formatPreview(text, maxLen = 48) {
        const compact = String(text).replace(/\s+/g, " ").trim();
        if (compact.length <= maxLen) {
            return compact;
        }
        return compact.slice(0, maxLen - 3) + "...";
    }
};
