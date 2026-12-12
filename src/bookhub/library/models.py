from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

HASH_STRATEGY_SHA256 = "sha256"
HASH_STRATEGY_SIZE_MTIME = "size_mtime"
HASH_STRATEGY_QUICK = "quick"
HASH_STRATEGIES = {
    HASH_STRATEGY_SHA256,
    HASH_STRATEGY_SIZE_MTIME,
    HASH_STRATEGY_QUICK,
}
HashStrategy = Literal["sha256", "size_mtime", "quick"]

COMIC_SCAN_STRATEGY_SNAPSHOT = "snapshot"
COMIC_SCAN_STRATEGY_FULL = "full"
COMIC_SCAN_STRATEGIES = {
    COMIC_SCAN_STRATEGY_SNAPSHOT,
    COMIC_SCAN_STRATEGY_FULL,
}
ComicScanStrategy = Literal["snapshot", "full"]

ThumbnailTaskKind = Literal["cleanup", "regenerate", "regenerate_missing"]
ScanScope = Literal["library", "comic", "text", "all"]
ThumbnailScope = Literal["library", "comic"]

# Backwards-compatible export. Runtime support checks delegate to the registry
# below, avoiding a package-initialization cycle with formats.cbz.
SUPPORTED_EXTENSIONS = (
    ".pdf", ".epub", ".html", ".htm", ".md", ".markdown", ".fb2", ".fb2.zip", ".docx",
)
COMIC_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff")
COMIC_ARCHIVE_EXTENSIONS = (".cbz",)
# Experimental video scan (settings key `comic_video_scan_enabled`, default off).
COMIC_VIDEO_EXTENSIONS = (".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".wmv", ".flv")
COMIC_MEDIA_KIND_IMAGE_FOLDER = "image_folder"
COMIC_MEDIA_KIND_CBZ = "cbz"
COMIC_MEDIA_KIND_VIDEO = "video"
COMIC_MEDIA_KINDS = {
    COMIC_MEDIA_KIND_IMAGE_FOLDER,
    COMIC_MEDIA_KIND_CBZ,
    COMIC_MEDIA_KIND_VIDEO,
}
IMAGE_FOLDER_BOOK_EXTENSION = ".imgfolder"
TEXT_FILE_EXTENSION = ".txt"
FB2_ZIP_SUFFIX = ".fb2.zip"


def normalize_comic_media_kind(value: object) -> str:
    """Coerce a stored/supplied media kind to one of ``COMIC_MEDIA_KINDS``.

    Unknown or empty values fall back to ``image_folder`` so legacy rows and older
    payloads keep their historical meaning.
    """
    normalized = str(value or "").strip().lower()
    return normalized if normalized in COMIC_MEDIA_KINDS else COMIC_MEDIA_KIND_IMAGE_FOLDER


def format_media_duration(duration_ms: int | float | None) -> str:
    """``12:34`` / ``1:00:12`` label for video rows; ``--:--`` when unknown."""
    try:
        total_seconds = int(int(duration_ms or 0) / 1000)
    except (TypeError, ValueError):
        total_seconds = 0
    if total_seconds <= 0:
        return "--:--"
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def is_supported_library_file(path: str | Path) -> bool:
    from bookhub.library.formats.registry import is_supported_library_file as _is_supported

    return _is_supported(path)
DEFAULT_TEXT_PREVIEW_CHARS = 1200
TEXT_PREVIEW_CHAR_OPTIONS = (600, 1200, 2000, 4000)

COMIC_TITLE_CONFLICT_KEEP_BOTH = "keep_both"
COMIC_TITLE_CONFLICT_SKIP_INCOMING = "skip_incoming"
COMIC_TITLE_CONFLICT_PREFER_NEWER = "prefer_newer"
COMIC_TITLE_CONFLICT_POLICIES = {
    COMIC_TITLE_CONFLICT_KEEP_BOTH,
    COMIC_TITLE_CONFLICT_SKIP_INCOMING,
    COMIC_TITLE_CONFLICT_PREFER_NEWER,
}

TEXT_ENCODING_SIMPLIFIED = "simplified"
TEXT_ENCODING_TRADITIONAL = "traditional"
TEXT_ENCODING_AUTO = "auto"
TEXT_ENCODING_PREFERENCES = {
    TEXT_ENCODING_SIMPLIFIED,
    TEXT_ENCODING_TRADITIONAL,
    TEXT_ENCODING_AUTO,
}


class TaskCancelled(Exception):
    """Raised from a progress callback to stop a background task between files."""


@dataclass(slots=True)
class ParsedMetadata:
    title: str | None = None
    author: str | None = None
    publisher: str | None = None
    language: str | None = None


@dataclass(slots=True)
class FingerprintBundle:
    sha256: str
    size_mtime: str
    quick: str

    def value_for(self, strategy: HashStrategy) -> str:
        if strategy == HASH_STRATEGY_SHA256:
            return self.sha256
        if strategy == HASH_STRATEGY_QUICK:
            return self.quick
        return self.size_mtime


@dataclass(slots=True)
class ScanConflict:
    file_name: str
    existing_path: str
    existing_title: str = ""
    incoming_path: str = ""

    def as_dict(self) -> dict[str, str]:
        return {
            "file_name": self.file_name,
            "incoming_path": self.incoming_path,
            "existing_path": self.existing_path,
            "existing_title": self.existing_title,
        }


@dataclass(slots=True)
class LibraryScanRoot:
    path: str
    scan_strategy: str | None = None


@dataclass(slots=True)
class ComicScanRoot:
    path: str
    scan_strategy: str | None = None


@dataclass(slots=True)
class ScanRequest:
    roots: list[LibraryScanRoot]
    scan_depth: int
    hash_strategy: HashStrategy
    trigger: str = "manual"


@dataclass(slots=True)
class ComicScanRequest:
    roots: list[ComicScanRoot]
    max_depth: int = 5
    placeholder_copy_enabled: bool = True
    max_image_decode_bytes: int = 256 * 1024 * 1024
    title_conflict_policy: str = COMIC_TITLE_CONFLICT_SKIP_INCOMING
    encoding_preference: str = TEXT_ENCODING_SIMPLIFIED
    scan_strategy: ComicScanStrategy = COMIC_SCAN_STRATEGY_SNAPSHOT
    # Experimental: collect video files inside comic roots as standalone rows.
    include_videos: bool = False


@dataclass(slots=True)
class TextScanRoot:
    path: str
    rules_json: str | None = None
    scan_strategy: str | None = None


@dataclass(slots=True)
class TextScanRequest:
    roots: list[TextScanRoot]
    preview_chars: int = DEFAULT_TEXT_PREVIEW_CHARS
    hash_strategy: HashStrategy = HASH_STRATEGY_QUICK
    encoding_preference: str = TEXT_ENCODING_SIMPLIFIED


@dataclass(slots=True)
class ScanResult:
    added_count: int = 0
    updated_count: int = 0
    ignored_unsupported: int = 0
    skipped_unchanged_count: int = 0
    removed_missing_count: int = 0
    removed_missing_book_count: int = 0
    removed_missing_comic_count: int = 0
    removed_ineligible_image_book_count: int = 0
    scanned_files: int = 0
    unsupported_files: list[str] = field(default_factory=list)
    name_conflicts: list[ScanConflict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[dict[str, object]] = field(default_factory=list)
    comic_added_count: int = 0
    comic_updated_count: int = 0
    comic_scanned_dirs: int = 0
    comic_detected_folders: int = 0
    comic_errors: list[str] = field(default_factory=list)
    comic_placeholder_copied_count: int = 0
    comic_thumbnail_enqueued_count: int = 0
    comic_thumbnail_workers_used: int = 0
    comic_large_image_downscaled_count: int = 0
    text_added_count: int = 0
    text_updated_count: int = 0
    text_scanned_files: int = 0
    text_errors: list[str] = field(default_factory=list)
    image_book_added_count: int = 0
    image_book_updated_count: int = 0
    image_book_detected_folders: int = 0
    # Experimental video scan counters (kept apart from the comic folder totals).
    comic_video_detected_count: int = 0
    comic_video_added_count: int = 0
    comic_video_updated_count: int = 0

    def to_summary(self) -> dict[str, object]:
        return {
            "added_count": self.added_count,
            "updated_count": self.updated_count,
            "ignored_unsupported": self.ignored_unsupported,
            # Frontend alias (historical key name).
            "ignored_unsupported_count": self.ignored_unsupported,
            "skipped_unchanged_count": self.skipped_unchanged_count,
            "name_conflicts": [item.as_dict() for item in self.name_conflicts],
            "removed_missing_count": self.removed_missing_count,
            "removed_missing_book_count": self.removed_missing_book_count,
            "removed_missing_comic_count": self.removed_missing_comic_count,
            "removed_ineligible_image_book_count": self.removed_ineligible_image_book_count,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "unsupported_files": list(self.unsupported_files),
            "scanned_files": self.scanned_files,
            "comic_added_count": self.comic_added_count,
            "comic_updated_count": self.comic_updated_count,
            "comic_scanned_dirs": self.comic_scanned_dirs,
            "comic_detected_folders": self.comic_detected_folders,
            "comic_errors": list(self.comic_errors),
            "comic_placeholder_copied_count": self.comic_placeholder_copied_count,
            "comic_thumbnail_enqueued_count": self.comic_thumbnail_enqueued_count,
            "comic_thumbnail_workers_used": self.comic_thumbnail_workers_used,
            "comic_large_image_downscaled_count": self.comic_large_image_downscaled_count,
            # Frontend alias (historical key name).
            "comic_thumbnail_downscaled_count": self.comic_large_image_downscaled_count,
            "text_added_count": self.text_added_count,
            "text_updated_count": self.text_updated_count,
            "text_scanned_files": self.text_scanned_files,
            # Frontend alias (historical key name).
            "text_scanned_count": self.text_scanned_files,
            "text_errors": list(self.text_errors),
            "image_book_added_count": self.image_book_added_count,
            "image_book_updated_count": self.image_book_updated_count,
            "image_book_detected_folders": self.image_book_detected_folders,
            "comic_video_detected_count": self.comic_video_detected_count,
            "comic_video_added_count": self.comic_video_added_count,
            "comic_video_updated_count": self.comic_video_updated_count,
        }


def resolve_library_hash_strategy(
    root_override: str | None,
    global_strategy: HashStrategy,
    per_root_enabled: bool,
) -> HashStrategy:
    if not per_root_enabled:
        return global_strategy
    normalized = str(root_override or "").strip()
    if not normalized:
        return global_strategy
    if normalized not in HASH_STRATEGIES:
        return global_strategy
    return normalized  # type: ignore[return-value]


def resolve_comic_scan_strategy(
    root_override: str | None,
    global_strategy: ComicScanStrategy,
    per_root_enabled: bool,
) -> ComicScanStrategy:
    if not per_root_enabled:
        return global_strategy
    normalized = str(root_override or "").strip()
    if not normalized:
        return global_strategy
    if normalized not in COMIC_SCAN_STRATEGIES:
        return global_strategy
    return normalized  # type: ignore[return-value]


@dataclass(slots=True)
class ThumbnailTaskResult:
    task_kind: ThumbnailTaskKind
    task_scope: ThumbnailScope = "library"
    total: int = 0
    succeeded: int = 0
    skipped: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)

    def to_summary(self) -> dict[str, object]:
        return {
            "task_kind": self.task_kind,
            "task_scope": self.task_scope,
            "total": self.total,
            "succeeded": self.succeeded,
            "skipped": self.skipped,
            "failed": self.failed,
            "errors": list(self.errors),
        }
