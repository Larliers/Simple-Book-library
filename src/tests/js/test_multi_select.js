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
  window: { innerWidth: 1200, innerHeight: 800 },
  setTimeout: () => 1,
  clearTimeout() {},
  setInterval: () => 1,
  clearInterval() {},
};
vm.createContext(context);

const assertions = `
const refs = [1, 2, 3, 4, 5].map((id) => ({ sourcePage: "library", id: "book-" + id }));
configureResourceSelection("library", { mode: "grid_or_list", sort: "title_asc" }, refs);

assert.deepStrictEqual(
  updateResourceSelection(refs[1], {}).map((item) => item.id),
  ["book-2"]
);
assert.deepStrictEqual(
  updateResourceSelection(refs[3], { shiftKey: true }).map((item) => item.id),
  ["book-2", "book-3", "book-4"]
);
assert.deepStrictEqual(
  updateResourceSelection(refs[0], { ctrlKey: true }).map((item) => item.id),
  ["book-1", "book-2", "book-3", "book-4"]
);
assert.deepStrictEqual(
  updateResourceSelection(refs[4], { ctrlKey: true, shiftKey: true }).map((item) => item.id),
  ["book-1", "book-2", "book-3", "book-4", "book-5"]
);
assert.deepStrictEqual(
  updateResourceSelection(refs[2], { ctrlKey: true }).map((item) => item.id),
  ["book-1", "book-2", "book-4", "book-5"]
);
assert.deepStrictEqual(
  selectAllResourcesInScope().map((item) => item.id),
  ["book-1", "book-2", "book-3", "book-4", "book-5"]
);

clearResourceSelection();
syncResourceSelectionNodes = () => {};
renderResourceSelectionDetail = () => {};
handleResourceSelectionKeydown(refs[1], {
  key: " ", ctrlKey: true, preventDefault() {},
});
handleResourceSelectionKeydown(refs[3], {
  key: " ", shiftKey: true, preventDefault() {},
});
assert.deepStrictEqual(
  selectedResourceRefs().map((item) => item.id),
  ["book-2", "book-3", "book-4"]
);
clearResourceSelection();
let ctrlADefaultPrevented = false;
assert.strictEqual(handleShortcutKeydown({
  code: "KeyA", key: "a", ctrlKey: true, altKey: false, shiftKey: false, metaKey: false,
  repeat: false, target: null,
  preventDefault() { ctrlADefaultPrevented = true; }, stopPropagation() {},
}), true);
assert.strictEqual(ctrlADefaultPrevented, true);
assert.deepStrictEqual(
  selectedResourceRefs().map((item) => item.id),
  ["book-1", "book-2", "book-3", "book-4", "book-5"]
);

function selectionKeyEvent(code, extra) {
  return Object.assign({
    code, key: code === "KeyD" ? "d" : "a",
    ctrlKey: true, altKey: false, shiftKey: false, metaKey: false,
    repeat: false, target: null,
    preventDefault() { this.defaultPrevented = true; },
    stopPropagation() {},
    defaultPrevented: false,
  }, extra || {});
}

let detailRenders = 0;
renderResourceSelectionDetail = () => { detailRenders += 1; };
State.currentPage = "library";
State.selected.library = "book-1";
State.tagSelection = { sourcePage: "library", id: "book-1" };
const ctrlD = selectionKeyEvent("KeyD");
assert.strictEqual(handleShortcutKeydown(ctrlD), true);
assert.strictEqual(ctrlD.defaultPrevented, true);
assert.deepStrictEqual(selectedResourceRefs(), []);
assert.strictEqual(State.resourceSelection.order.length, 5, "Ctrl+D must keep the ordered scope");
assert.strictEqual(State.resourceSelection.anchorKey, "");
assert.strictEqual(State.resourceSelection.focusKey, "");
assert.strictEqual(State.selected.library, undefined);
assert.strictEqual(State.tagSelection, null);
assert.strictEqual(detailRenders, 1, "Ctrl+D must refresh the detail pane");

const ctrlDEmpty = selectionKeyEvent("KeyD");
assert.strictEqual(handleShortcutKeydown(ctrlDEmpty), true, "Ctrl+D still consumes the key when nothing is selected");
assert.strictEqual(ctrlDEmpty.defaultPrevented, true);
assert.strictEqual(detailRenders, 1, "an empty selection must not redraw the detail pane");

const ctrlAAgain = selectionKeyEvent("KeyA");
assert.strictEqual(handleShortcutKeydown(ctrlAAgain), true);
assert.deepStrictEqual(
  selectedResourceRefs().map((item) => item.id),
  ["book-1", "book-2", "book-3", "book-4", "book-5"]
);

clearResourceSelection();
updateResourceSelection(refs[0], {});
State.selected.library = "book-1";
const detailBeforeSingle = detailRenders;
const singleCtrlD = selectionKeyEvent("KeyD");
assert.strictEqual(handleShortcutKeydown(singleCtrlD), true);
assert.deepStrictEqual(selectedResourceRefs(), []);
assert.strictEqual(State.selected.library, undefined);
assert.strictEqual(detailRenders, detailBeforeSingle + 1, "clearing a single selection must return to the empty detail");

updateResourceSelection(refs[1], {});
const shifted = selectionKeyEvent("KeyD", { shiftKey: true });
const alted = selectionKeyEvent("KeyD", { altKey: true });
assert.strictEqual(handleShortcutKeydown(shifted), false);
assert.strictEqual(shifted.defaultPrevented, false);
assert.strictEqual(handleShortcutKeydown(alted), false);
assert.strictEqual(alted.defaultPrevented, false);
assert.deepStrictEqual(selectedResourceRefs().map((item) => item.id), ["book-2"]);

State.currentPage = TAG_MANAGER_PAGE;
State.tagDetail = { mode: "tag_detail", tag: "Hidden", items: refs };
State.tagCatalog = { mode: "tag_index", items: [] };
scheduleRenderPage = () => {};
renderDetailEmpty = () => {};
closeTagDetail();
let hiddenCtrlADefaultPrevented = false;
assert.strictEqual(handleShortcutKeydown({
  code: "KeyA", key: "a", ctrlKey: true, altKey: false, shiftKey: false, metaKey: false,
  repeat: false, target: null,
  preventDefault() { hiddenCtrlADefaultPrevented = true; }, stopPropagation() {},
}), false, "Ctrl+A must not reselect resources after leaving a tag detail");
assert.strictEqual(hiddenCtrlADefaultPrevented, false);
assert.strictEqual(State.resourceSelection.order.length, 0);
let hiddenCtrlDDefaultPrevented = false;
assert.strictEqual(handleShortcutKeydown({
  code: "KeyD", key: "d", ctrlKey: true, altKey: false, shiftKey: false, metaKey: false,
  repeat: false, target: null,
  preventDefault() { hiddenCtrlDDefaultPrevented = true; }, stopPropagation() {},
}), false, "Ctrl+D must not clear a hidden selection after leaving a tag detail");
assert.strictEqual(hiddenCtrlDDefaultPrevented, false);

configureResourceSelection("library", { mode: "grid_or_list", sort: "title_asc" }, refs);
selectAllResourcesInScope();
assert.strictEqual(selectedResourceRefs().length, 5, "same data scope must retain selection across Grid/List rendering");
configureResourceSelection("library", { mode: "grid_or_list", sort: "title_desc" }, refs.slice().reverse());
assert.strictEqual(selectedResourceRefs().length, 0, "sort changes must clear selection");

const mixed = [
  { sourcePage: "library", id: "same-id" },
  { sourcePage: "comic", id: "same-id" },
];
configureResourceSelection("tag_manager", { mode: "tag_detail", tag: "Mixed" }, mixed);
updateResourceSelection(mixed[0], {});
updateResourceSelection(mixed[1], { ctrlKey: true });
assert.deepStrictEqual(
  selectedResourceRefs().map((item) => item.sourcePage + ":" + item.id),
  ["library:same-id", "comic:same-id"]
);

console.log("MULTI_SELECT_BEHAVIOR_OK");
`;

vm.runInContext(fs.readFileSync(appPath, "utf8") + "\n" + assertions, context, { filename: appPath });
