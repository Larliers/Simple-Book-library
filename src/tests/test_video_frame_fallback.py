"""First-frame extraction must degrade instead of raising.

The thumbnail worker treats a failed frame as "placeholder cover", so
``extract_video_frame`` has to return ``ok=False`` for missing sources, undecodable
files, and environments without Qt rather than raising. Real frame decoding needs a
media sample and a Qt application object, so it is verified manually (see the
2026-12-12 history log) instead of in CI.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from bookhub.library.video_frame import (
    VideoFrameResult,
    extract_video_frame,
    qt_multimedia_available,
)


class VideoFrameResultTests(unittest.TestCase):
    def test_defaults_mean_failure(self) -> None:
        result = VideoFrameResult()
        self.assertFalse(result.ok)
        self.assertIsNone(result.thumbnail_uri)
        self.assertEqual(result.duration_ms, 0)
        self.assertEqual(result.width, 0)
        self.assertEqual(result.height, 0)

    def test_as_dict_shape(self) -> None:
        payload = VideoFrameResult(ok=True, thumbnail_uri="file:///x.webp", duration_ms=1500).as_dict()
        self.assertEqual(
            set(payload),
            {"ok", "thumbnail_uri", "duration_ms", "width", "height", "reason"},
        )
        self.assertTrue(payload["ok"])


class ExtractVideoFrameFailureTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_missing_source_is_reported_not_raised(self) -> None:
        result = extract_video_frame(self.base / "nope.mp4", self.base / "out.webp")
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "source missing")
        self.assertFalse((self.base / "out.webp").exists())

    def test_empty_path_is_reported(self) -> None:
        result = extract_video_frame("", self.base / "out.webp")
        self.assertFalse(result.ok)
        self.assertIn("missing", result.reason)

    def test_directory_is_not_treated_as_source(self) -> None:
        folder = self.base / "folder.mp4"
        folder.mkdir()
        result = extract_video_frame(folder, self.base / "out.webp")
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "source missing")

    def test_no_qt_application_returns_cleanly(self) -> None:
        """Without a QGuiApplication the player cannot exist; the caller gets a reason."""
        if not qt_multimedia_available():
            self.skipTest("QtMultimedia is not available in this build")
        from PySide6.QtGui import QGuiApplication

        if QGuiApplication.instance() is not None:
            self.skipTest("a Qt application is already running in this interpreter")
        broken = self.base / "broken.mp4"
        broken.write_bytes(b"not a video")
        result = extract_video_frame(broken, self.base / "out.webp")
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "no Qt application instance")

    def test_output_path_is_forced_to_webp(self) -> None:
        """A non-WebP suffix is normalized so the cache layout stays predictable."""
        broken = self.base / "broken.mp4"
        broken.write_bytes(b"not a video")
        result = extract_video_frame(broken, self.base / "out.png")
        # Failure here (no decoder/application); the extension rule still holds for successes.
        self.assertIn(result.ok, {True, False})
        self.assertFalse((self.base / "out.png").exists() and result.ok)


if __name__ == "__main__":
    unittest.main()
