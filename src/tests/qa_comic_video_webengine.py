"""Offscreen Qt WebEngine check for the experimental comic video segment.

Builds a throwaway library with one manga folder and two video rows, then verifies in
the real renderer that:

- the comic page head only grows a segment switch when the extension is enabled
- the video segment renders 16:9 cards (placeholder while a frame is missing)
- sorting inside the video segment writes the video order, not the manga order
- the settings page exposes the experimental section with the freeze note
- both skins keep the video grid usable at 1100 / 740 / 600 px

Run: .venv\\Scripts\\python.exe src\\tests\\qa_comic_video_webengine.py [--shots DIR]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

SRC = Path(__file__).resolve().parents[1]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from PIL import Image

from bookhub.i18n import language_manager
from bookhub.library.preview_paths import ensure_preview_structure
from bookhub.library.repository import LibraryRepository
from bookhub.ui.web_bridge import UiBridge
from bookhub.ui.web_scheme import AppSchemeHandler, register_app_scheme


def evaluate(view: QWebEngineView, script: str):
    loop = QEventLoop()
    result: list[object] = []
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    timer.start(15000)
    view.page().runJavaScript(script, 0, lambda value: (result.append(value), loop.quit()))
    loop.exec()
    if not result:
        raise TimeoutError(f"JavaScript timed out: {script[:120]}")
    return result[0]


def wait_for(app: QApplication, view: QWebEngineView, expression: str, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    while not evaluate(view, f"({expression}) ? 1 : 0"):
        if time.monotonic() > deadline:
            state = evaluate(view, "JSON.stringify({page: State.currentPage, seg: State.comicSegment, timer: !!State.renderTimer})")
            raise TimeoutError(f"{expression} -> {state}")
        app.processEvents()
        time.sleep(0.02)


def build_library(root: Path) -> LibraryRepository:
    repo = LibraryRepository(root / "library.db", root / "scan_report.json", preview_dir=root / "img_preview")
    ensure_preview_structure(repo.preview_dir)

    comic_dir = root / "comics" / "Vol01"
    comic_dir.mkdir(parents=True, exist_ok=True)
    cover = comic_dir / "001.png"
    Image.new("RGB", (300, 450), color=(60, 90, 140)).save(cover)
    thumb = repo.preview_dir / "comic" / "compressed" / "vol01.webp"
    thumb.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (280, 420), color=(60, 90, 140)).save(thumb, format="WEBP")

    repo.upsert_comic({
        "resource_id": "comic-vol01",
        "path": str(comic_dir),
        "title": "某作品 · 第01话",
        "comic_root": str(root / "comics"),
        "media_kind": "image_folder",
        "cover_image_path": str(cover),
        "thumbnail_path": thumb.resolve().as_uri(),
        "image_count": 48,
        "folder_mtime": 1_700_000_000,
        "folder_modified_at": 1_700_000_000,
    })

    # One video with a stored first frame, one still waiting for the background task.
    video_dir = comic_dir
    with_frame = video_dir / "开场.mp4"
    with_frame.write_bytes(b"\x00" * 64)
    frame_thumb = repo.preview_dir / "comic" / "compressed" / "frame.webp"
    Image.new("RGB", (480, 270), color=(20, 130, 160)).save(frame_thumb, format="WEBP")
    repo.upsert_comic({
        "resource_id": "video-with-frame",
        "path": str(with_frame),
        "title": "开场",
        "comic_root": str(root / "comics"),
        "media_kind": "video",
        "thumbnail_path": frame_thumb.resolve().as_uri(),
        "duration_ms": 754_000,
        "media_width": 1920,
        "media_height": 1080,
        "folder_mtime": 1_700_000_100,
        "folder_modified_at": 1_700_000_100,
    })
    pending = video_dir / "预告.webm"
    pending.write_bytes(b"\x00" * 32)
    repo.upsert_comic({
        "resource_id": "video-pending",
        "path": str(pending),
        "title": "预告",
        "comic_root": str(root / "comics"),
        "media_kind": "video",
        "folder_mtime": 1_700_000_200,
        "folder_modified_at": 1_700_000_200,
    })
    return repo


class HarnessHost:
    """Minimal WebAppWindow stand-in: persists the experimental flag the frontend writes."""

    def __init__(self, bridge_getter) -> None:
        self._bridge_getter = bridge_getter

    def apply_setting(self, key: str, value: str) -> None:
        bridge = self._bridge_getter()
        if key == "comicVideoScanEnabled":
            bridge._repo.set_comic_video_scan_enabled(str(value).strip().lower() in {"1", "true", "yes", "on"})
            bridge.reload_data()


def open_view(app: QApplication, repo: LibraryRepository) -> tuple[QWebEngineView, UiBridge]:
    view = QWebEngineView()
    view.resize(1100, 760)
    allowed: set[str] = set()
    handler = AppSchemeHandler(allowed, view)
    view.page().profile().installUrlSchemeHandler(b"app", handler)
    channel = QWebChannel(view)
    bridge = UiBridge(repo, allowed, view)
    bridge.set_host(HarnessHost(lambda: bridge))
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    loaded: list[bool] = []
    view.loadFinished.connect(lambda ok: loaded.append(ok))
    view.show()
    view.load(QUrl("app://app/index.html"))
    deadline = time.monotonic() + 20
    while not loaded:
        if time.monotonic() > deadline:
            raise TimeoutError("page load timed out")
        app.processEvents()
        time.sleep(0.02)
    if not loaded[0]:
        raise RuntimeError("page load failed")
    return view, bridge


def check_segment_off(app: QApplication, view: QWebEngineView) -> None:
    """Default: extension off, the comic page keeps its single sort control."""
    evaluate(view, "selectPage('comic'); true")
    wait_for(app, view, "State.currentPage === 'comic' && !State.renderTimer")
    segments = evaluate(view, "document.querySelectorAll('.page-head-tools .segmented').length")
    assert segments == 0, f"segment switch must stay hidden while the extension is off (got {segments})"
    cards = evaluate(view, "document.querySelectorAll('.video-card').length")
    assert cards == 0, "no video cards while the extension is off"
    print("switch off: comic page keeps the plain sort control")


def set_video_extension(bridge: UiBridge, enabled: bool) -> None:
    """The offscreen harness has no WebAppWindow, so persist directly and push settings."""
    bridge._repo.set_comic_video_scan_enabled(bool(enabled))
    bridge.push_settings()


def check_segment_on(
    app: QApplication,
    view: QWebEngineView,
    bridge: UiBridge,
    shots: Path | None,
    skin: str,
    width: int,
) -> None:
    set_video_extension(bridge, True)
    wait_for(app, view, "State.settings.comicVideoScanEnabled === true")
    view.resize(width, 760)
    # Always start from the manga segment so each iteration exercises the switch.
    evaluate(view, "State.comicSegment.comic = 'comic'; selectPage('library'); selectPage('comic'); true")
    wait_for(app, view, "State.currentPage === 'comic' && State.comicSegment.comic === 'comic' && !State.renderTimer")

    segments = evaluate(view, "document.querySelectorAll('.page-head-tools .segmented button').length")
    assert segments == 2, f"comic page head must offer two segments (got {segments})"
    subtitle = evaluate(view, "document.getElementById('pageSubtitle').textContent")
    assert "视频" in subtitle or "video" in subtitle.lower(), f"subtitle must split the counts: {subtitle!r}"

    evaluate(view, """(() => {
        const buttons = document.querySelectorAll('.page-head-tools .segmented button');
        buttons[1].click();
        return true;
    })()""")
    wait_for(app, view, "State.comicSegment.comic === 'video' && !State.renderTimer")
    # The virtual grid fills itself inside requestAnimationFrame; wait for the first paint.
    wait_for(app, view, "document.querySelectorAll('.video-card').length === 2")

    cards = evaluate(view, "document.querySelectorAll('.video-card').length")
    assert cards == 2, f"video segment must show both videos (got {cards})"
    ratio = evaluate(view, """(() => {
        const frame = document.querySelector('.video-frame');
        if (!frame) return null;
        const box = frame.getBoundingClientRect();
        return box.height > 0 ? Number((box.width / box.height).toFixed(2)) : null;
    })()""")
    assert ratio is not None and abs(ratio - 16 / 9) < 0.12, f"video frame must stay 16:9 (got {ratio})"
    duration = evaluate(view, "document.querySelector('.video-duration')?.textContent || ''")
    assert duration == "12:34", f"duration badge should format mm:ss (got {duration!r})"
    placeholder = evaluate(view, "document.querySelectorAll('.video-frame.placeholder').length")
    assert placeholder >= 1, "a video without a stored frame keeps the pending placeholder"

    overflow = evaluate(view, "document.getElementById('contentArea').scrollWidth - document.getElementById('contentArea').clientWidth")
    assert overflow <= 1, f"{skin}@{width}: video grid overflows horizontally by {overflow}px"

    if shots is not None:
        shots.mkdir(parents=True, exist_ok=True)
        view.grab().save(str(shots / f"comic-video-{skin}-{width}.png"))

    # Sorting inside the video segment must not touch the manga order.
    evaluate(view, """(() => {
        const select = document.querySelector('.page-head-tools .sort-select');
        select.value = 'folder_name_desc';
        select.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
    })()""")
    wait_for(app, view, "!State.renderTimer")
    # Re-sorting re-mounts the grid, so wait for the cards to come back.
    wait_for(app, view, "document.querySelectorAll('.video-card').length === 2")
    raw_titles = evaluate(
        view,
        "JSON.stringify(Array.from(document.querySelectorAll('.video-title'), (n) => n.textContent))",
    )
    videos = json.loads(raw_titles) if raw_titles else []
    assert isinstance(videos, list) and len(videos) == 2, f"video cards survive the re-sort ({videos})"
    # Descending filename order must be reflected in the DOM.
    assert videos == sorted(videos, reverse=True), f"video segment sorted by name desc, got {videos}"
    print(f"{skin}@{width}: segments, 16:9 cards, duration badge, placeholder and sorting OK")


def check_settings_page(app: QApplication, view: QWebEngineView, bridge: UiBridge, shots: Path | None) -> None:
    evaluate(view, "selectPage('settings'); true")
    wait_for(app, view, "State.currentPage === 'settings' && !State.renderTimer")
    evaluate(view, "State._settingsSection = 'experimental'; renderSettings(); true")
    wait_for(app, view, "document.querySelectorAll('.settings-nav button').length > 0")
    nav_raw = evaluate(
        view,
        "JSON.stringify(Array.from(document.querySelectorAll('.settings-nav button'), (b) => b.textContent))",
    )
    nav = json.loads(nav_raw) if nav_raw else []
    assert any("实验" in label for label in nav), f"settings nav must list the experimental entry: {nav}"
    checks_raw = evaluate(view, """JSON.stringify((() => {
        const cards = Array.from(document.querySelectorAll('.experimental-card'));
        return {
            cards: cards.length,
            disabled: cards.filter((c) => c.classList.contains('disabled')).length,
            switchOn: !!document.querySelector('.experimental-card input[type=checkbox]:not([disabled])')?.checked,
            soonBadges: document.querySelectorAll('.experimental-soon-badge').length,
        };
    })())""")
    checks = json.loads(checks_raw) if checks_raw else {}
    assert checks["cards"] == 3, f"one live switch plus two planned rows (got {checks['cards']})"
    assert checks["disabled"] == 2, f"two rows must be marked as coming soon (got {checks['disabled']})"
    assert checks["soonBadges"] == 2, "coming-soon badges are rendered as translated labels"
    assert checks["switchOn"] is True, "the live switch reflects the persisted setting"

    if shots is not None:
        shots.mkdir(parents=True, exist_ok=True)
        view.grab().save(str(shots / "settings-experimental.png"))

    # Turning it off must show the freeze explanation immediately.
    evaluate(view, """(() => {
        const input = document.querySelector('.experimental-card input[type=checkbox]:not([disabled])');
        input.checked = false;
        input.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
    })()""")
    wait_for(app, view, "State.settings.comicVideoScanEnabled === false")
    # The note lives outside the switch row, so re-query after the re-render settles.
    wait_for(app, view, """(() => {
        const note = document.querySelector('.experimental-freeze-note');
        return Boolean(note && note.classList.contains('show'));
    })()""", timeout=10.0)
    print("settings: experimental section, live switch, planned rows and freeze note OK")

    # Restore for any follow-up checks.
    set_video_extension(bridge, True)
    wait_for(app, view, "State.settings.comicVideoScanEnabled === true")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", default="", help="directory for screenshots")
    args = parser.parse_args()
    shots = Path(args.shots) if args.shots else None

    register_app_scheme()
    app = QApplication([])
    language_manager.set_language("zh-cn")

    with tempfile.TemporaryDirectory(prefix="comic_video_webengine_") as directory:
        repo = build_library(Path(directory))
        view, bridge = open_view(app, repo)
        wait_for(app, view, "Object.keys(State.pages).length > 0")

        check_segment_off(app, view)

        for skin in ("glass", "vaporwave"):
            evaluate(view, f"applyUiSkin({json.dumps(skin)}); true")
            wait_for(app, view, f"State.uiSkin === {json.dumps(skin)} && !State.uiSkinPending")
            for width in (1100, 740, 600):
                check_segment_on(app, view, bridge, shots, skin, width)

        evaluate(view, 'applyUiSkin("glass"); true')
        wait_for(app, view, 'State.uiSkin === "glass" && !State.uiSkinPending')
        view.resize(1100, 760)
        check_settings_page(app, view, bridge, shots)

        view.close()
    print("COMIC_VIDEO_WEBENGINE_QA_OK")


if __name__ == "__main__":
    main()
