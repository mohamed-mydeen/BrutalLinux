// Pure in-memory clipboard history stores (never writes to disk).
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

var ImageHistoryStore = class ImageHistoryStore {
    constructor(maxItems = 5, ttlMs = 10 * 60 * 1000, clockFn = () => Date.now()) {
        this.maxItems = maxItems;
        this.ttlMs = ttlMs;
        this._clockFn = clockFn;
        this.enabled = true;
        this.items = [];
        this._nextId = 1;
    }

    setEnabled(enabled) {
        this.enabled = Boolean(enabled);
    }

    isEnabled() {
        return this.enabled;
    }

    pruneExpired(nowMs = this._clockFn()) {
        const before = this.items.length;
        this.items = this.items.filter((entry) => nowMs - entry.copiedAtMs < this.ttlMs);
        return this.items.length !== before;
    }

    getEarliestExpiryDelayMs(nowMs = this._clockFn()) {
        this.pruneExpired(nowMs);
        if (this.items.length === 0) {
            return null;
        }
        let earliest = Infinity;
        for (const entry of this.items) {
            const remaining = this.ttlMs - (nowMs - entry.copiedAtMs);
            if (remaining < earliest) {
                earliest = remaining;
            }
        }
        return Math.max(1000, earliest);
    }

    static isWithinBounds(width, height, byteLength = 0) {
        if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) {
            return false;
        }
        if (width > 4096 || height > 4096) {
            return false;
        }
        if (byteLength > 32 * 1024 * 1024) {
            return false;
        }
        return true;
    }

    static computeScaledDimensions(width, height, maxWidth, maxHeight) {
        if (width <= maxWidth && height <= maxHeight) {
            return { width, height };
        }
        const ratio = Math.min(maxWidth / width, maxHeight / height);
        return {
            width: Math.max(1, Math.round(width * ratio)),
            height: Math.max(1, Math.round(height * ratio)),
        };
    }

    add(imageEntry, nowMs = this._clockFn()) {
        this.pruneExpired(nowMs);
        if (!this.enabled || !imageEntry || !imageEntry.pixbuf) {
            return false;
        }
        const width = imageEntry.width;
        const height = imageEntry.height;
        const byteLength = imageEntry.byteLength || 0;
        if (!ImageHistoryStore.isWithinBounds(width, height, byteLength)) {
            return false;
        }

        const sig = imageEntry.signature || `${width}x${height}`;
        const existingIndex = this.items.findIndex((item) => item.signature === sig);
        if (existingIndex === 0) {
            this.items[0].copiedAtMs = nowMs;
            return false;
        }
        if (existingIndex > 0) {
            this.items.splice(existingIndex, 1);
        }

        this.items.unshift({
            id: this._nextId++,
            pixbuf: imageEntry.pixbuf,
            thumbPixbuf: imageEntry.thumbPixbuf || imageEntry.pixbuf,
            width,
            height,
            signature: sig,
            copiedAtMs: nowMs,
        });

        if (this.items.length > this.maxItems) {
            this.items.length = this.maxItems;
        }
        return true;
    }

    clear() {
        this.items = [];
    }

    getItems(nowMs = this._clockFn()) {
        this.pruneExpired(nowMs);
        return this.items.slice();
    }

    static formatImageLabel(entry, nowMs) {
        const remainingMs = Math.max(0, 10 * 60 * 1000 - (nowMs - entry.copiedAtMs));
        const minsLeft = Math.max(1, Math.ceil(remainingMs / 60000));
        return `${entry.width}×${entry.height} · ${minsLeft}m left`;
    }
};
