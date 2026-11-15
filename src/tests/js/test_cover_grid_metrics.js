"use strict";

const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

const appPath = process.argv[2];
if (!appPath) throw new Error("app.js path is required");

const document = {
  activeElement: null,
  addEventListener() {},
  getElementById() { return null; },
  querySelectorAll() { return []; },
};

const context = {
  assert,
  console,
  document,
  window: { innerWidth: 1920, innerHeight: 1080 },
  setTimeout: () => 1,
  clearTimeout() {},
  setInterval: () => 1,
  clearInterval() {},
};
vm.createContext(context);

const assertions = `
// Content-area widths measured from the app-shell clamp() columns at 100% zoom.
const AREA = { w1920: 1258, w2560: 1762, w3840: 2954 };

State.settings = { gridColumns: 0, cardSpacing: 18 };
for (const [label, width] of Object.entries(AREA)) {
  const m = measureCoverGridMetrics(width, false);
  assert.ok(m.cardWidth >= 160 && m.cardWidth <= 240, label + " auto card width " + m.cardWidth);
  assert.strictEqual(m.capped, false, label + " auto layout fills the row");
  assert.strictEqual(m.gap, 18);
}
assert.strictEqual(measureCoverGridMetrics(AREA.w1920, false).cols, 5);
assert.strictEqual(measureCoverGridMetrics(AREA.w3840, false).cols, 12);

State.settings = { gridColumns: 6, cardSpacing: 18 };
const fixedWide = measureCoverGridMetrics(AREA.w3840, false);
assert.strictEqual(fixedWide.cols, 6);
assert.strictEqual(fixedWide.cardWidth, 240, "fixed columns are capped at the max card width");
assert.strictEqual(fixedWide.capped, true);

State.settings = { gridColumns: 12, cardSpacing: 18 };
const fixedNarrow = measureCoverGridMetrics(AREA.w1920, false);
assert.ok(fixedNarrow.cols < 12 && fixedNarrow.cardWidth >= 100, "min card width still limits columns");

State.settings = { gridColumns: 0, cardSpacing: 22 };
const spaced = measureCoverGridMetrics(AREA.w1920, true);
assert.strictEqual(spaced.gap, 22);
assert.strictEqual(spaced.rowHeight, spaced.cardWidth * 1.5 + 22 + 48);

State.settings = { gridColumns: 9, cardSpacing: "x" };
const fallback = measureCoverGridMetrics(AREA.w1920, false);
assert.strictEqual(fallback.gap, 18);
assert.strictEqual(fallback.cols, 5, "unknown column values fall back to auto");

// 4K at 200% Windows scaling: 1920 CSS px wide, covers must not exceed 360 device px.
window.devicePixelRatio = 2;
State.settings = { gridColumns: 0, cardSpacing: 18 };
const hiDpi = measureCoverGridMetrics(AREA.w1920, false);
assert.strictEqual(hiDpi.cols, 7);
assert.ok(hiDpi.cardWidth * 2 <= 360, "device px width " + hiDpi.cardWidth * 2);
State.settings = { gridColumns: 4, cardSpacing: 18 };
const hiDpiFixed = measureCoverGridMetrics(AREA.w1920, false);
assert.strictEqual(hiDpiFixed.cardWidth, 180);
assert.strictEqual(hiDpiFixed.capped, true);
window.devicePixelRatio = 1.25;
State.settings = { gridColumns: 0, cardSpacing: 18 };
assert.ok(measureCoverGridMetrics(AREA.w1920, false).cardWidth <= 240, "low DPR keeps the 240 cap");
window.devicePixelRatio = 1;

assert.strictEqual(formatZoomPercent(1), "100%");
assert.strictEqual(formatZoomPercent(1.25), "125%");
assert.strictEqual(formatZoomPercent(0.6667), "67%");

console.log("COVER_GRID_METRICS_OK");
`;

vm.runInContext(fs.readFileSync(appPath, "utf8") + "\n" + assertions, context, { filename: appPath });
