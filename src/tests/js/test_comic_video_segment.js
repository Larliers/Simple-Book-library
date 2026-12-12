"use strict";

// Experimental comic video segment: runs the production app.js in a Node vm with a
// minimal DOM fake. Covers the 16:9 grid math, duration labels, the segment toggle in
// the page head, and that the manga-only path is untouched when the switch is off.

const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

const appPath = process.argv[2];
if (!appPath) throw new Error("app.js path is required");

class FakeClassList {
  constructor() { this.values = new Set(); }
  add(...names) { names.forEach((name) => this.values.add(name)); }
  remove(...names) { names.forEach((name) => this.values.delete(name)); }
  contains(name) { return this.values.has(name); }
  toggle(name, force) {
    const enabled = force === undefined ? !this.values.has(name) : Boolean(force);
    if (enabled) this.values.add(name); else this.values.delete(name);
    return enabled;
  }
}

class FakeNode {
  constructor(tagName = "div") {
    this.tagName = tagName.toUpperCase();
    this.children = [];
    this.parentElement = null;
    this.listeners = {};
    this.classList = new FakeClassList();
    this.parentElement = null;
    this._className = "";
    this.style = {};
    this.dataset = {};
    this.attributes = {};
    this.textContent = "";
    this.value = "";
    this.disabled = false;
    this.scrollTop = 0;
    this.clientHeight = 900;
    this.clientWidth = 1200;
    this.type = "";
  }
  // elem() assigns className directly, so keep classList in sync for assertions.
  get className() { return this._className; }
  set className(value) {
    this._className = String(value || "");
    this.classList.values = new Set(this._className.split(/\s+/).filter(Boolean));
  }
  get firstChild() { return this.children[0] || null; }
  appendChild(child) {
    // A DocumentFragment moves its children into the target, like the real DOM.
    if (child && child.isFragment) {
      child.children.slice().forEach((item) => this.appendChild(item));
      child.children.length = 0;
      return child;
    }
    child.parentElement = this;
    this.children.push(child);
    return child;
  }
  append(...items) { items.forEach((item) => this.appendChild(item)); }
  removeChild(child) {
    const index = this.children.indexOf(child);
    if (index >= 0) this.children.splice(index, 1);
    child.parentElement = null;
  }
  remove() {
    if (this.parentElement) this.parentElement.removeChild(this);
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) { return this.attributes[name]; }
  removeAttribute(name) { delete this.attributes[name]; }
  addEventListener(name, callback) { this.listeners[name] = callback; }
  removeEventListener(name) { delete this.listeners[name]; }
  dispatch(name, event = {}) {
    if (this.listeners[name]) {
      this.listeners[name](Object.assign({ preventDefault() {}, stopPropagation() {} }, event));
    }
  }
  focus() { document.activeElement = this; }
  select() {}
  replaceWith(node) {
    if (!this.parentElement) return;
    const index = this.parentElement.children.indexOf(this);
    this.parentElement.children[index] = node;
    node.parentElement = this.parentElement;
  }
  contains(target) {
    if (target === this) return true;
    return this.children.some((child) => child.contains(target));
  }
  getBoundingClientRect() { return { top: 0, left: 0, width: 240, height: 135 }; }
  get offsetWidth() { return 1200; }
  querySelectorAll(selector) {
    const tags = new Set(String(selector).split(",").map((value) => value.trim().toUpperCase()));
    const matches = [];
    const visit = (node) => {
      node.children.forEach((child) => {
        if (tags.has(child.tagName)) matches.push(child);
        visit(child);
      });
    };
    visit(this);
    return matches;
  }
}

const nodes = {
  overlay: new FakeNode(),
  contentArea: new FakeNode("main"),
  contextMenu: new FakeNode(),
  toastStack: new FakeNode(),
  pageTitle: new FakeNode("h1"),
  pageSubtitle: new FakeNode(),
  pageHeadTools: new FakeNode(),
  viewModeToggle: new FakeNode(),
  searchInput: new FakeNode("input"),
  suggestions: new FakeNode(),
  brandCatalog: new FakeNode(),
  detailEmpty: new FakeNode(),
  detailContent: new FakeNode(),
  navList: new FakeNode("nav"),
  zoomIndicator: new FakeNode(),
};
nodes.overlay.classList.add("hidden");
nodes.contextMenu.classList.add("hidden");
nodes.detailContent.classList.add("hidden");

const document = {
  activeElement: null,
  createElement: (tag) => new FakeNode(tag),
  createDocumentFragment: () => {
    const fragment = new FakeNode("#fragment");
    fragment.isFragment = true;
    return fragment;
  },
  createTextNode: (text) => {
    const node = new FakeNode("#text");
    node.textContent = String(text);
    return node;
  },
  getElementById: (id) => nodes[id] || null,
  addEventListener() {},
  querySelectorAll() { return []; },
  body: { dataset: {} },
  documentElement: { style: { setProperty() {} } },
};

const context = {
  assert,
  console,
  document,
  window: { innerWidth: 1600, innerHeight: 1000, devicePixelRatio: 1 },
  // contentInnerWidth() reads computed padding; the fake has none.
  getComputedStyle: () => ({ paddingLeft: "0px", paddingRight: "0px" }),
  setTimeout: () => 1,
  clearTimeout() {},
  setInterval: () => 1,
  clearInterval() {},
  // The virtual grid renders inside rAF; run it synchronously so cards exist after the call.
  requestAnimationFrame: (callback) => { callback(0); return 1; },
  cancelAnimationFrame() {},
};
vm.createContext(context);

const assertions = `
const walk = (node, predicate, output = []) => {
  if (predicate(node)) output.push(node);
  node.children.forEach((child) => walk(child, predicate, output));
  return output;
};
const byClass = (root, cls) => walk(root, (node) => String(node.className || "").split(/\\s+/).includes(cls));

/* ---------- duration / resolution helpers ---------- */
assert.strictEqual(formatDuration(0), "--:--");
assert.strictEqual(formatDuration(undefined), "--:--");
assert.strictEqual(formatDuration(46000), "0:46");
assert.strictEqual(formatDuration(754000), "12:34");
assert.strictEqual(formatDuration(3612000), "1:00:12");

assert.strictEqual(resolutionLabel({ mediaWidth: 1920, mediaHeight: 1080 }), "1920 × 1080");
assert.strictEqual(resolutionLabel({ mediaWidth: 0, mediaHeight: 0 }), "");
assert.strictEqual(resolutionLabel({}), "");

/* ---------- 16:9 grid metrics ---------- */
State.settings = { gridColumns: 0, cardSpacing: 18 };
const narrow = measureVideoGridMetrics(600);
const wide = measureVideoGridMetrics(1400);
assert.ok(wide.cols >= narrow.cols, "wider area fits at least as many video cards");
assert.ok(wide.cardWidth > 0);
assert.strictEqual(
  wide.frameHeight,
  Math.round(wide.cardWidth * 9 / 16),
  "video frame keeps a 16:9 box"
);
assert.strictEqual(wide.rowHeight, wide.frameHeight + wide.gap + 46);
assert.ok(wide.cardWidth <= 380, "video cards are capped for readability");

State.settings = { gridColumns: 0, cardSpacing: 22 };
const spaced = measureVideoGridMetrics(1200);
assert.strictEqual(spaced.gap, 22, "card spacing setting is honoured");

State.settings = { gridColumns: 0, cardSpacing: "bad" };
assert.strictEqual(measureVideoGridMetrics(1200).gap, 18, "invalid spacing falls back to 18");

/* ---------- switch gating ---------- */
State.settings = { comicVideoScanEnabled: false };
assert.strictEqual(comicVideoScanEnabled(), false);
State.settings = { comicVideoScanEnabled: true };
assert.strictEqual(comicVideoScanEnabled(), true);
State.settings = {};
assert.strictEqual(comicVideoScanEnabled(), false, "missing setting means disabled");

/* ---------- segment memory ---------- */
State.comicSegment = { comic: "video", comic_collections: "comic" };
assert.strictEqual(currentComicSegment("comic"), "video");
assert.strictEqual(currentComicSegment("comic_collections"), "comic");
assert.strictEqual(currentComicSegment("unknown"), "comic");
State.comicSegment = {};

/* ---------- subtitle count split ---------- */
State.currentPage = "comic";
State.comicSegment = { comic: "comic" };
const comicPayload = {
  mode: "comic",
  items: [{ id: "a", title: "A" }, { id: "b", title: "B" }],
  videoItems: [{ id: "v1", title: "V1" }],
  comicCount: 2,
  videoCount: 1,
};
assert.strictEqual(pageItemCount(comicPayload), 2, "comic segment counts only comics");
State.comicSegment = { comic: "video" };
assert.strictEqual(pageItemCount(comicPayload), 1, "video segment counts only videos");

/* ---------- video card rendering ---------- */
State.settings = { comicVideoScanEnabled: true, gridColumns: 0, cardSpacing: 18 };
State.currentPage = "comic";
State.comicSegment = { comic: "video" };
let opened = [];
State.bridge = {
  openResource(page, id) { opened.push([page, id]); },
  getDetail(page, id, callback) { callback(JSON.stringify({ id, title: "V1", mediaKind: "video" })); },
};
State.renderGen = 1;
State.comicPageNum = { comic: 1, comic_collections: 1 };
const area = document.getElementById("contentArea");
clear(area);
renderComicVideos(area, [
  { id: "v1", title: "第01话 开场", path: "D:/m/第01话/开场.mp4", mediaKind: "video",
    cover: "app://img/x?p=a.webp", durationMs: 754000, mediaWidth: 1920, mediaHeight: 1080 },
  { id: "v2", title: "第04话 预告", path: "D:/m/第04话/预告.webm", mediaKind: "video", cover: null, durationMs: 0 },
], 1);

const cards = byClass(area, "video-card");
assert.strictEqual(cards.length, 2, "one card per video");
assert.ok(byClass(area, "video-grid").length === 1, "cards mount inside the video grid");

const firstCard = cards[0];
const firstTitle = byClass(firstCard, "video-title")[0];
assert.strictEqual(firstTitle.textContent, "第01话 开场");
const badge = byClass(firstCard, "video-badge")[0];
assert.strictEqual(badge.textContent, "VIDEO");
const duration = byClass(firstCard, "video-duration")[0];
assert.strictEqual(duration.textContent, "12:34", "duration badge formats mm:ss");
const meta = byClass(firstCard, "video-meta")[0];
assert.strictEqual(meta.textContent, "1920 × 1080", "meta prefers the resolution");
const images = byClass(firstCard, "video-frame")[0].children.filter((c) => c.tagName === "IMG");
assert.strictEqual(images.length, 1, "a cover image is rendered when available");
assert.strictEqual(images[0].src, "app://img/x?p=a.webp");

const pendingCard = cards[1];
assert.ok(
  byClass(pendingCard, "video-frame")[0].classList.contains("placeholder"),
  "a video without a cover shows the pending placeholder"
);
assert.strictEqual(byClass(pendingCard, "spin").length, 1);
assert.strictEqual(byClass(pendingCard, "video-duration").length, 0, "no duration badge while unknown");
assert.strictEqual(byClass(pendingCard, "video-meta")[0].textContent, "D:/m/第04话/预告.webm");

firstCard.dispatch("dblclick");
assert.deepStrictEqual(opened, [["comic", "v1"]], "double click opens the video through the bridge");

/* Empty video segment keeps an explicit empty state. */
clear(area);
renderComicVideos(area, [], 1);
assert.strictEqual(byClass(area, "empty-state").length, 1, "no videos shows the empty state");

/* ---------- header segment only appears on the comic home page ---------- */
State.settings = { comicVideoScanEnabled: true, gridColumns: 0, cardSpacing: 18 };
State.currentPage = "comic";
State.comicSegment = { comic: "comic" };
State.nav = [{ page: "comic", label: "Comic" }];
let sortRequests = [];
let videoSortRequests = [];
State.bridge.setPageSort = (page, order, callback) => { sortRequests.push([page, order]); callback(JSON.stringify(comicPayload)); };
State.bridge.setComicVideoSort = (order, callback) => { videoSortRequests.push(order); callback(JSON.stringify(comicPayload)); };

clear(document.getElementById("pageHeadTools"));
renderPageTools("comic", comicPayload);
let segments = byClass(document.getElementById("pageHeadTools"), "segmented");
assert.strictEqual(segments.length, 1, "comic page head gets one segment switch");
const segmentButtons = segments[0].children.filter((n) => n.tagName === "BUTTON");
assert.strictEqual(segmentButtons.length, 2, "comic + video segments");
assert.ok(segmentButtons[0].textContent.includes("2"), "comic segment shows the comic count");
assert.ok(segmentButtons[1].textContent.includes("1"), "video segment shows the video count");
assert.ok(segmentButtons[0].classList.contains("active"), "comic segment is active by default");

let renderCalls = 0;
scheduleRenderPage = () => { renderCalls += 1; };
segmentButtons[1].dispatch("click");
assert.strictEqual(currentComicSegment("comic"), "video", "clicking switches the segment");
assert.strictEqual(renderCalls, 1, "switching schedules one re-render");

/* Sort dropdown talks to the video order while the video segment is active. */
State.comicSegment = { comic: "video" };
clear(document.getElementById("pageHeadTools"));
renderPageTools("comic", comicPayload);
const selects = byClass(document.getElementById("pageHeadTools"), "sort-select");
assert.strictEqual(selects.length, 1);
const select = selects[0];
const optionValues = select.children.filter((o) => o.tagName === "OPTION").map((o) => o.value);
assert.ok(optionValues.includes("duration_asc"), "video segment offers shortest-first");
assert.ok(optionValues.includes("duration_desc"), "video segment offers longest-first");
assert.strictEqual(optionValues[0], "duration_asc", "duration leads the video sort list");
assert.strictEqual(select.children.find((o) => o.selected).value, "folder_name_asc",
  "video segment still defaults to filename order");
select.value = "folder_name_desc";
select.dispatch("change");
assert.deepStrictEqual(videoSortRequests, ["folder_name_desc"]);
assert.deepStrictEqual(sortRequests, [], "video sorting does not touch the manga order");

select.value = "duration_desc";
select.dispatch("change");
assert.strictEqual(videoSortRequests.at(-1), "duration_desc",
  "duration order goes through the video sort endpoint");
assert.deepStrictEqual(sortRequests, [], "duration sorting never hits the manga endpoint");

/* Switch off: no segment control, and the manga page keeps its old single sort path. */
State.settings = { comicVideoScanEnabled: false, gridColumns: 0, cardSpacing: 18 };
State.comicSegment = { comic: "comic" };
clear(document.getElementById("pageHeadTools"));
renderPageTools("comic", comicPayload);
assert.strictEqual(byClass(document.getElementById("pageHeadTools"), "segmented").length, 0,
  "switch off removes the segment switch");
const plainSelect = byClass(document.getElementById("pageHeadTools"), "sort-select")[0];
plainSelect.value = "folder_mtime_asc";
plainSelect.dispatch("change");
assert.deepStrictEqual(sortRequests, [["comic", "folder_mtime_asc"]]);
assert.deepStrictEqual(videoSortRequests, ["folder_name_desc", "duration_desc"],
  "manga sorting leaves the video order alone");

/* Collection details never show the segment (videos share the 3:4 grid there). */
State.settings = { comicVideoScanEnabled: true, gridColumns: 0, cardSpacing: 18 };
State.currentPage = "comic_collections";
clear(document.getElementById("pageHeadTools"));
renderPageTools("comic_collections", Object.assign({}, comicPayload, { collectionId: 7 }));
assert.strictEqual(byClass(document.getElementById("pageHeadTools"), "segmented").length, 0,
  "collection detail keeps the mixed grid without a segment switch");

/* ---------- detail panel: video facts instead of image count ---------- */
State.currentPage = "comic";
renderDetail({
  id: "v1", title: "第01话 开场", mediaKind: "video",
  durationMs: 754000, mediaWidth: 1920, mediaHeight: 1080, imageCount: 0,
  path: "D:/m/第01话/开场.mp4", tags: [],
}, "comic");
const detailText = walk(document.getElementById("detailContent"), () => true)
  .map((node) => String(node.textContent || ""))
  .join(" | ");
assert.ok(detailText.includes("12:34"), "detail shows the duration");
assert.ok(detailText.includes("1920 × 1080"), "detail shows the resolution");

/* ---------- collection grid: video cards carry a VIDEO badge ---------- */
State.settings = { comicVideoScanEnabled: true, gridColumns: 0, cardSpacing: 18 };
State.currentPage = "comic_collections";
State.comicSegment = { comic: "comic" };
const mixedItems = [
  { id: "c1", title: "第01话", type: "comic_folder", mediaKind: "image_folder", cover: null, imageCount: 48 },
  { id: "v1", title: "开场", type: "comic_video", mediaKind: "video", cover: null, durationMs: 754000 },
];
State.pages.comic_collections = {
  mode: "comic", collectionId: 7, collectionName: "2026 冬季",
  viewMode: "waterfall", pageSize: 48, sort: "added_desc",
  items: mixedItems, videoItems: [], videoCount: 1, comicCount: 1,
};
State.renderGen = 2;
State.comicPageNum = { comic: 1, comic_collections: 1 };
const collectionArea = document.getElementById("contentArea");
clear(collectionArea);
renderGrid(collectionArea, mixedItems, "comic_collections", true, 2);
const collectionCards = byClass(collectionArea, "book-card");
assert.strictEqual(collectionCards.length, 2, "mixed grid renders both rows");
const comicCard = collectionCards.find((c) => (c.getAttribute && c.attributes["aria-label"]) === "第01话")
  || collectionCards[0];
const videoCard = collectionCards.find((c) => c !== comicCard);
assert.strictEqual(byClass(comicCard, "format-badge").length, 0,
  "plain manga folders stay unlabelled inside a collection");
const videoBadges = byClass(videoCard, "format-badge");
assert.strictEqual(videoBadges.length, 1, "video rows get exactly one badge");
assert.strictEqual(videoBadges[0].textContent, "VIDEO",
  "the badge reads VIDEO, not the internal comic_video type");

/* The same badge must not leak the raw type name if the label is derived directly. */
assert.strictEqual(formatBadgeLabel({ type: "comic_video", mediaKind: "video" }), "VIDEO");
assert.strictEqual(formatBadgeLabel({ type: "comic_folder", mediaKind: "image_folder" }), "");

/* ---------- sidebar catalogue count ---------- */
State.strings = {
  "sidebar.catalog_count": "Collected {books} books, {novels} plain-text novels, {comics} comics",
  "sidebar.catalog_count_with_videos": "Collected {books} books, {novels} plain-text novels, {comics} comics, {videos} videos",
};
renderCatalogCount({ books: 3, novels: 2, comics: 5, videos: 0 });
assert.ok(!document.getElementById("brandCatalog").textContent.includes("video"),
  "no video clause before any video is indexed");
renderCatalogCount({ books: 3, novels: 2, comics: 5, videos: 4 });
assert.ok(document.getElementById("brandCatalog").textContent.includes("4 videos"),
  "video clause appears once videos exist");

console.log("COMIC_VIDEO_SEGMENT_OK");
`;

vm.runInContext(fs.readFileSync(appPath, "utf8") + "\n" + assertions, context, { filename: appPath });
