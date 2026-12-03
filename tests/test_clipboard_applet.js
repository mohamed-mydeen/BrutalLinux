const Gio = imports.gi.Gio;
const ByteArray = imports.byteArray;
const { ClipboardStore, ImageHistoryStore } = imports.clipboardStore;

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

// 1. Metadata & settings schema check
const appletDir = "applets/brutal-clipboard@brutalinux";
const metadata = JSON.parse(readText(`${appletDir}/metadata.json`));
assertEq(metadata.uuid, "brutal-clipboard@brutalinux", "metadata uuid");
assert(metadata.name && metadata.description, "metadata name & description");
const schema = JSON.parse(readText(`${appletDir}/settings-schema.json`));
assertEq(schema.enableImageHistory.type, "checkbox", "optional image toggle setting");

// 2. JS syntax check on applet files (if Reflect.parse is available)
if (typeof Reflect !== "undefined" && typeof Reflect.parse === "function") {
    Reflect.parse(readText(`${appletDir}/clipboardStore.js`));
    Reflect.parse(readText(`${appletDir}/applet.js`));
}

// 3. ClipboardStore unit tests (text behavior preserved)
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

// 4. ImageHistoryStore unit tests (cap 5, 10-min expiry, bounds, memory-only)
let fakeNow = 1000000;
const imgStore = new ImageHistoryStore(5, 10 * 60 * 1000, () => fakeNow);
const dummyPixbuf = { fake: true };

// Reject oversized dimensions & buffers
assertEq(ImageHistoryStore.isWithinBounds(5000, 100, 100), false, "reject width > 4096");
assertEq(ImageHistoryStore.isWithinBounds(100, 5000, 100), false, "reject height > 4096");
assertEq(ImageHistoryStore.isWithinBounds(1000, 1000, 40 * 1024 * 1024), false, "reject buffer > 32MiB");
assertEq(ImageHistoryStore.isWithinBounds(1920, 1080, 8 * 1024 * 1024), true, "accept normal HD image");

const scaled = ImageHistoryStore.computeScaledDimensions(3840, 2160, 1920, 1080);
assertEq(`${scaled.width}x${scaled.height}`, "1920x1080", "downscale 4K proportionally");

// Add 6 images -> keeps latest 5, evicts oldest (img1)
for (let i = 1; i <= 6; i++) {
    fakeNow += 1000;
    assertEq(
        imgStore.add({ pixbuf: dummyPixbuf, width: 100 * i, height: 80, signature: `img-${i}` }),
        true,
        `add img-${i}`
    );
}
assertEq(
    imgStore.getItems().map((e) => e.signature).join(","),
    "img-6,img-5,img-4,img-3,img-2",
    "6th image evicts oldest and preserves latest 5"
);

// Reject duplicate head image
assertEq(
    imgStore.add({ pixbuf: dummyPixbuf, width: 600, height: 80, signature: "img-6" }),
    false,
    "ignore immediate duplicate image"
);

// 10-minute automatic expiration
const ttlTestStore = new ImageHistoryStore(5, 10 * 60 * 1000, () => fakeNow);
fakeNow = 0;
assertEq(ttlTestStore.add({ pixbuf: dummyPixbuf, width: 320, height: 240, signature: "a" }, 0), true, "add at t=0");
assertEq(ttlTestStore.add({ pixbuf: dummyPixbuf, width: 320, height: 240, signature: "b" }, 5 * 60 * 1000), true, "add at t=5m");
fakeNow = 10 * 60 * 1000 + 1;
assertEq(
    ttlTestStore.getItems().map((e) => e.signature).join(","),
    "b",
    "image copied at t=0 expires after 10 minutes while t=5m stays"
);

// Clear All image history
imgStore.clear();
assertEq(imgStore.getItems().length, 0, "clear removes all images");

// Local memory-only check (no file writes in store or applet)
const storeSrc = readText(`${appletDir}/clipboardStore.js`);
const appletSrc = readText(`${appletDir}/applet.js`);
assert(!storeSrc.includes("replace_contents") && !storeSrc.includes("make_directory"), "no disk persistence in store");
assert(!appletSrc.includes("savev") && !appletSrc.includes("replace_contents"), "no image disk persistence in applet");

print("OK: BRUTALinux Clipboard History tests passed.");
