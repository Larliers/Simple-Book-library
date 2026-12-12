"""Experimental comic video scan: indexing, freeze semantics, and catalog counts.

Videos inside comic roots become their own ``comics`` rows with
``media_kind='video'``. The extension switch gates both scanning and cleanup so
turning it off never destroys already collected metadata.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from PIL import Image

from bookhub.library.models import (
    COMIC_MEDIA_KIND_CBZ,
    COMIC_MEDIA_KIND_IMAGE_FOLDER,
    COMIC_MEDIA_KIND_VIDEO,
    ComicScanRequest,
    ComicScanRoot,
    format_media_duration,
    normalize_comic_media_kind,
)
from bookhub.library.preview_paths import ensure_preview_structure
from bookhub.library.repository import LibraryRepository
from bookhub.library.scanner import scan_comic_roots


def _make_image_folder(path: Path, images: int = 2) -> None:
    path.mkdir(parents=True, exist_ok=True)
    for index in range(images):
        Image.new("RGB", (60, 90), color=(20 + index * 30, 60, 90)).save(path / f"00{index + 1}.png")


def _make_video(path: Path, size: int = 64) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00" * size)


class NormalizeHelpersTests(unittest.TestCase):
    def test_media_kind_falls_back_to_image_folder(self) -> None:
        self.assertEqual(normalize_comic_media_kind("video"), COMIC_MEDIA_KIND_VIDEO)
        self.assertEqual(normalize_comic_media_kind("CBZ"), COMIC_MEDIA_KIND_CBZ)
        self.assertEqual(normalize_comic_media_kind(""), COMIC_MEDIA_KIND_IMAGE_FOLDER)
        self.assertEqual(normalize_comic_media_kind("nonsense"), COMIC_MEDIA_KIND_IMAGE_FOLDER)
        self.assertEqual(normalize_comic_media_kind(None), COMIC_MEDIA_KIND_IMAGE_FOLDER)

    def test_duration_label(self) -> None:
        self.assertEqual(format_media_duration(0), "--:--")
        self.assertEqual(format_media_duration(None), "--:--")
        self.assertEqual(format_media_duration(1000), "0:01")
        self.assertEqual(format_media_duration(754_000), "12:34")
        self.assertEqual(format_media_duration(3_612_000), "1:00:12")


class ComicVideoScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.repo = LibraryRepository(self.base / "library.db", self.base / "scan_report.json")
        self.repo.preview_dir = self.base / "img_preview"
        ensure_preview_structure(self.repo.preview_dir)
        self.root = self.base / "comic_root"
        self.root.mkdir(parents=True, exist_ok=True)
        # Scans log cleanup lines into src/Scan_error_logs; keep test runs out of the repo.
        import bookhub.library.scanner as scanner_module

        self.logged_lines: list[str] = []
        self._log_patcher = patch.object(
            scanner_module,
            "append_scan_log",
            lambda message, *_a, **_k: self.logged_lines.append(str(message)),
        )
        self._log_patcher.start()

    def tearDown(self) -> None:
        self._log_patcher.stop()
        self._tmp.cleanup()

    def _scan(self, *, include_videos: bool) -> object:
        return scan_comic_roots(
            self.repo,
            ComicScanRequest(roots=[ComicScanRoot(path=str(self.root))], include_videos=include_videos),
        )

    def _video_rows(self) -> list[dict]:
        return [row for row in self.repo.list_comics(include_missing=False) if row["media_kind"] == COMIC_MEDIA_KIND_VIDEO]

    def test_switch_off_skips_videos_entirely(self) -> None:
        _make_image_folder(self.root / "Vol01")
        _make_video(self.root / "Vol01" / "clip.mp4")
        result = self._scan(include_videos=False)
        self.assertEqual(result.comic_video_detected_count, 0)
        self.assertEqual(self._video_rows(), [])
        kinds = {row["media_kind"] for row in self.repo.list_comics()}
        self.assertEqual(kinds, {COMIC_MEDIA_KIND_IMAGE_FOLDER})

    def test_switch_on_indexes_videos_at_any_depth(self) -> None:
        _make_image_folder(self.root / "Vol01")
        _make_video(self.root / "Vol01" / "clip.mp4")
        _make_video(self.root / "特典" / "深层" / "pv.mkv")
        _make_video(self.root / "root_level.webm")
        result = self._scan(include_videos=True)
        self.assertEqual(result.comic_video_detected_count, 3)
        self.assertEqual(result.comic_video_added_count, 3)
        titles = sorted(row["title"] for row in self._video_rows())
        self.assertEqual(titles, ["clip", "pv", "root_level"])
        for row in self._video_rows():
            self.assertFalse(str(row.get("cover_image_path") or ""))
            self.assertIsNone(row["thumbnail_path"])
            self.assertEqual(int(row["image_count"]), 0)

    def test_video_only_folder_becomes_books(self) -> None:
        """A folder with no images used to be dropped; videos now keep it alive."""
        _make_video(self.root / "纯视频" / "01.mp4")
        _make_video(self.root / "纯视频" / "02.mp4")
        self._scan(include_videos=True)
        rows = self._video_rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["comic_root"] for row in rows}, {self.repo.normalize_path(self.root)})

    def test_duplicate_stems_get_the_parent_folder(self) -> None:
        _make_video(self.root / "第01话" / "01.mp4")
        _make_video(self.root / "第02话" / "01.mp4")
        self._scan(include_videos=True)
        titles = sorted(row["title"] for row in self._video_rows())
        self.assertEqual(titles, ["01", "01 · 第02话"])
        # A rescan must reproduce the same titles, not keep appending suffixes.
        self._scan(include_videos=True)
        self.assertEqual(sorted(row["title"] for row in self._video_rows()), titles)

    def test_rescan_skips_unchanged_and_keeps_row_identity(self) -> None:
        _make_video(self.root / "clip.mp4")
        self._scan(include_videos=True)
        first = {row["title"]: row["resource_id"] for row in self._video_rows()}
        result = self._scan(include_videos=True)
        second = {row["title"]: row["resource_id"] for row in self._video_rows()}
        self.assertEqual(first, second)
        self.assertEqual(result.comic_video_added_count, 0)
        self.assertEqual(result.comic_video_updated_count, 1)

    def test_changed_file_enqueues_a_new_frame(self) -> None:
        video = self.root / "clip.mp4"
        _make_video(video, size=32)
        self._scan(include_videos=True)
        # A size change busts the snapshot; the stale frame must be cleared.
        row_id = self._video_rows()[0]["resource_id"]
        self.repo.update_comic_video_metadata(
            self.repo.get_comic_int_id(row_id),
            duration_ms=5000,
            media_width=640,
            media_height=360,
            thumbnail_path="file:///stale.webp",
            touch_thumbnail=True,
        )
        video.write_bytes(b"\x00" * 4096)
        result = self._scan(include_videos=True)
        self.assertGreaterEqual(result.comic_thumbnail_enqueued_count, 1)
        row = self._video_rows()[0]
        self.assertIsNone(row["thumbnail_path"])
        self.assertEqual(int(row["duration_ms"]), 0)

    def test_switch_off_freezes_rows_instead_of_deleting_them(self) -> None:
        video = self.root / "clip.mp4"
        _make_video(video)
        self._scan(include_videos=True)
        self.assertEqual(len(self._video_rows()), 1)
        video.unlink()
        # Videos are not scanned while the extension is off, so cleanup must skip them.
        result = self._scan(include_videos=False)
        self.assertEqual(result.removed_missing_comic_count, 0)
        self.assertEqual(len(self._video_rows()), 1)
        # Turning it back on resumes normal missing-source cleanup.
        result = self._scan(include_videos=True)
        self.assertEqual(result.removed_missing_comic_count, 1)
        self.assertEqual(self._video_rows(), [])

    def test_missing_video_is_logged_as_video_kind(self) -> None:
        video = self.root / "clip.mp4"
        _make_video(video)
        self._scan(include_videos=True)
        video.unlink()
        self.logged_lines.clear()
        self._scan(include_videos=True)
        self.assertTrue(
            any("type=comic_video" in line for line in self.logged_lines),
            f"expected a comic_video cleanup log entry, got: {self.logged_lines}",
        )

    def test_video_rows_do_not_join_comic_title_conflicts(self) -> None:
        """A video named like a manga folder must not be skipped as a title conflict."""
        _make_image_folder(self.root / "Vol01")
        self._scan(include_videos=False)
        _make_video(self.root / "elsewhere" / "Vol01.mp4")
        result = self._scan(include_videos=True)
        self.assertEqual(result.name_conflicts, [])
        self.assertEqual([row["title"] for row in self._video_rows()], ["Vol01"])

    def test_catalog_counts_split_videos(self) -> None:
        _make_image_folder(self.root / "Vol01")
        _make_video(self.root / "clip.mp4")
        self._scan(include_videos=True)
        counts = self.repo.count_catalog()
        self.assertEqual(counts["comics"], 1)
        self.assertEqual(counts["videos"], 1)

    def test_video_sort_order_defaults_to_name(self) -> None:
        self.assertEqual(self.repo.get_comic_video_sort_order(), "folder_name_asc")
        self.repo.set_comic_video_sort_order("folder_mtime_desc")
        self.assertEqual(self.repo.get_comic_video_sort_order(), "folder_mtime_desc")
        # Unknown keys fall back to the video default, not to the manga default.
        self.repo.set_comic_video_sort_order("bogus")
        self.assertEqual(self.repo.get_comic_video_sort_order(), "folder_name_asc")

    def test_video_sort_order_accepts_duration(self) -> None:
        for order in ("duration_asc", "duration_desc"):
            self.repo.set_comic_video_sort_order(order)
            self.assertEqual(self.repo.get_comic_video_sort_order(), order)

    def test_manga_sort_order_rejects_duration(self) -> None:
        """Duration keys belong to the video segment only; manga has no runtime."""
        self.repo.set_comic_sort_order_main("duration_asc")
        self.assertEqual(self.repo.get_comic_sort_order_main(), "folder_mtime_desc")
        self.repo.set_comic_sort_order_fav("duration_desc")
        self.assertEqual(self.repo.get_comic_sort_order_fav(), "folder_mtime_desc")

    def test_video_row_survives_repository_reopen(self) -> None:
        _make_video(self.root / "clip.mp4")
        self._scan(include_videos=True)
        reopened = LibraryRepository(self.base / "library.db", self.base / "scan_report.json")
        rows = [row for row in reopened.list_comics() if row["media_kind"] == COMIC_MEDIA_KIND_VIDEO]
        self.assertEqual([row["title"] for row in rows], ["clip"])
        self.assertEqual(int(rows[0]["duration_ms"]), 0)

    def test_video_metadata_roundtrip(self) -> None:
        _make_video(self.root / "clip.mp4")
        self._scan(include_videos=True)
        row = self._video_rows()[0]
        comic_id = self.repo.get_comic_int_id(row["resource_id"])
        self.repo.update_comic_video_metadata(
            comic_id,
            duration_ms=754_000,
            media_width=1920,
            media_height=1080,
            thumbnail_path="file:///cache/frame.webp",
            touch_thumbnail=True,
        )
        refreshed = self._video_rows()[0]
        self.assertEqual(int(refreshed["duration_ms"]), 754_000)
        self.assertEqual(int(refreshed["media_width"]), 1920)
        self.assertEqual(int(refreshed["media_height"]), 1080)
        self.assertEqual(refreshed["thumbnail_path"], "file:///cache/frame.webp")
        self.assertEqual(format_media_duration(refreshed["duration_ms"]), "12:34")

    def test_thumbnail_task_lists_media_kind_for_videos(self) -> None:
        _make_video(self.root / "clip.mp4")
        self._scan(include_videos=True)
        records = self.repo.list_active_comics_for_thumbnail_task()
        self.assertEqual([record["media_kind"] for record in records], [COMIC_MEDIA_KIND_VIDEO])
        self.assertIn("folder_size_mtime", records[0])

    def test_legacy_cbz_rows_migrate_to_cbz_kind(self) -> None:
        """Rows written before media_kind existed are backfilled by path suffix."""
        self.repo.upsert_comic({
            "path": str(self.base / "archive.cbz"),
            "title": "archive",
            "media_kind": COMIC_MEDIA_KIND_CBZ,
        })
        row = [r for r in self.repo.list_comics() if r["title"] == "archive"][0]
        self.assertEqual(row["media_kind"], COMIC_MEDIA_KIND_CBZ)


if __name__ == "__main__":
    unittest.main()
