"use strict";

const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

const appPath = process.argv[2];
if (!appPath) throw new Error("app.js path is required");

class FakeNode {
  constructor(tag) {
    this.tagName = String(tag || "div").toUpperCase();
    this.children = [];
    this.listeners = {};
    this.style = { setProperty() {} };
    this.value = "";
    this._classes = new Set();
    this.classList = {
      add: (...names) => names.forEach((name) => this._classes.add(name)),
      remove: (...names) => names.forEach((name) => this._classes.delete(name)),
      contains: (name) => this._classes.has(name),
      toggle: (name, force) => {
        const on = force === undefined ? !this._classes.has(name) : Boolean(force);
        if (on) this._classes.add(name); else this._classes.delete(name);
        return on;
      },
    };
  }
  set className(value) { this._classes = new Set(String(value || "").split(/\s+/).filter(Boolean)); }
  get className() { return Array.from(this._classes).join(" "); }
  get firstChild() { return this.children[0] || null; }
  appendChild(child) {
    if (child.isFragment) {
      child.children.splice(0).forEach((node) => this.appendChild(node));
      return child;
    }
    this.children.push(child);
    child.parentNode = this;
    return child;
  }
  setAttribute(name, value) { this[name] = value; }
  // Rows are laid out with a fixed geometry so stride measurement can be asserted.
  getBoundingClientRect() {
    const index = this.parentNode ? this.parentNode.children.indexOf(this) : 0;
    return { top: index * FakeNode.rowStride, height: FakeNode.rowStride - 8 };
  }
  removeChild(child) { this.children.splice(this.children.indexOf(child), 1); return child; }
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  contains(node) { return node === this || this.children.some((child) => child.contains(node)); }
  focus() {}
  select() {}
}
FakeNode.rowStride = 66;

const nodes = {};
const document = {
  activeElement: null,
  addEventListener() {},
  getElementById(id) { return nodes[id] || (nodes[id] = new FakeNode("div")); },
  createElement(tag) { return new FakeNode(tag); },
  createDocumentFragment() { const node = new FakeNode("fragment"); node.isFragment = true; return node; },
  querySelectorAll() { return []; },
  documentElement: { style: { setProperty() {} } },
};

const context = {
  assert,
  console,
  FakeNode,
  nodes,
  document,
  window: { innerWidth: 1920, innerHeight: 1080 },
  setTimeout: () => 1,
  clearTimeout() {},
  setInterval: () => 1,
  clearInterval() {},
};
vm.createContext(context);

const assertions = `
const realLoadCurrentTagPage = loadCurrentTagPage;
const calls = { render: 0, detail: 0, empty: 0, tagLoad: 0 };
scheduleRenderPage = () => { calls.render += 1; };
refreshDetailIfSelected = () => { calls.detail += 1; };
renderDetailEmpty = () => { calls.empty += 1; };
loadCurrentTagPage = () => { calls.tagLoad += 1; };
function resetCalls() { for (const key of Object.keys(calls)) calls[key] = 0; }

// ---- OPT-1: partial pushes merge and leave untouched pages alone ----
const libraryPage = { mode: "grid_or_list", items: [{ id: "a" }, { id: "b" }] };
const comicPage = { mode: "comic", items: [{ id: "c" }] };
State.pages = { library: libraryPage, comic: comicPage, collections: { mode: "collections", items: [] } };
State.currentPage = "comic";
State.selected = { comic: "c" };

handleResourcesChanged(JSON.stringify({
  partial: true,
  pages: { library: { mode: "grid_or_list", items: [{ id: "a" }] }, collections: { mode: "collections", items: [] } },
  recommendationsInvalidated: false,
  tagCatalogInvalidated: false,
}));
assert.strictEqual(State.pages.comic, comicPage, "partial push keeps pages it does not carry");
assert.deepStrictEqual(State.pages.library.items.map((i) => i.id), ["a"]);
assert.strictEqual(calls.render, 0, "untouched current page is not re-rendered");
assert.strictEqual(State.selected.comic, "c", "selection on untouched page is kept");
assert.strictEqual(calls.detail, 1, "detail still refreshes so tag/favorite edits show");

resetCalls();
State.currentPage = "library";
State.selected = { library: "b" };
handleResourcesChanged(JSON.stringify({
  partial: true,
  pages: { library: { mode: "grid_or_list", items: [{ id: "a" }] } },
}));
assert.strictEqual(calls.render, 1, "touched current page re-renders");
assert.strictEqual(State.selected.library, undefined, "stale selection on touched page is cleared");

// Partial push on the current page keeps single and multi selection (OPT-1 acceptance).
{
  const libItems = (ids) => ({ mode: "grid_or_list", items: ids.map((id) => ({ id })) });
  let batchPanels = 0;
  const realBatchPanel = renderBatchSelectionPanel;
  renderBatchSelectionPanel = () => { batchPanels += 1; };
  State.pages.library = libItems(["a", "b", "c"]);
  State.searchQueries = {};
  configureResourceSelection("library", State.pages.library, ["a", "b", "c"].map((id) => resourceRefForPage("library", { id })));
  updateResourceSelection(resourceRefForPage("library", { id: "b" }), {});
  State.selected = { library: "b" };
  resetCalls();
  handleResourcesChanged(JSON.stringify({ partial: true, pages: { library: libItems(["a", "b", "c"]) } }));
  assert.strictEqual(selectedResourceRefs().map((ref) => ref.id).join(), "b", "single selection survives a tag edit");
  assert.strictEqual(State.selected.library, "b");
  assert.strictEqual(calls.detail, 1, "detail is refreshed for the kept selection");

  updateResourceSelection(resourceRefForPage("library", { id: "c" }), { ctrlKey: true });
  resetCalls();
  handleResourcesChanged(JSON.stringify({ partial: true, pages: { library: libItems(["a", "b", "c"]) } }));
  assert.strictEqual(selectedResourceRefs().length, 2, "multi selection survives");
  assert.strictEqual(batchPanels, 1, "batch panel is re-rendered");
  assert.strictEqual(calls.detail, 0);

  handleResourcesChanged(JSON.stringify({ partial: true, pages: { library: libItems(["a"]) } }));
  assert.strictEqual(selectedResourceRefs().length, 0, "refs that left the page drop out");
  assert.strictEqual(State.selected.library, undefined);
  renderBatchSelectionPanel = realBatchPanel;
  const toastStack = document.getElementById("toastStack");
  if (toastStack) toastStack.children.splice(0);
}

// Re-mount restores scroll even though the emptied area clamps scrollTop until spacers are sized.
{
  requestAnimationFrame = () => 1;
  cancelAnimationFrame = () => {};
  let contentHeight = 0;
  const area = {
    _top: 0,
    clientHeight: 500,
    get scrollTop() { return this._top; },
    set scrollTop(v) { this._top = Math.max(0, Math.min(v, contentHeight - this.clientHeight)); },
    addEventListener() {},
    removeEventListener() {},
  };
  State.scrollPos = { library: 1500 };
  State.renderGen = 9;
  attachVirtualWindow(area, 9, "library", () => { contentHeight = 4000; });
  assert.strictEqual(area.scrollTop, 1500, "saved scroll is restored after the first sync sizes the content");
}

resetCalls();
State.currentPage = "tag_manager";
handleResourcesChanged(JSON.stringify({
  partial: true,
  pages: { library: { mode: "grid_or_list", items: [] } },
  tagCatalogInvalidated: true,
}));
assert.strictEqual(calls.tagLoad, 1, "tag page reloads on invalidation even when not in the partial set");
assert.strictEqual(calls.render, 0);

resetCalls();
State.currentPage = "library";
handleResourcesChanged(JSON.stringify({ pages: { library: { mode: "grid_or_list", items: [] } } }));
assert.strictEqual(State.pages.comic, undefined, "full push still replaces every page");
assert.strictEqual(calls.render, 1);

// ---- D-1: comic covers retry coverFallback once before the placeholder ----
const replaced = [];
const fakeImg = { replaceWith(node) { replaced.push(node); } };
const realElem = elem;
elem = (tag, cls) => (tag === "img" ? fakeImg : { tag, cls, appendChild() {} });
const img = buildCover({ title: "C", cover: "app://img/x?p=thumb", coverFallback: "app://img/x?p=src" }, "cover");
assert.strictEqual(img.src, "app://img/x?p=thumb");
img.onerror();
assert.strictEqual(img.src, "app://img/x?p=src", "first error switches to the source image");
assert.strictEqual(replaced.length, 0);
img.onerror();
assert.strictEqual(replaced.length, 1, "second error falls back to the placeholder");
elem = realElem;

// ---- OPT-2: a scope toggle produces exactly one tag request in either delivery order ----
loadCurrentTagPage = realLoadCurrentTagPage;
function runScopeToggle(signalFirst) {
  const catalogRequests = [];
  const baseSettings = { tagManagerScopes: { library: true, text_novel: true, comic: true } };
  State.settings = JSON.parse(JSON.stringify(baseSettings));
  State.currentPage = TAG_MANAGER_PAGE;
  State.tagDetail = null;
  State.tagCatalog = { mode: "tag_index", groups: [] };
  State.tagLoading = false;
  State.bridge = {
    getTagCatalog(order, callback) { catalogRequests.push(callback); },
    setTagManagerScopes(payload, callback) {
      const scopes = JSON.parse(payload);
      const signal = () => handleSettingsChanged(JSON.stringify({ tagManagerScopes: scopes }));
      const reply = () => callback(JSON.stringify({ ok: true, scopes }));
      if (signalFirst) { signal(); reply(); } else { reply(); signal(); }
    },
  };
  assert.strictEqual(setTagManagerScope("comic", false), true);
  return catalogRequests;
}
for (const signalFirst of [true, false]) {
  const requests = runScopeToggle(signalFirst);
  assert.strictEqual(requests.length, 1, "one catalog request when signalFirst=" + signalFirst);
  assert.strictEqual(State.settings.tagManagerScopes.comic, false);
  assert.strictEqual(State.tagLoading, true);
  requests[0](JSON.stringify({ mode: "tag_index", order: "asc", tagCount: 4, groups: [] }));
  assert.strictEqual(State.tagLoading, false, "no permanent loading");
  assert.strictEqual(State.tagCatalog.tagCount, 4);
}

// Rapid toggles: a forced reload supersedes the in-flight one, the latest response wins.
{
  const requests = [];
  State.bridge = { getTagCatalog(order, callback) { requests.push(callback); } };
  State.tagDetail = null;
  invalidateTagManager(true);
  loadCurrentTagPage();
  invalidateTagManager(true);
  loadCurrentTagPage();
  loadCurrentTagPage();
  assert.strictEqual(requests.length, 3, "forced loads are never swallowed by the loading flag");
  requests[2](JSON.stringify({ mode: "tag_index", order: "asc", tagCount: 7, groups: [] }));
  requests[0](JSON.stringify({ mode: "tag_index", order: "asc", tagCount: 1, groups: [] }));
  assert.strictEqual(State.tagCatalog.tagCount, 7, "stale response is dropped");
  assert.strictEqual(State.tagLoading, false);
}

// ---- D-2: debounced search/suggestions and keyboard control of the suggestion box ----
{
  const timers = new Map();
  let nextTimer = 1;
  setTimeout = (fn, ms) => { const id = nextTimer++; timers.set(id, { fn, ms }); return id; };
  clearTimeout = (id) => { timers.delete(id); };
  const flushTimers = () => {
    const pending = Array.from(timers.entries());
    timers.clear();
    pending.forEach(([, timer]) => timer.fn());
    return pending.map(([, timer]) => timer.ms);
  };

  const searches = [];
  const suggestionRequests = [];
  State.bridge = {
    startScan() {},
    addRoot() {},
    search(ctx, query, callback) { searches.push({ ctx, query, callback }); },
    getSuggestions(ctx, query, callback) { suggestionRequests.push({ ctx, query, callback }); },
  };
  State.currentPage = "library";
  State.searchQueries = {};
  scheduleRenderPage = () => {};
  initTopbar();
  const input = document.getElementById("searchInput");
  const box = document.getElementById("suggestions");
  const fireInput = (value) => { input.value = value; input.listeners.input.forEach((fn) => fn()); };
  const key = (name, extra) => {
    const event = Object.assign({ key: name, prevented: false, preventDefault() { this.prevented = true; } }, extra || {});
    input.listeners.keydown.forEach((fn) => fn(event));
    return event;
  };

  ["d", "du", "dun", "dune", "dune2"].forEach(fireInput);
  assert.strictEqual(searches.length, 0);
  assert.strictEqual(suggestionRequests.length, 0, "suggestions are debounced too");
  assert.deepStrictEqual(flushTimers().sort(), [120, 300]);
  assert.strictEqual(searches.length, 1, "five keystrokes -> one search");
  assert.strictEqual(suggestionRequests.length, 1, "five keystrokes -> one suggestion request");
  assert.strictEqual(searches[0].query, "dune2");

  const suggestionJson = JSON.stringify([
    { group: "Title", label: "Dune", query_value: "title:Dune" },
    { group: "Author", label: "Herbert", query_value: "author:Herbert" },
  ]);
  suggestionRequests[0].callback(suggestionJson);
  assert.ok(box.classList.contains("open"));
  assert.strictEqual(box.children.length, 2);

  assert.ok(key("ArrowDown").prevented);
  assert.ok(box.children[0].classList.contains("active"));
  key("ArrowDown");
  key("ArrowDown");
  assert.strictEqual(State.suggestionActive, 1, "highlight stops at the last row");
  assert.ok(!box.children[0].classList.contains("active"));
  key("ArrowUp");
  key("ArrowUp");
  assert.strictEqual(State.suggestionActive, 0, "highlight stops at the first row");
  key("ArrowDown");

  assert.ok(key("Enter", { isComposing: true }).prevented === false, "IME composition Enter is ignored");
  assert.strictEqual(searches.length, 1);
  key("Enter");
  assert.strictEqual(searches.length, 2, "Enter picks the highlighted suggestion");
  assert.strictEqual(searches[1].query, "author:Herbert");
  assert.strictEqual(input.value, "author:Herbert");
  assert.ok(!box.classList.contains("open"));

  fireInput("herb");
  key("Enter");
  assert.strictEqual(searches.length, 3, "Enter without a highlight searches immediately");
  assert.strictEqual(searches[2].query, "herb");
  assert.strictEqual(timers.size, 0, "Enter cancels the pending debounced search and suggestions");

  updateSuggestions();
  suggestionRequests.at(-1).callback(suggestionJson);
  assert.ok(box.classList.contains("open"));
  assert.ok(key("Escape").prevented);
  assert.ok(!box.classList.contains("open"));
  assert.strictEqual(key("Escape").prevented, false, "Escape with a closed box is left alone");
  assert.strictEqual(key("ArrowDown").prevented, false, "arrows with a closed box keep caret behavior");

  // ---- D-3: toast cap, merge and kind ----
  const stack = document.getElementById("toastStack");
  timers.clear();
  for (let i = 1; i <= 5; i += 1) showToast("Scan " + i, "", "info");
  const leaving = stack.children.filter((node) => node.classList.contains("leaving"));
  assert.strictEqual(stack.children.length - leaving.length, 3, "at most three toasts stay visible");
  assert.strictEqual(leaving.map((node) => node._titleNode.textContent).join(","), "Scan 1,Scan 2");
  flushTimers();
  assert.strictEqual(stack.children.filter((node) => !node._leaving).length, 0);
  timers.clear();
  while (stack.children.length) stack.children[0].remove();

  const first = showToast("Scan failed", "disk", "error");
  timers.clear();
  const again = showToast("Scan failed", "disk", "error");
  assert.strictEqual(again, first, "identical toast is merged");
  assert.strictEqual(stack.children.length, 1);
  assert.strictEqual(first._countNode.textContent, "×2");
  assert.strictEqual(timers.size, 1, "merge restarts the visible timer");
  assert.ok(first.classList.contains("toast-error"));
  showToast("Scan failed", "disk", "warning");
  assert.strictEqual(stack.children.length, 2, "different kind is a different toast");
  assert.ok(showToast("x", "", "bogus").classList.contains("toast-info"), "unknown kind falls back to info");
  timers.clear();
}

// ---- D-3: list rows use the measured stride, not a hard-coded 64px ----
{
  State.renderGen = 1;
  State.uiSkin = "glass";
  prepareResourceSelection = () => {};
  applyResourceSelectionState = () => {};
  resourceRefForPage = (page, item) => ({ page, id: item.id });
  let syncFn = null;
  attachVirtualWindow = (area, gen, page, sync) => { syncFn = sync; sync(); return () => {}; };
  const items = Array.from({ length: 200 }, (_, i) => ({ id: "n" + i, title: "Novel " + i, tags: ["a", "b"] }));
  FakeNode.rowStride = 50;
  const area = new FakeNode("div");
  area.scrollTop = 5000;
  area.clientHeight = 500;
  State.settings = { viewportBufferScreens: 1 };
  renderTable(area, items, "text_novel", "title_asc");
  const [topSpacer, table, bottomSpacer] = area.children;
  const tbody = table.children[1];
  const firstRowIndex = Number(tbody.children[0]["aria-label"].split(" ")[1]);
  assert.strictEqual(firstRowIndex, Math.floor((5000 - 500) / 50), "first rendered row follows the 50px stride");
  assert.strictEqual(topSpacer.style.height, firstRowIndex * 50 + "px");
  const lastRowIndex = firstRowIndex + tbody.children.length - 1;
  assert.strictEqual(bottomSpacer.style.height, (200 - lastRowIndex - 1) * 50 + "px");
  assert.strictEqual(tbody.children[0].children[2].title, "a, b", "tags cell exposes full text as a tooltip");
  assert.strictEqual(tbody.children[0].children[0].className, "col-title", "text-novel list has no cover column");
  assert.strictEqual(tbody.children[0].children[3].className, "col-series", "text-novel last column is series");

  // The measured stride is cached per skin and table variant, so the next mount starts right.
  renderTable(new FakeNode("div"), items, "text_novel", "title_asc");
  assert.strictEqual(tableRowStrideCache["glass|text"], 50);
  assert.strictEqual(tableRowStrideCache["glass|cover"], undefined);
  FakeNode.rowStride = 66;
}

// ---- grid settings changed while a grid page is showing re-render it ----
{
  let renders = 0;
  scheduleRenderPage = () => { renders += 1; };
  State.currentPage = "library";
  State.settings = { gridColumns: 0, cardSpacing: 18, viewportBufferScreens: 2, theme: null };
  handleSettingsChanged(JSON.stringify({ gridColumns: 6, cardSpacing: 18, viewportBufferScreens: 2 }));
  assert.strictEqual(renders, 1, "column change re-renders the grid");
  handleSettingsChanged(JSON.stringify({ gridColumns: 6, cardSpacing: 18, viewportBufferScreens: 2, fontSize: 14 }));
  assert.strictEqual(renders, 1, "unrelated settings do not re-render");
  State.currentPage = "settings";
  handleSettingsChanged(JSON.stringify({ gridColumns: 6, cardSpacing: 22, viewportBufferScreens: 2 }));
  assert.strictEqual(renders, 1, "settings page re-renders itself instead");
}

console.log("INTERACTION_REFRESH_OK");
`;

vm.runInContext(fs.readFileSync(appPath, "utf8") + "\n" + assertions, context, { filename: appPath });
