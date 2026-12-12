"""First-frame extraction for video rows (experimental comic video scan).

Videos are indexed by ``scanner._scan_videos_for_root`` without a cover. The comic
thumbnail worker then calls :func:`extract_video_frame` to grab frame 0, downscale it
and store it as WebP so the frontend reuses the same ``app://img`` cover pipeline as
manga folders.

Engine choice: PySide6 ships QtMultimedia with an FFmpeg backend
(``plugins/multimedia/ffmpegmediaplugin.dll``), so this costs no new runtime
dependency and no external ``ffmpeg`` binary. Codecs the bundled backend cannot decode
are reported as a normal failure (``ok=False``) and the UI falls back to a placeholder
card; a failed frame never aborts the scan.

Everything here is best-effort and must not raise into the thumbnail worker.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Longest edge of the stored frame. Cards are ~240 CSS px wide at 1x, so 1280 keeps
# 4K sources crisp on large screens without storing a full-resolution still.
MAX_FRAME_EDGE = 1280
DEFAULT_TIMEOUT_MS = 4000
DEFAULT_WEBP_QUALITY = 82

_FRAME_VALIDITY_POLL_MS = 40


@dataclass(slots=True)
class VideoFrameResult:
    """Outcome of one first-frame extraction attempt."""

    ok: bool = False
    thumbnail_uri: str | None = None
    duration_ms: int = 0
    width: int = 0
    height: int = 0
    reason: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "thumbnail_uri": self.thumbnail_uri,
            "duration_ms": self.duration_ms,
            "width": self.width,
            "height": self.height,
            "reason": self.reason,
        }


def qt_multimedia_available() -> bool:
    """True when QtMultimedia can be imported in this build."""
    try:
        from PySide6.QtMultimedia import QMediaPlayer, QVideoSink  # noqa: F401
    except Exception:  # noqa: BLE001 - missing plugin / stripped wheel
        return False
    return True


def _resolve_target(output_path: Path) -> Path:
    """Prefer a ``.webp`` target; Qt writes whatever suffix it is handed."""
    return output_path.with_suffix(".webp") if output_path.suffix.lower() != ".webp" else output_path


def extract_video_frame(
    video_path: str | Path,
    output_path: str | Path,
    *,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    quality: int = DEFAULT_WEBP_QUALITY,
    max_edge: int = MAX_FRAME_EDGE,
) -> VideoFrameResult:
    """Grab the first decodable frame of ``video_path`` and store it as WebP.

    Returns a :class:`VideoFrameResult`; never raises. ``duration_ms`` and the source
    resolution are filled whenever the backend reports them, even if the frame itself
    could not be decoded.
    """
    result = VideoFrameResult()
    source = Path(str(video_path or ""))
    if not str(source).strip() or not source.is_file():
        result.reason = "source missing"
        return result
    if not qt_multimedia_available():
        result.reason = "QtMultimedia unavailable"
        return result

    try:
        from PySide6.QtCore import QEventLoop, QTimer, QUrl
        from PySide6.QtGui import QGuiApplication, QImage
        from PySide6.QtMultimedia import QMediaMetaData, QMediaPlayer, QVideoSink
    except Exception as exc:  # noqa: BLE001
        result.reason = f"QtMultimedia import failed: {exc}"
        return result

    # QMediaPlayer needs a Qt application object; the worker always runs under one,
    # but a bare unit test may not, so fail cleanly instead of crashing.
    if QGuiApplication.instance() is None:
        result.reason = "no Qt application instance"
        return result

    target = _resolve_target(output_path if isinstance(output_path, Path) else Path(str(output_path)))
    captured: dict[str, object] = {}
    loop = QEventLoop()
    player = QMediaPlayer()
    sink = QVideoSink()
    player.setVideoSink(sink)
    state = {"done": False}

    def _finish() -> None:
        if state["done"]:
            return
        state["done"] = True
        if loop.isRunning():
            loop.quit()

    def _read_media_facts() -> None:
        """Duration/resolution survive a failed frame grab."""
        try:
            result.duration_ms = max(0, int(player.duration() or 0))
        except Exception:  # noqa: BLE001
            result.duration_ms = max(0, result.duration_ms)
        try:
            size = player.metaData().value(QMediaMetaData.Key.Resolution)
            if size is not None and int(size.width()) > 0 and int(size.height()) > 0:
                result.width = int(size.width())
                result.height = int(size.height())
        except Exception:  # noqa: BLE001
            pass

    def _on_frame(frame) -> None:
        if captured.get("image") is not None:
            return
        try:
            if not frame.isValid():
                return
            image = frame.toImage()
        except Exception:  # noqa: BLE001
            return
        if image.isNull():
            return
        captured["image"] = image
        _finish()

    def _on_error(_error, message: str) -> None:
        captured.setdefault("error", str(message or "decode error"))
        _finish()

    def _on_media_status(status) -> None:
        # LoadedMedia means duration/resolution are known; InvalidMedia means give up.
        try:
            if status == QMediaPlayer.MediaStatus.InvalidMedia:
                captured.setdefault("error", "invalid media")
                _finish()
                return
            if status in (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia):
                _read_media_facts()
                # Explicit seek to the very beginning so the first shown frame is frame 0.
                try:
                    player.setPosition(0)
                except Exception:  # noqa: BLE001
                    pass
        except Exception:  # noqa: BLE001
            pass

    sink.videoFrameChanged.connect(_on_frame)
    player.errorOccurred.connect(_on_error)
    player.mediaStatusChanged.connect(_on_media_status)
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(_finish)

    try:
        player.setSource(QUrl.fromLocalFile(os.fspath(source)))
        # ``pause`` loads and decodes without producing audio.
        player.pause()
        timer.start(max(200, int(timeout_ms)))
        loop.exec()
    finally:
        timer.stop()
        try:
            player.stop()
        except Exception:  # noqa: BLE001
            pass
        # Facts are read while the player is still alive; deleteLater only schedules it.
        _read_media_facts()
        try:
            sink.videoFrameChanged.disconnect(_on_frame)
        except Exception:  # noqa: BLE001
            pass
        try:
            player.errorOccurred.disconnect(_on_error)
        except Exception:  # noqa: BLE001
            pass
        try:
            player.mediaStatusChanged.disconnect(_on_media_status)
        except Exception:  # noqa: BLE001
            pass
        try:
            player.deleteLater()
            sink.deleteLater()
        except Exception:  # noqa: BLE001
            pass

    image = captured.get("image")
    if image is None:
        result.reason = str(captured.get("error") or "no frame decoded")
        return result

    try:
        if int(image.width()) > 0 and int(image.height()) > 0:
            result.width = int(image.width())
            result.height = int(image.height())
        if max_edge > 0 and (image.width() > max_edge or image.height() > max_edge):
            from PySide6.QtCore import Qt

            image = image.scaled(
                int(max_edge),
                int(max_edge),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        if not image.save(str(target), "WEBP", int(quality)):
            # Some builds lack the WebP writer; PNG keeps the row visually usable.
            png_target = target.with_suffix(".png")
            if image.save(str(png_target), "PNG"):
                result.ok = True
                result.thumbnail_uri = png_target.resolve(strict=False).as_uri()
                return result
            result.reason = "image save failed"
            return result
    except Exception as exc:  # noqa: BLE001
        result.reason = f"save failed: {exc}"
        return result

    result.ok = True
    result.thumbnail_uri = target.resolve(strict=False).as_uri()
    return result
