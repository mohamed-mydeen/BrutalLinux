const Gio = imports.gi.Gio;
const ByteArray = imports.byteArray;
const { ClipboardStore } = imports.clipboardStore;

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

function readText(path) {
    const file = Gio.File.new_for_path(path);
    const [ok, contents] = file.load_contents(null);
    assert(ok, "Failed to read " + path);
    return ByteArray.toString(contents);
}

// 1. Metadata check
const appletDir = "applets/brutal-clipboard@brutalinux";
const metadata = JSON.parse(readText(`${appletDir}/metadata.json`));
assertEq(metadata.uuid, "brutal-clipboard@brutalinux", "metadata uuid");
assert(metadata.name && metadata.description, "metadata name & description");

// 2. JS syntax check on applet files (if Reflect.parse is available)
if (typeof Reflect !== "undefined" && typeof Reflect.parse === "function") {
    Reflect.parse(readText(`${appletDir}/clipboardStore.js`));
    Reflect.parse(readText(`${appletDir}/applet.js`));
}

// 3. ClipboardStore unit tests
const store = new ClipboardStore(3);
assertEq(store.isEnabled(), true, "enabled by default");

assertEq(store.add(""), false, "ignore empty string");
assertEq(store.add("   \n\t "), false, "ignore whitespace-only string");
assertEq(store.add(null), false, "ignore null");

assertEq(store.add("first"), true, "add first");
assertEq(store.add("second"), true, "add second");
assertEq(store.add("second"), false, "ignore immediate duplicate");
assertEq(store.getItems().join(","), "second,first", "order after add");

// Duplicate earlier item moves it to top without duplicating
assertEq(store.add("first"), true, "move duplicate to top");
assertEq(store.getItems().join(","), "first,second", "no duplicate created");

// Evict oldest past maxItems
assertEq(store.add("third"), true, "add third");
assertEq(store.add("fourth"), true, "add fourth");
assertEq(store.getItems().join(","), "fourth,third,first", "maxItems cap enforced");

// Enable/Disable toggle
store.setEnabled(false);
assertEq(store.isEnabled(), false, "disabled");
assertEq(store.add("ignored"), false, "ignore new copy while disabled");
assertEq(store.getItems().join(","), "fourth,third,first", "items preserved when paused");

store.setEnabled(true);
assertEq(store.add("fifth"), true, "accept copy after re-enable");

// Clear history
store.clear();
assertEq(store.getItems().length, 0, "clear removes all items");

// Preview formatting
assertEq(ClipboardStore.formatPreview("  hello\n\tworld  "), "hello world", "collapse whitespace");
assertEq(ClipboardStore.formatPreview("a".repeat(60), 10), "aaaaaaa...", "truncate long text");

// Local memory-only check (no file writes in clipboardStore.js)
const storeSrc = readText(`${appletDir}/clipboardStore.js`);
assert(!storeSrc.includes("replace_contents") && !storeSrc.includes("make_directory"), "no disk persistence in store");

print("OK: BRUTALinux Clipboard History tests passed.");
