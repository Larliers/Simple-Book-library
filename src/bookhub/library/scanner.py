from __future__ import annotations

"""Directory scan / index update for Library, Comic, and Text Novel.

Indexer contract alignment (Agent-rule/contracts/indexer-contract.md):
- Each scan walks configured roots fully.
- Local skip: Library hash_strategy fingerprints; Comic folder_size_mtime.
- Text: fingerprints skip cover rebuild only; current rules always re-extract fields.
- Missing sources are deleted from DB and logged (no Missed restore path).
- No last_checkpoint / next_checkpoint API.
"""

import hashlib
import importlib
import json
import os
import re
import shutil
from pathlib import Path
from stat import S_ISDIR, S_ISREG
from typing import Any, Callable

from PIL import Image

from bookhub.library.metadata import (
    build_thumbnail_by_extension,
    compute_fingerprints,
    extract_metadata_by_extension,
    extension_lower,
    file_name,
    file_size_mtime_token,
)
from bookhub.library.error_logs import append_scan_log
from bookhub.library.formats.cbz import read_cbz_cover_bytes
from bookhub.library.models import (
    COMIC_ARCHIVE_EXTENSIONS,
    COMIC_IMAGE_EXTENSIONS,
    COMIC_MEDIA_KIND_CBZ,
    COMIC_MEDIA_KIND_IMAGE_FOLDER,
    COMIC_MEDIA_KIND_VIDEO,
    COMIC_SCAN_STRATEGY_FULL,
    COMIC_TITLE_CONFLICT_POLICIES,
    COMIC_TITLE_CONFLICT_PREFER_NEWER,
    COMIC_TITLE_CONFLICT_SKIP_INCOMING,
    COMIC_VIDEO_EXTENSIONS,
    ComicScanRequest,
    HashStrategy,
    IMAGE_FOLDER_BOOK_EXTENSION,
    ScanConflict,
    ScanRequest,
    ScanResult,
    TEXT_FILE_EXTENSION,
    TextScanRequest,
    is_supported_library_file,
    resolve_comic_scan_strategy,
    resolve_library_hash_strategy,
)
from bookhub.library.preview_paths import build_preview_path, is_preview_variant_uri, uri_to_path
from bookhub.library.preview_cache_migrate import safe_unlink_under_preview
from bookhub.library.repository import LibraryRepository
from bookhub.library.thumbnail_tasks import generate_image_folder_thumbnail
from bookhub.library.text_rules import ImportRule, RuleContext, apply_rule_chain, load_rules_from_json
from bookhub.library.text_rules.rule_examples import default_text_title_rule_chain
from bookhub.library.text_cover import (
    find_text_cover,
    generate_text_cover_thumbnail,
    text_cover_fingerprint,
    text_thumbnail_output_path,
)
from bookhub.library.text_encoding import (
    TEXT_ENCODING_SIMPLIFIED,
    normalize_encoding_preference,
    read_text_file,
    read_text_first_line,
)

ScanProgressCallback = Callable[[int, int, str, dict[str, object]], None]


class _ImageFolderBookCandidate:
    __slots__ = ("folder_path", "cover_path", "snapshot", "folder_mtime")

    def __init__(self, folder_path: Path, cover_path: Path, snapshot: str, folder_mtime: int) -> None:
        self.folder_path = folder_path
        self.cover_path = cover_path
        self.snapshot = snapshot
        self.folder_mtime = folder_mtime


def _lanczos_resample() -> object:
    resampling = getattr(Image, "Resampling", None)
    if resampling is not None and hasattr(resampling, "LANCZOS"):
        return resampling.LANCZOS
    return getattr(Image, "LANCZOS", getattr(Image, "BICUBIC", 3))


def _iter_files_with_depth(root: Path, depth: int):
    root_parts = len(root.parts)
    for current_dir, dir_names, file_names in os.walk(root):
        current_path = Path(current_dir)
        relative_depth = len(current_path.parts) - root_parts
        if relative_depth >= depth:
            dir_names[:] = []
            continue
        dir_names[:] = sorted(dir_names)
        for current_file in sorted(file_names):
            yield current_path / current_file


def _image_folder_book_candidate(
    folder_path: Path,
    *,
    relative_depth: int,
    dir_names: list[str],
    file_names: list[str],
) -> _ImageFolderBookCandidate | None:
    if relative_depth < 1 or dir_names:
        return None
    image_names = [name for name in file_names if Path(name).suffix.lower() in COMIC_IMAGE_EXTENSIONS]
    other_count = len(file_names) - len(image_names)
    if len(image_names) < 3 or len(image_names) <= other_count:
        return None
    sorted_images = sorted(image_names, key=lambda name: _natural_sort_key(Path(name)))
    snapshot_parts: list[str] = []
    folder_mtime = 0
    for name in sorted(file_names, key=str.lower):
        path = folder_path / name
        try:
            stat = path.stat()
        except OSError:
            snapshot_parts.append(f"{name}:missing")
            continue
        folder_mtime = max(folder_mtime, int(stat.st_mtime))
        snapshot_parts.append(f"{name}:{int(stat.st_size)}:{int(stat.st_mtime_ns)}")
    snapshot_parts.append(f"images={len(image_names)}:others={other_count}:cover={sorted_images[0]}")
    snapshot = hashlib.sha256("\n".join(snapshot_parts).encode("utf-8", errors="replace")).hexdigest()
    return _ImageFolderBookCandidate(folder_path, folder_path / sorted_images[0], snapshot, folder_mtime)


def _iter_library_scan_entries(root: Path, depth: int):
    root_parts = len(root.parts)
    walk_errors: list[OSError] = []
    try:
        for current_dir, dir_names, file_names in os.walk(root, onerror=walk_errors.append):
            current_path = Path(current_dir)
            relative_depth = len(current_path.parts) - root_parts
            if relative_depth > depth:
                dir_names[:] = []
                continue
            direct_dirs = list(dir_names)
            dir_names[:] = sorted(dir_names)
            candidate = _image_folder_book_candidate(
                current_path,
                relative_depth=relative_depth,
                dir_names=direct_dirs,
                file_names=list(file_names),
            )
            if relative_depth >= depth:
                dir_names[:] = []
            if candidate is not None:
                yield candidate
                continue
            if relative_depth >= depth:
                continue
            for current_file in sorted(file_names):
                yield current_path / current_file
    except OSError as exc:
        walk_errors.append(exc)
    yield from walk_errors


def _generate_image_book_thumbnail(cover_path: Path, output_path: Path) -> str:
    return generate_image_folder_thumbnail(cover_path, output_path)


def _thumbnail_path_for(repo: LibraryRepository, normalized_path: str) -> Path:
    return build_preview_path(
        preview_root=repo.preview_dir,
        resource_type="book",
        variant="compressed",
        source_key=normalized_path,
        extension=".webp",
    )


def _probe_pdf_backend() -> tuple[bool, str | None]:
    try:
        importlib.import_module("fitz")
    except Exception as exc:  # noqa: BLE001
        reason = f"{exc.__class__.__name__}: {exc}"
        return False, reason
    return True, None


def _build_payload(
    normalized_path: str,
    file_path: Path,
    extension: str,
    title: str | None,
    author: str | None,
    publisher: str | None,
    language: str | None,
    thumbnail_path: str | None,
    fingerprints,
    ) -> dict[str, str | None]:
    # tags_json/status are omitted so rescans keep user tags and reading status.
    return {
        "path": normalized_path,
        "file_name": file_name(file_path),
        "extension": extension,
        "title": title,
        "author": author,
        "publisher": publisher,
        "language": language,
        "resource_type": extension.lstrip("."),
        "thumbnail_path": thumbnail_path,
        "fingerprint_sha256": fingerprints.sha256,
        "fingerprint_size_mtime": fingerprints.size_mtime,
        "fingerprint_quick": fingerprints.quick,
    }


def _log_missing_entry(*, resource_type: str, title: str, path_value: str, reason: str) -> None:
    append_scan_log(
        f"missing_removed | type={resource_type} | title={title} | path={path_value} | reason={reason}"
    )


def _source_missing(path: Path, kind: str) -> bool:
    """True only when the source is really gone; other IO errors keep the record."""
    try:
        st = path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError as exc:
        append_scan_log(f"missing_check_skipped | path={path} | error={exc}")
        return False
    if kind == "dir":
        return not S_ISDIR(st.st_mode)
    if kind == "file":
        return not S_ISREG(st.st_mode)
    return False


def _remove_missing_books_in_scope(
    repository: LibraryRepository,
    roots: list[str],
    *,
    resource_type: str | None,
    exclude_text_novel: bool = False,
    protected_roots: list[str] | None = None,
) -> tuple[int, int]:
    records = repository.list_books_in_roots(roots=roots, resource_type=resource_type)
    stale_ids: list[int] = []
    stale_image_folder_count = 0
    for record in records:
        if exclude_text_novel and str(record.get("resource_type") or "") == "text_novel":
            continue
        path_value = str(record.get("path") or "")
        if not path_value:
            continue
        if protected_roots and repository._path_in_roots(path_value, protected_roots):
            continue
        extension = str(record.get("extension") or "").lower()
        kind = "dir" if extension == IMAGE_FOLDER_BOOK_EXTENSION else "file"
        if not _source_missing(Path(path_value), kind):
            continue
        book_id = repository.get_book_int_id(str(record.get("resource_id") or ""))
        if book_id is None:
            continue
        stale_ids.append(book_id)
        if extension == IMAGE_FOLDER_BOOK_EXTENSION:
            stale_image_folder_count += 1
        title = str(record.get("title") or record.get("file_name") or "Unknown")
        _log_missing_entry(
            resource_type=str(record.get("resource_type") or "book"),
            title=title,
            path_value=path_value,
            reason=(
                "source folder missing during scan"
                if extension == IMAGE_FOLDER_BOOK_EXTENSION
                else "source file missing during scan"
            ),
        )
    removed = repository.delete_books_by_ids(stale_ids)
    return removed, min(stale_image_folder_count, removed)


def _remove_missing_comics_in_scope(
    repository: LibraryRepository,
    roots: list[str],
    *,
    include_videos: bool = True,
) -> int:
    """Delete comic rows whose source vanished.

    Video rows are frozen while the experimental video scan is off: their files are not
    rescanned, so a temporarily unavailable drive must not wipe the collected metadata.
    """
    records = repository.list_comics_in_roots(roots=roots)
    stale_ids: list[int] = []
    for record in records:
        if not include_videos and str(record.get("media_kind") or "") == COMIC_MEDIA_KIND_VIDEO:
            continue
        path_value = str(record.get("path") or "")
        if not path_value:
            continue
        source = Path(path_value)
        if not _source_missing(source, "any"):
            continue
        comic_id = repository.get_comic_int_id(str(record.get("resource_id") or ""))
        if comic_id is None:
            continue
        stale_ids.append(comic_id)
        title = str(record.get("title") or "Unknown")
        if source.suffix.lower() in COMIC_ARCHIVE_EXTENSIONS:
            kind = "comic_archive"
        elif source.suffix.lower() in COMIC_VIDEO_EXTENSIONS:
            kind = "comic_video"
        else:
            kind = "comic_folder"
        _log_missing_entry(
            resource_type=kind,
            title=title,
            path_value=path_value,
            reason="source missing during scan",
        )
    return repository.delete_comics_by_ids(stale_ids)


def _cleanup_stale_duplicate_if_needed(
    repository: LibraryRepository,
    duplicate: dict[str, Any] | None,
) -> bool:
    if not duplicate:
        return False
    stale_path = str(duplicate.get("path") or "")
    stale_id = duplicate.get("id")
    if not stale_path or not isinstance(stale_id, int):
        return False
    stale_file = Path(stale_path)
    if stale_file.exists():
        return False
    repository.delete_book_by_id(stale_id)
    _log_missing_entry(
        resource_type=str(duplicate.get("resource_type") or "book"),
        title=str(duplicate.get("title") or duplicate.get("file_name") or "Unknown"),
        path_value=stale_path,
        reason="stale duplicate removed before import",
    )
    return True


def _read_txt_first_line(file_path: Path, *, preference: str = TEXT_ENCODING_SIMPLIFIED) -> str:
    return read_text_first_line(file_path, preference=preference)


def _read_txt_head_text(
    file_path: Path,
    preview_chars: int,
    *,
    preference: str = TEXT_ENCODING_SIMPLIFIED,
) -> str:
    safe_limit = max(100, int(preview_chars))
    return read_text_file(file_path, max_chars=safe_limit, preference=preference).strip()


def _parse_rule_map(raw_rules_json: str, errors: list[str], path_for_error: str) -> dict[str, list[ImportRule]]:
    if not str(raw_rules_json or "").strip():
        return {}
    try:
        decoded = json.loads(raw_rules_json)
    except json.JSONDecodeError as exc:
        errors.append(f"Text rule json invalid for {path_for_error}: {exc}")
        return {}
    return load_rules_from_json(decoded)


def _natural_sort_key(path: Path) -> list[object]:
    parts = re.split(r"(\d+)", path.name.lower())
    return [int(part) if part.isdigit() else part for part in parts]


def _collect_comic_folder_metrics(file_names: list[str], folder_path: Path) -> tuple[Path | None, int, str, int, int]:
    image_names = [name for name in file_names if Path(name).suffix.lower() in COMIC_IMAGE_EXTENSIONS]
    if not image_names:
        return None, 0, "", 0, 0
    sorted_names = sorted(image_names, key=lambda name: _natural_sort_key(Path(name)))
    image_count = len(sorted_names)
    total_size = 0
    max_mtime = 0
    for name in sorted_names:
        image_path = folder_path / name
        try:
            stat = image_path.stat()
        except OSError:
            continue
        total_size += int(stat.st_size)
        max_mtime = max(max_mtime, int(stat.st_mtime))
    snapshot = f"{total_size}:{max_mtime}:{image_count}"
    try:
        folder_modified_at = int(folder_path.stat().st_mtime)
    except OSError:
        folder_modified_at = max_mtime
    return folder_path / sorted_names[0], image_count, snapshot, max_mtime, folder_modified_at


def _collect_comic_info_text(folder: Path, *, preference: str = TEXT_ENCODING_SIMPLIFIED) -> str | None:
    txt_paths = sorted(
        [child for child in folder.iterdir() if child.is_file() and child.suffix.lower() == ".txt"],
        key=_natural_sort_key,
    )
    if not txt_paths:
        return None
    parts: list[str] = []
    for txt_path in txt_paths:
        content = read_text_file(txt_path, preference=preference).strip()
        if content:
            parts.append(content)
    if not parts:
        return None
    return "\n\n".join(parts)


def _iter_dirs_with_depth(root: Path, depth: int):
    root_parts = len(root.parts)
    for current_dir, dir_names, file_names in os.walk(root):
        current_path = Path(current_dir)
        relative_depth = len(current_path.parts) - root_parts
        if relative_depth >= depth:
            dir_names[:] = []
        dir_names[:] = sorted(dir_names)
        yield current_path, relative_depth, list(file_names)


def _cover_fingerprint(path: Path) -> str:
    stat = path.stat()
    return f"{int(stat.st_size)}:{int(stat.st_mtime)}"


def _collect_leaf_comic_candidates(
    root: Path,
    max_depth: int,
) -> tuple[list[tuple[Path, Path, int, str, int, int]], int]:
    candidates: list[tuple[Path, Path, int, str, int, int, int]] = []
    scanned_dirs = 0
    for folder_path, relative_depth, file_names in _iter_dirs_with_depth(root, max_depth):
        scanned_dirs += 1
        if relative_depth > max_depth:
            continue
        cover_path, image_count, folder_snapshot, folder_mtime, folder_modified_at = _collect_comic_folder_metrics(
            file_names,
            folder_path,
        )
        if cover_path is None or image_count <= 0:
            continue
        candidates.append(
            (folder_path, cover_path, image_count, folder_snapshot, folder_mtime, folder_modified_at, relative_depth)
        )

    candidate_paths = {item[0] for item in candidates}
    has_image_children: dict[Path, bool] = {item[0]: False for item in candidates}
    for folder_path, _cover_path, _count, _snapshot, _mtime, _folder_modified_at, _depth in candidates:
        for parent in folder_path.parents:
            if parent == root.parent:
                break
            if parent in candidate_paths:
                has_image_children[parent] = True
    leaf = [
        (folder, cover, count, snapshot, folder_mtime, folder_modified_at)
        for folder, cover, count, snapshot, folder_mtime, folder_modified_at, _depth in candidates
        if not has_image_children[folder]
    ]
    leaf.sort(key=lambda item: str(item[0]).lower())
    return leaf, scanned_dirs


def _collect_cbz_candidates(root: Path, max_depth: int) -> list[Path]:
    found: list[Path] = []
    root_parts = len(root.parts)
    for current_dir, dir_names, file_names in os.walk(root):
        current_path = Path(current_dir)
        relative_depth = len(current_path.parts) - root_parts
        if relative_depth >= max_depth:
            dir_names[:] = []
            continue
        for name in file_names:
            if Path(name).suffix.lower() in COMIC_ARCHIVE_EXTENSIONS:
                found.append(current_path / name)
    found.sort(key=lambda item: str(item).lower())
    return found


def _collect_video_candidates(root: Path, max_depth: int) -> list[Path]:
    """Video files anywhere inside a comic root, down to ``max_depth``."""
    found: list[Path] = []
    root_parts = len(root.parts)
    for current_dir, dir_names, file_names in os.walk(root):
        current_path = Path(current_dir)
        relative_depth = len(current_path.parts) - root_parts
        if relative_depth >= max_depth:
            dir_names[:] = []
            continue
        for name in file_names:
            if Path(name).suffix.lower() in COMIC_VIDEO_EXTENSIONS:
                found.append(current_path / name)
    found.sort(key=lambda item: str(item).lower())
    return found


def _unique_video_title(video_path: Path, used_titles: set[str]) -> str:
    """Human-readable, stable per-root title for a video row.

    Chapter folders commonly repeat names like ``01.mp4``, so a clash appends the
    parent folder name (``01 · 第01话``) before falling back to a numeric suffix.
    """
    stem = video_path.stem.strip() or video_path.name
    candidate = stem
    if candidate.casefold() in used_titles:
        parent_name = video_path.parent.name.strip()
        if parent_name and parent_name.casefold() != stem.casefold():
            candidate = f"{stem} · {parent_name}"
    if candidate.casefold() in used_titles:
        suffix = 2
        base = candidate
        while f"{base} ({suffix})".casefold() in used_titles:
            suffix += 1
        candidate = f"{base} ({suffix})"
    used_titles.add(candidate.casefold())
    return candidate


def _scan_videos_for_root(
    repository: LibraryRepository,
    result: ScanResult,
    *,
    root: Path,
    normalized_root: str,
    max_depth: int,
    existing_by_path: dict[str, dict[str, Any]],
    progress_cb: ScanProgressCallback | None,
) -> None:
    """Experimental: index video files under one comic root as their own rows.

    Videos are stored without a cover; the thumbnail worker extracts the first frame
    later (see ``thumbnail_tasks.regenerate_comic_thumbnails``). An unchanged
    ``size:mtime`` token skips the row while keeping the existing frame and metadata.
    """
    try:
        video_paths = _collect_video_candidates(root, max_depth=max_depth)
    except OSError as exc:
        result.comic_errors.append(f"Comic video traversal failed for {normalized_root}: {exc}")
        return
    if not video_paths:
        return

    # First pass: keep every stored title that still belongs to the same path, so a
    # rescan reproduces identical names and only genuinely new files get disambiguated.
    stored_titles: dict[str, str] = {}
    for record in existing_by_path.values():
        if str(record.get("comic_root") or "") != normalized_root:
            continue
        if str(record.get("media_kind") or "") != COMIC_MEDIA_KIND_VIDEO:
            continue
        record_path = str(record.get("path") or "")
        record_title = str(record.get("title") or "").strip()
        if record_path and record_title:
            stored_titles[record_path] = record_title

    used_titles: set[str] = set()
    total = len(video_paths)
    for index, video_path in enumerate(video_paths, start=1):
        result.comic_video_detected_count += 1
        normalized_video = repository.normalize_path(video_path)
        existing = existing_by_path.get(normalized_video)
        try:
            stat = video_path.stat()
        except OSError as exc:
            result.comic_errors.append(f"Comic video stat failed for {normalized_video}: {exc}")
            continue
        token = f"{int(stat.st_size)}:{int(stat.st_mtime)}"
        existing_token = str(existing.get("folder_size_mtime") or "") if isinstance(existing, dict) else ""
        existing_thumb = str(existing.get("thumbnail_path") or "") if isinstance(existing, dict) else ""
        thumb_file = uri_to_path(existing_thumb)
        has_valid_thumb = bool(thumb_file and thumb_file.exists() and thumb_file.is_file())
        snapshot_unchanged = bool(existing) and existing_token == token
        need_thumbnail = not snapshot_unchanged or not has_valid_thumb

        if need_thumbnail:
            result.comic_thumbnail_enqueued_count += 1

        stored_title = stored_titles.get(normalized_video, "")
        if stored_title and stored_title.casefold() not in used_titles:
            title = stored_title
            used_titles.add(title.casefold())
        else:
            title = _unique_video_title(video_path, used_titles)

        if snapshot_unchanged and isinstance(existing, dict):
            # Keep the already extracted frame facts; only re-affirm the row exists.
            payload = {
                "path": normalized_video,
                "title": title,
                "comic_root": normalized_root,
                "media_kind": COMIC_MEDIA_KIND_VIDEO,
                "cover_image_path": None,
                "thumbnail_path": existing.get("thumbnail_path"),
                "cover_fingerprint": existing.get("cover_fingerprint"),
                "folder_size_mtime": token,
                "folder_mtime": int(stat.st_mtime),
                "folder_modified_at": int(stat.st_mtime),
                "image_count": 0,
                "duration_ms": int(existing.get("duration_ms") or 0),
                "media_width": int(existing.get("media_width") or 0),
                "media_height": int(existing.get("media_height") or 0),
                "info_text": None,
            }
        else:
            # Source changed (or brand new): drop the stale frame so the worker re-extracts.
            payload = {
                "path": normalized_video,
                "title": title,
                "comic_root": normalized_root,
                "media_kind": COMIC_MEDIA_KIND_VIDEO,
                "cover_image_path": None,
                "thumbnail_path": None,
                "cover_fingerprint": None,
                "folder_size_mtime": token,
                "folder_mtime": int(stat.st_mtime),
                "folder_modified_at": int(stat.st_mtime),
                "image_count": 0,
                "duration_ms": 0,
                "media_width": 0,
                "media_height": 0,
                "info_text": None,
            }

        inserted = repository.upsert_comic(payload)
        if inserted:
            result.comic_video_added_count += 1
        else:
            result.comic_video_updated_count += 1
        existing_by_path[normalized_video] = {
            "path": normalized_video,
            "title": payload["title"],
            "comic_root": normalized_root,
            "media_kind": COMIC_MEDIA_KIND_VIDEO,
            "thumbnail_path": payload["thumbnail_path"],
            "cover_fingerprint": payload["cover_fingerprint"],
            "folder_size_mtime": token,
            "folder_mtime": int(stat.st_mtime),
            "folder_modified_at": int(stat.st_mtime),
            "duration_ms": payload["duration_ms"],
            "media_width": payload["media_width"],
            "media_height": payload["media_height"],
        }
        _emit_scan_progress(progress_cb, index, total, normalized_video, result)


def _apply_comic_title_conflict(
    repository: LibraryRepository,
    result: ScanResult,
    *,
    title_conflict_policy: str,
    comic_root: str,
    title: str,
    incoming_path: str,
    incoming_mtime: int,
    existing_by_path: dict[str, dict[str, Any]],
) -> bool:
    """Return True if incoming should be skipped."""
    conflict = repository.find_comic_title_conflict(comic_root, title, incoming_path)
    if not conflict:
        return False
    conflict_item = ScanConflict(
        file_name=title,
        incoming_path=incoming_path,
        existing_path=str(conflict.get("path") or ""),
        existing_title=str(conflict.get("title") or title),
    )
    result.name_conflicts.append(conflict_item)
    if title_conflict_policy == COMIC_TITLE_CONFLICT_SKIP_INCOMING:
        result.comic_errors.append(
            f"Comic title conflict skipped (incoming): {incoming_path} vs {conflict_item.existing_path}"
        )
        return True
    if title_conflict_policy == COMIC_TITLE_CONFLICT_PREFER_NEWER:
        existing_mtime = max(
            int(conflict.get("folder_modified_at") or 0),
            int(conflict.get("folder_mtime") or 0),
        )
        if incoming_mtime <= existing_mtime:
            result.comic_errors.append(
                f"Comic title conflict kept existing (newer/equal): {conflict_item.existing_path}"
            )
            return True
        old_id = int(conflict.get("id") or 0)
        old_path = str(conflict.get("path") or "")
        if old_id > 0:
            repository.delete_comics_by_ids([old_id])
        if old_path:
            existing_by_path.pop(old_path, None)
    return False


_RASTERIZE_COVER_EXTENSIONS = {".gif", ".bmp", ".tif", ".tiff"}
_PLACEHOLDER_FALLBACK_SIZE = (96, 144)
_PLACEHOLDER_FALLBACK_COLOR = (112, 118, 128)


def _copy_or_downscale_comic_placeholder(
    cover_path: Path,
    placeholder_path: Path,
    *,
    max_decode_bytes: int,
) -> tuple[Path, bool]:
    placeholder_path.parent.mkdir(parents=True, exist_ok=True)
    downscaled_path = placeholder_path.with_suffix(".png")
    suffix = cover_path.suffix.lower()
    must_rasterize = suffix in _RASTERIZE_COVER_EXTENSIONS
    try:
        with Image.open(str(cover_path)) as img:
            # Animated GIF / multi-frame TIFF: first frame only as static cover.
            try:
                img.seek(0)
            except EOFError:
                pass
            width, height = img.size
            projected_bytes = int(width) * int(height) * 4
            if (not must_rasterize) and projected_bytes <= max_decode_bytes:
                shutil.copy2(cover_path, placeholder_path)
                return placeholder_path, False
            safe_img = img.convert("RGB")
            downscaled = False
            if projected_bytes > max_decode_bytes:
                safe_img.thumbnail((1400, 2000), _lanczos_resample())
                downscaled = True
            safe_img.save(downscaled_path, format="PNG", icc_profile=None, optimize=True)
            return downscaled_path, downscaled
    except Exception as exc:
        if must_rasterize:
            raise OSError(f"rasterize cover failed for {cover_path}: {exc}") from exc
        # Decode failed (huge/corrupt source): emit a tiny solid-color placeholder
        # instead of copying the original, so Qt never decodes the oversized file.
        placeholder_png = placeholder_path.with_suffix(".png")
        try:
            Image.new("RGB", _PLACEHOLDER_FALLBACK_SIZE, _PLACEHOLDER_FALLBACK_COLOR).save(
                placeholder_png, format="PNG", icc_profile=None, optimize=True
            )
            return placeholder_png, False
        except Exception as fallback_exc:
            raise OSError(
                f"create fallback placeholder failed for {cover_path}: {fallback_exc}"
            ) from fallback_exc


def _extract_text_fields(
    *,
    rule_map: dict[str, list[ImportRule]],
    context: RuleContext,
) -> dict[str, str]:
    values: dict[str, str] = {}
    for field_name in ("title", "author", "series", "tag"):
        rules = rule_map.get(field_name, [])
        if not rules:
            continue
        result = apply_rule_chain(rules, context)
        if result.success and result.value.strip():
            values[field_name] = result.value.strip()
    return values


def _split_text_rule_tags(value: str) -> list[str]:
    return [item.strip() for item in str(value or "").splitlines() if item.strip()]


_TEXT_AUTHOR_PLACEHOLDERS = {"unknown", "unkown", "未知", "未知作者", "none", "null", "n/a"}
_TEXT_AUTHOR_SEPARATOR_RE = re.compile(r"\s*(?:/|／|\||、|,|，|;|；)\s*")


def _clean_text_rule_author(value: str | None) -> str | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    parts = [part.strip() for part in _TEXT_AUTHOR_SEPARATOR_RE.split(raw) if part.strip()]
    if not parts:
        return None
    cleaned = [part for part in parts if part.strip().lower() not in _TEXT_AUTHOR_PLACEHOLDERS]
    if not cleaned:
        return None
    return " / ".join(cleaned)


def _emit_scan_progress(
    progress_cb: ScanProgressCallback | None,
    current: int,
    total: int,
    label: str,
    result: ScanResult,
) -> None:
    if progress_cb is None:
        return
    snapshot = result.to_summary()
    # Library scans no longer pre-walk the tree just to count files, so total is
    # 0 there. Pass it through unchanged so the UI can show an indeterminate
    # "busy" state instead of a fake 100%. Comic/text scans always report a real
    # total (>= current) and are unaffected.
    progress_cb(current, total if total > 0 else 0, label, snapshot)


def _count_text_scan_files(roots: list[TextScanRoot]) -> int:
    total = 0
    for root in roots:
        root_path = Path(str(root.path or ""))
        if not root_path.exists() or not root_path.is_dir():
            continue
        try:
            for _dir_path, _dir_names, file_names in os.walk(root_path):
                total += sum(1 for name in file_names if Path(name).suffix.lower() == TEXT_FILE_EXTENSION)
        except OSError:
            continue
    return total


def scan_comic_roots(
    repository: LibraryRepository,
    request: ComicScanRequest,
    progress_cb: ScanProgressCallback | None = None,
) -> ScanResult:
    result = ScanResult()
    max_depth = min(5, max(1, int(request.max_depth or 5)))
    placeholder_copy_enabled = bool(request.placeholder_copy_enabled)
    max_image_decode_bytes = max(1, int(request.max_image_decode_bytes or 0))
    title_conflict_policy = str(request.title_conflict_policy or COMIC_TITLE_CONFLICT_SKIP_INCOMING)
    if title_conflict_policy not in COMIC_TITLE_CONFLICT_POLICIES:
        title_conflict_policy = COMIC_TITLE_CONFLICT_SKIP_INCOMING
    encoding_preference = normalize_encoding_preference(request.encoding_preference)
    include_videos = bool(request.include_videos)
    per_root_strategy_enabled = repository.get_per_root_scan_strategy_enabled()
    scanned_roots = [repository.normalize_path(root.path) for root in request.roots]
    removed_missing = _remove_missing_comics_in_scope(
        repository,
        scanned_roots,
        include_videos=include_videos,
    )
    repository.backfill_comic_folder_modified_at()
    if removed_missing > 0:
        result.removed_missing_count += removed_missing
        result.removed_missing_comic_count += removed_missing
    existing_records = repository.list_comics_in_roots(scanned_roots)
    existing_by_path: dict[str, dict[str, Any]] = {
        str(record.get("path") or ""): record for record in existing_records if str(record.get("path") or "").strip()
    }

    for root_spec in request.roots:
        raw_root = repository.normalize_path(root_spec.path)
        comic_scan_strategy = resolve_comic_scan_strategy(
            root_spec.scan_strategy,
            request.scan_strategy,
            per_root_strategy_enabled,
        )
        root = Path(raw_root)
        if not root.exists() or not root.is_dir():
            result.comic_errors.append(f"Comic root unavailable: {raw_root}")
            continue
        try:
            leaf_candidates, scanned_dir_count = _collect_leaf_comic_candidates(root, max_depth=max_depth)
        except OSError as exc:
            result.comic_errors.append(f"Comic root traversal failed for {raw_root}: {exc}")
            continue
        result.comic_scanned_dirs += scanned_dir_count
        total = len(leaf_candidates)
        for index, (folder_path, cover_path, image_count, folder_snapshot, folder_mtime, folder_modified_at) in enumerate(
            leaf_candidates,
            start=1,
        ):
            result.comic_detected_folders += 1
            normalized_folder = repository.normalize_path(folder_path)
            normalized_root = repository.normalize_path(root)
            normalized_cover = repository.normalize_path(cover_path)

            existing = existing_by_path.get(normalized_folder)
            existing_thumb = str(existing.get("thumbnail_path") or "") if isinstance(existing, dict) else ""
            existing_fingerprint = str(existing.get("cover_fingerprint") or "") if isinstance(existing, dict) else ""
            existing_snapshot = str(existing.get("folder_size_mtime") or "") if isinstance(existing, dict) else ""
            thumb_file = uri_to_path(existing_thumb)
            has_valid_thumb = bool(thumb_file and thumb_file.exists() and thumb_file.is_file())
            points_to_original = is_preview_variant_uri(
                existing_thumb,
                resource_type="comic",
                variant="original",
            )
            snapshot_unchanged = bool(existing) and existing_snapshot == folder_snapshot
            if comic_scan_strategy == COMIC_SCAN_STRATEGY_FULL:
                snapshot_unchanged = False
            current_fingerprint = existing_fingerprint or None
            if snapshot_unchanged and has_valid_thumb and not points_to_original:
                need_regenerate = False
            else:
                try:
                    current_fingerprint = _cover_fingerprint(cover_path)
                except OSError as exc:
                    result.comic_errors.append(f"Comic cover stat failed for {normalized_cover}: {exc}")
                    current_fingerprint = None
                need_regenerate = (
                    existing is None
                    or not existing_thumb
                    or not has_valid_thumb
                    or points_to_original
                    or not current_fingerprint
                    or existing_fingerprint != current_fingerprint
                    or not snapshot_unchanged
                )

            thumbnail_path = existing_thumb or None
            if need_regenerate and placeholder_copy_enabled:
                placeholder_path = build_preview_path(
                    preview_root=repository.preview_dir,
                    resource_type="comic",
                    variant="original",
                    source_key=normalized_cover,
                    extension=cover_path.suffix,
                )
                try:
                    effective_placeholder_path, downscaled = _copy_or_downscale_comic_placeholder(
                        cover_path,
                        placeholder_path,
                        max_decode_bytes=max_image_decode_bytes,
                    )
                    thumbnail_path = effective_placeholder_path.resolve(strict=False).as_uri()
                    result.comic_placeholder_copied_count += 1
                    if downscaled:
                        result.comic_large_image_downscaled_count += 1
                except OSError as exc:
                    result.comic_errors.append(f"Comic placeholder copy failed for {normalized_cover}: {exc}")
                    thumbnail_path = existing_thumb or None

            if need_regenerate:
                result.comic_thumbnail_enqueued_count += 1

            if snapshot_unchanged and isinstance(existing, dict):
                info_text = str(existing.get("info_text") or "") or None
            else:
                info_text = _collect_comic_info_text(folder_path, preference=encoding_preference)
            payload = {
                "path": normalized_folder,
                "title": folder_path.name,
                "comic_root": normalized_root,
                "media_kind": COMIC_MEDIA_KIND_IMAGE_FOLDER,
                "cover_image_path": normalized_cover,
                "thumbnail_path": thumbnail_path,
                "cover_fingerprint": current_fingerprint,
                "folder_size_mtime": folder_snapshot,
                "folder_mtime": folder_mtime,
                "folder_modified_at": folder_modified_at,
                "image_count": image_count,
                "info_text": info_text,
            }
            if _apply_comic_title_conflict(
                repository,
                result,
                title_conflict_policy=title_conflict_policy,
                comic_root=normalized_root,
                title=folder_path.name,
                incoming_path=normalized_folder,
                incoming_mtime=max(int(folder_modified_at or 0), int(folder_mtime or 0)),
                existing_by_path=existing_by_path,
            ):
                _emit_scan_progress(progress_cb, index, total, normalized_folder, result)
                continue
            inserted = repository.upsert_comic(payload)
            if inserted:
                result.comic_added_count += 1
            else:
                result.comic_updated_count += 1
            existing_by_path[normalized_folder] = {
                "path": normalized_folder,
                "thumbnail_path": thumbnail_path,
                "cover_fingerprint": current_fingerprint,
                "folder_size_mtime": folder_snapshot,
                "folder_mtime": folder_mtime,
                "folder_modified_at": folder_modified_at,
                "info_text": info_text,
            }
            _emit_scan_progress(progress_cb, index, total, normalized_folder, result)

        # CBZ archives under the same comic root (file = one comic).
        cbz_files = _collect_cbz_candidates(root, max_depth=max_depth)
        for cbz_index, cbz_path in enumerate(cbz_files, start=1):
            result.comic_detected_folders += 1
            normalized_cbz = repository.normalize_path(cbz_path)
            normalized_root = repository.normalize_path(root)
            title = cbz_path.stem
            try:
                archive_snapshot = file_size_mtime_token(cbz_path)
                archive_mtime = int(cbz_path.stat().st_mtime)
            except OSError as exc:
                result.comic_errors.append(f"CBZ stat failed for {normalized_cbz}: {exc}")
                continue

            existing = existing_by_path.get(normalized_cbz)
            existing_thumb = str(existing.get("thumbnail_path") or "") if isinstance(existing, dict) else ""
            existing_fingerprint = str(existing.get("cover_fingerprint") or "") if isinstance(existing, dict) else ""
            existing_snapshot = str(existing.get("folder_size_mtime") or "") if isinstance(existing, dict) else ""
            thumb_file = uri_to_path(existing_thumb)
            has_valid_thumb = bool(thumb_file and thumb_file.exists() and thumb_file.is_file())
            snapshot_unchanged = bool(existing) and existing_snapshot == archive_snapshot
            if comic_scan_strategy == COMIC_SCAN_STRATEGY_FULL:
                snapshot_unchanged = False

            cover_key = str(existing.get("cover_image_path") or "") if isinstance(existing, dict) else ""
            cover_name = cover_key.split("::", 1)[1] if "::" in cover_key else ""
            image_count = int(existing.get("image_count") or 0) if isinstance(existing, dict) else 0
            cover_bytes: bytes | None = None
            can_reuse_archive = snapshot_unchanged and has_valid_thumb and bool(cover_name) and image_count > 0
            if not can_reuse_archive:
                cover_name, cover_bytes, image_count = read_cbz_cover_bytes(cbz_path)
                if not cover_name or not cover_bytes or image_count <= 0:
                    result.comic_errors.append(f"CBZ has no readable cover image: {normalized_cbz}")
                    continue
                cover_key = f"{normalized_cbz}::{cover_name}"
            current_fingerprint = f"{cover_name}:{archive_snapshot}"
            need_regenerate = (
                existing is None
                or not existing_thumb
                or not has_valid_thumb
                or not current_fingerprint
                or existing_fingerprint != current_fingerprint
                or not snapshot_unchanged
            )

            thumbnail_path = existing_thumb or None
            if need_regenerate and placeholder_copy_enabled:
                placeholder_path = build_preview_path(
                    preview_root=repository.preview_dir,
                    resource_type="comic",
                    variant="original",
                    source_key=cover_key,
                    extension=Path(cover_name).suffix or ".jpg",
                )
                temp_cover = placeholder_path.with_name(placeholder_path.stem + ".cbz_src" + (Path(cover_name).suffix or ".jpg"))
                try:
                    temp_cover.parent.mkdir(parents=True, exist_ok=True)
                    temp_cover.write_bytes(cover_bytes or b"")
                    effective_placeholder_path, downscaled = _copy_or_downscale_comic_placeholder(
                        temp_cover,
                        placeholder_path,
                        max_decode_bytes=max_image_decode_bytes,
                    )
                    thumbnail_path = effective_placeholder_path.resolve(strict=False).as_uri()
                    result.comic_placeholder_copied_count += 1
                    if downscaled:
                        result.comic_large_image_downscaled_count += 1
                except OSError as exc:
                    result.comic_errors.append(f"CBZ placeholder copy failed for {normalized_cbz}: {exc}")
                    thumbnail_path = existing_thumb or None
                finally:
                    try:
                        temp_cover.unlink(missing_ok=True)
                    except OSError:
                        pass

            if need_regenerate:
                result.comic_thumbnail_enqueued_count += 1

            if _apply_comic_title_conflict(
                repository,
                result,
                title_conflict_policy=title_conflict_policy,
                comic_root=normalized_root,
                title=title,
                incoming_path=normalized_cbz,
                incoming_mtime=archive_mtime,
                existing_by_path=existing_by_path,
            ):
                _emit_scan_progress(progress_cb, cbz_index, len(cbz_files), normalized_cbz, result)
                continue

            payload = {
                "path": normalized_cbz,
                "title": title,
                "comic_root": normalized_root,
                "media_kind": COMIC_MEDIA_KIND_CBZ,
                "cover_image_path": cover_key,
                "thumbnail_path": thumbnail_path,
                "cover_fingerprint": current_fingerprint,
                "folder_size_mtime": archive_snapshot,
                "folder_mtime": archive_mtime,
                "folder_modified_at": archive_mtime,
                "image_count": image_count,
                "info_text": None,
            }
            inserted = repository.upsert_comic(payload)
            if inserted:
                result.comic_added_count += 1
            else:
                result.comic_updated_count += 1
            existing_by_path[normalized_cbz] = {
                "path": normalized_cbz,
                "thumbnail_path": thumbnail_path,
                "cover_fingerprint": current_fingerprint,
                "folder_size_mtime": archive_snapshot,
                "folder_mtime": archive_mtime,
                "folder_modified_at": archive_mtime,
                "info_text": None,
            }
            _emit_scan_progress(progress_cb, cbz_index, len(cbz_files), normalized_cbz, result)

        if include_videos:
            _scan_videos_for_root(
                repository,
                result,
                root=root,
                normalized_root=repository.normalize_path(root),
                max_depth=max_depth,
                existing_by_path=existing_by_path,
                progress_cb=progress_cb,
            )

    if result.comic_large_image_downscaled_count > 0:
        result.warnings.append(
            {
                "code": "comic_large_image_downscaled",
                "count": result.comic_large_image_downscaled_count,
                "reason": "Some placeholder covers were downscaled to avoid Qt image allocation limits.",
            }
        )

    return result


def scan_text_roots(
    repository: LibraryRepository,
    request: TextScanRequest,
    progress_cb: ScanProgressCallback | None = None,
) -> ScanResult:
    result = ScanResult()
    preview_chars = max(100, int(request.preview_chars or 1200))
    per_root_strategy_enabled = repository.get_per_root_scan_strategy_enabled()
    encoding_preference = normalize_encoding_preference(request.encoding_preference)
    scanned_roots = [repository.normalize_path(item.path) for item in request.roots if str(item.path).strip()]
    total_files = _count_text_scan_files(request.roots)
    removed_missing, _removed_image_books = _remove_missing_books_in_scope(
        repository,
        scanned_roots,
        resource_type="text_novel",
    )
    if removed_missing > 0:
        result.removed_missing_count += removed_missing
        result.removed_missing_book_count += removed_missing
    existing_by_path = repository.map_text_novels_for_scan(scanned_roots)

    for root in request.roots:
        normalized_root = repository.normalize_path(root.path)
        hash_strategy: HashStrategy = resolve_library_hash_strategy(
            root.scan_strategy,
            request.hash_strategy,
            per_root_strategy_enabled,
        )
        root_path = Path(normalized_root)
        if not root_path.exists() or not root_path.is_dir():
            result.text_errors.append(f"Text root unavailable: {normalized_root}")
            continue

        rule_map = _parse_rule_map(root.rules_json or "{}", result.text_errors, normalized_root)
        if "title" not in rule_map:
            rule_map["title"] = default_text_title_rule_chain()

        for dir_path, _dir_names, file_names in os.walk(root_path):
            current_dir = Path(dir_path)
            for name in sorted(file_names):
                file_path = current_dir / name
                if file_path.suffix.lower() != TEXT_FILE_EXTENSION:
                    continue

                result.text_scanned_files += 1
                normalized_path = repository.normalize_path(file_path)

                try:
                    fingerprints = compute_fingerprints(file_path, strategy=hash_strategy)
                except OSError as exc:
                    result.text_errors.append(f"Text fingerprint failed for {normalized_path}: {exc}")
                    _emit_scan_progress(progress_cb, result.text_scanned_files, total_files, normalized_path, result)
                    continue

                existing = existing_by_path.get(normalized_path)
                existing_thumbnail = str(existing.get("thumbnail_path") or "") if isinstance(existing, dict) else ""
                existing_cover_source = str(existing.get("cover_source") or "") if isinstance(existing, dict) else ""
                existing_cover_fingerprint = (
                    str(existing.get("cover_fingerprint") or "") if isinstance(existing, dict) else ""
                )
                cover_path = find_text_cover(file_path)
                cover_fingerprint = text_cover_fingerprint(cover_path)
                cached_thumbnail_path = uri_to_path(existing_thumbnail)
                cached_thumbnail_exists = bool(cached_thumbnail_path and cached_thumbnail_path.is_file())
                manual_cover = (
                    existing_cover_source == "manual"
                    and bool(existing_thumbnail)
                    and cached_thumbnail_exists
                )
                if manual_cover:
                    cover_unchanged = True
                elif cover_path is None:
                    cover_unchanged = not existing_thumbnail and existing_cover_source != "sidecar"
                else:
                    cover_unchanged = (
                        existing_cover_source == "sidecar"
                        and existing_cover_fingerprint == cover_fingerprint
                        and cached_thumbnail_exists
                    )
                current_fp = fingerprints.value_for(hash_strategy)
                existing_fp = ""
                if isinstance(existing, dict):
                    if hash_strategy == "sha256":
                        existing_fp = str(existing.get("fingerprint_sha256") or "")
                    elif hash_strategy == "quick":
                        existing_fp = str(existing.get("fingerprint_quick") or "")
                    else:
                        existing_fp = str(existing.get("fingerprint_size_mtime") or "")

                txt_first_line = _read_txt_first_line(file_path, preference=encoding_preference)
                txt_head_text = _read_txt_head_text(file_path, preview_chars, preference=encoding_preference)
                context = RuleContext(
                    file_path=normalized_path,
                    txt_first_line=txt_first_line,
                    txt_head_text=txt_head_text,
                )

                extracted = _extract_text_fields(rule_map=rule_map, context=context)
                title = extracted.get("title") or file_path.stem
                author = _clean_text_rule_author(extracted.get("author"))
                series = extracted.get("series") or ""
                tags = _split_text_rule_tags(extracted.get("tag") or "")

                file_and_cover_unchanged = (
                    isinstance(existing, dict)
                    and bool(current_fp)
                    and bool(existing_fp)
                    and current_fp == existing_fp
                    and cover_unchanged
                )
                if file_and_cover_unchanged:
                    if repository.update_text_novel_metadata(
                        normalized_path,
                        title=title,
                        author=author,
                        series=series,
                        tags=tags,
                        info_text=txt_head_text,
                        defer_archive=True,
                    ):
                        result.text_updated_count += 1
                    else:
                        result.skipped_unchanged_count += 1
                    existing_by_path[normalized_path] = {
                        **(existing or {}),
                        "title": title,
                        "author": author or "",
                        "series": series,
                        "tags_json": json.dumps(tags, ensure_ascii=False),
                        "info_text": txt_head_text or "",
                    }
                    _emit_scan_progress(progress_cb, result.text_scanned_files, total_files, normalized_path, result)
                    continue

                thumbnail_path: str | None = None
                cover_source: str | None = None
                stored_cover_fingerprint: str | None = None
                if manual_cover:
                    thumbnail_path = existing_thumbnail
                    cover_source = "manual"
                    stored_cover_fingerprint = existing_cover_fingerprint or None
                elif cover_path is not None:
                    cover_source = "sidecar"
                    stored_cover_fingerprint = cover_fingerprint
                    try:
                        thumbnail_path = generate_text_cover_thumbnail(
                            cover_path,
                            text_thumbnail_output_path(repository, normalized_path),
                        )
                    except Exception as exc:  # noqa: BLE001
                        result.warnings.append(
                            {
                                "code": "text_cover_generation_failed",
                                "resource_path": normalized_path,
                                "cover_path": str(cover_path),
                                "message": str(exc),
                            }
                        )

                payload: dict[str, Any] = {
                    "path": normalized_path,
                    "file_name": file_name(file_path),
                    "extension": TEXT_FILE_EXTENSION,
                    "title": title,
                    "author": author,
                    "series": series or None,
                    "publisher": None,
                    "language": None,
                    "tags_json": json.dumps(tags, ensure_ascii=False),
                    "status": "UNREAD",
                    "resource_type": "text_novel",
                    "thumbnail_path": thumbnail_path,
                    "cover_source": cover_source,
                    "cover_fingerprint": stored_cover_fingerprint,
                    "info_text": txt_head_text,
                    "fingerprint_sha256": fingerprints.sha256,
                    "fingerprint_size_mtime": fingerprints.size_mtime,
                    "fingerprint_quick": fingerprints.quick,
                    "file_mtime": int(file_path.stat().st_mtime),
                }

                duplicate = repository.find_duplicate_name(payload["file_name"], TEXT_FILE_EXTENSION, normalized_path)
                if _cleanup_stale_duplicate_if_needed(repository, duplicate):
                    duplicate = None
                if duplicate:
                    result.name_conflicts.append(
                        ScanConflict(
                            file_name=payload["file_name"],
                            incoming_path=normalized_path,
                            existing_path=str(duplicate["path"]),
                            existing_title=(duplicate.get("title") or duplicate.get("file_name")),
                        )
                    )
                    _emit_scan_progress(progress_cb, result.text_scanned_files, total_files, normalized_path, result)
                    continue

                inserted = repository.upsert_book(payload)
                if (
                    existing_cover_source == "sidecar"
                    and existing_thumbnail
                    and existing_thumbnail != (thumbnail_path or "")
                ):
                    safe_unlink_under_preview(uri_to_path(existing_thumbnail), repository.preview_dir)
                if inserted:
                    result.text_added_count += 1
                else:
                    result.text_updated_count += 1
                existing_by_path[normalized_path] = {
                    "path": normalized_path,
                    "title": title,
                    "author": author or "",
                    "series": series,
                    "tags_json": json.dumps(tags, ensure_ascii=False),
                    "info_text": txt_head_text or "",
                    "thumbnail_path": thumbnail_path or "",
                    "cover_source": cover_source or "",
                    "cover_fingerprint": stored_cover_fingerprint or "",
                    "fingerprint_sha256": fingerprints.sha256 or "",
                    "fingerprint_size_mtime": fingerprints.size_mtime or "",
                    "fingerprint_quick": fingerprints.quick or "",
                }
                _emit_scan_progress(progress_cb, result.text_scanned_files, total_files, normalized_path, result)
    return result


def scan_roots(
    repository: LibraryRepository,
    request: ScanRequest,
    progress_cb: ScanProgressCallback | None = None,
) -> ScanResult:
    result = ScanResult()
    scan_depth = min(3, max(1, request.scan_depth))
    per_root_strategy_enabled = repository.get_per_root_scan_strategy_enabled()
    scanned_roots = [repository.normalize_path(root.path) for root in request.roots]
    pdf_backend_ok, pdf_backend_reason = _probe_pdf_backend()
    skipped_pdf_backend_count = 0
    # Avoid a preliminary full tree walk solely for a progress denominator.
    total_files = 0
    existing_by_path = repository.map_library_books_for_scan(scanned_roots)
    eligible_image_book_paths: set[str] = set()
    successfully_scanned_roots: list[str] = []
    failed_scanned_roots: list[str] = []

    for root_spec in request.roots:
        raw_root = repository.normalize_path(root_spec.path)
        hash_strategy: HashStrategy = resolve_library_hash_strategy(
            root_spec.scan_strategy,
            request.hash_strategy,
            per_root_strategy_enabled,
        )
        root = Path(raw_root)
        if not root.exists() or not root.is_dir():
            result.errors.append(f"Scan root unavailable: {raw_root}")
            failed_scanned_roots.append(raw_root)
            continue
        root_scan_succeeded = True
        for scan_entry in _iter_library_scan_entries(root, scan_depth):
            if isinstance(scan_entry, OSError):
                root_scan_succeeded = False
                result.errors.append(f"Scan root unreadable: {raw_root}: {scan_entry}")
                continue
            if isinstance(scan_entry, _ImageFolderBookCandidate):
                result.image_book_detected_folders += 1
                folder_path = scan_entry.folder_path
                cover_path = scan_entry.cover_path
                normalized_folder = repository.normalize_path(folder_path)
                normalized_cover = repository.normalize_path(cover_path)
                eligible_image_book_paths.add(normalized_folder)
                existing = existing_by_path.get(normalized_folder)
                existing_thumb = str(existing.get("thumbnail_path") or "") if isinstance(existing, dict) else ""
                existing_cover_source = (
                    str(existing.get("cover_source") or "") if isinstance(existing, dict) else ""
                )
                existing_cover_fingerprint = (
                    str(existing.get("cover_fingerprint") or "") if isinstance(existing, dict) else ""
                )
                existing_snapshot = (
                    str(existing.get("fingerprint_size_mtime") or "") if isinstance(existing, dict) else ""
                )
                thumb_file = uri_to_path(existing_thumb)
                has_valid_thumb = bool(thumb_file and thumb_file.exists() and thumb_file.is_file())
                manual_cover = existing_cover_source == "manual" and has_valid_thumb
                try:
                    cover_stat = cover_path.stat()
                    cover_fingerprint = f"{int(cover_stat.st_size)}:{int(cover_stat.st_mtime_ns)}"
                except OSError as exc:
                    result.warnings.append(
                        {
                            "code": "image_book_cover_stat_failed",
                            "resource_path": normalized_folder,
                            "cover_path": normalized_cover,
                            "message": str(exc),
                        }
                    )
                    cover_fingerprint = ""

                if (
                    isinstance(existing, dict)
                    and existing_snapshot == scan_entry.snapshot
                    and str(existing.get("cover_image_path") or "") == normalized_cover
                    and has_valid_thumb
                ):
                    result.skipped_unchanged_count += 1
                    _emit_scan_progress(
                        progress_cb,
                        result.scanned_files + result.image_book_detected_folders,
                        total_files,
                        normalized_folder,
                        result,
                    )
                    continue

                thumbnail_path = existing_thumb or None
                stored_cover_fingerprint = existing_cover_fingerprint or None
                cover_source = "manual" if manual_cover else None
                if not manual_cover and (
                    not has_valid_thumb
                    or existing_cover_fingerprint != cover_fingerprint
                    or str(existing.get("cover_image_path") or "") != normalized_cover
                ):
                    try:
                        thumbnail_path = _generate_image_book_thumbnail(
                            cover_path,
                            _thumbnail_path_for(repository, normalized_folder),
                        )
                        stored_cover_fingerprint = cover_fingerprint or None
                    except Exception as exc:  # noqa: BLE001
                        thumbnail_path = None
                        stored_cover_fingerprint = cover_fingerprint or None
                        result.warnings.append(
                            {
                                "code": "image_book_cover_generation_failed",
                                "resource_path": normalized_folder,
                                "cover_path": normalized_cover,
                                "message": str(exc),
                            }
                        )

                payload = {
                    "path": normalized_folder,
                    "file_name": folder_path.name,
                    "extension": IMAGE_FOLDER_BOOK_EXTENSION,
                    "title": folder_path.name,
                    "author": None,
                    "publisher": None,
                    "language": None,
                    "tags_json": str(existing.get("tags_json") or "[]") if isinstance(existing, dict) else "[]",
                    "status": str(existing.get("status") or "UNREAD") if isinstance(existing, dict) else "UNREAD",
                    "resource_type": "book",
                    "thumbnail_path": thumbnail_path,
                    "cover_image_path": normalized_cover,
                    "cover_source": cover_source,
                    "cover_fingerprint": stored_cover_fingerprint,
                    "info_text": None,
                    "fingerprint_sha256": "",
                    "fingerprint_size_mtime": scan_entry.snapshot,
                    "fingerprint_quick": "",
                    "file_mtime": scan_entry.folder_mtime,
                }
                duplicate = repository.find_duplicate_name(
                    payload["file_name"],
                    IMAGE_FOLDER_BOOK_EXTENSION,
                    normalized_folder,
                )
                if _cleanup_stale_duplicate_if_needed(repository, duplicate):
                    duplicate = None
                if duplicate:
                    result.name_conflicts.append(
                        ScanConflict(
                            file_name=payload["file_name"],
                            incoming_path=normalized_folder,
                            existing_path=str(duplicate["path"]),
                            existing_title=(duplicate.get("title") or duplicate.get("file_name")),
                        )
                    )
                    _emit_scan_progress(
                        progress_cb,
                        result.scanned_files + result.image_book_detected_folders,
                        total_files,
                        normalized_folder,
                        result,
                    )
                    continue

                inserted = repository.upsert_book(payload)
                if inserted:
                    result.added_count += 1
                    result.image_book_added_count += 1
                else:
                    result.updated_count += 1
                    result.image_book_updated_count += 1
                existing_by_path[normalized_folder] = {
                    **payload,
                    "thumbnail_path": thumbnail_path or "",
                    "cover_fingerprint": stored_cover_fingerprint or "",
                }
                _emit_scan_progress(
                    progress_cb,
                    result.scanned_files + result.image_book_detected_folders,
                    total_files,
                    normalized_folder,
                    result,
                )
                continue

            file_path = scan_entry
            result.scanned_files += 1
            extension = extension_lower(file_path)
            if not is_supported_library_file(file_path):
                result.ignored_unsupported += 1
                result.unsupported_files.append(str(file_path.resolve(strict=False)))
                _emit_scan_progress(progress_cb, result.scanned_files, total_files, str(file_path), result)
                continue

            normalized_path = repository.normalize_path(file_path)
            try:
                fingerprints = compute_fingerprints(file_path, strategy=hash_strategy)
            except OSError as exc:
                result.errors.append(f"Fingerprint failed for {normalized_path}: {exc}")
                _emit_scan_progress(progress_cb, result.scanned_files, total_files, normalized_path, result)
                continue

            existing = existing_by_path.get(normalized_path)
            current_fp = fingerprints.value_for(hash_strategy)
            existing_fp = ""
            if isinstance(existing, dict):
                if hash_strategy == "sha256":
                    existing_fp = str(existing.get("fingerprint_sha256") or "")
                elif hash_strategy == "quick":
                    existing_fp = str(existing.get("fingerprint_quick") or "")
                else:
                    existing_fp = str(existing.get("fingerprint_size_mtime") or "")
            existing_thumb = str(existing.get("thumbnail_path") or "") if isinstance(existing, dict) else ""
            thumb_file = uri_to_path(existing_thumb)
            has_valid_thumb = bool(thumb_file and thumb_file.exists() and thumb_file.is_file())
            if (
                isinstance(existing, dict)
                and current_fp
                and existing_fp
                and current_fp == existing_fp
                and has_valid_thumb
            ):
                result.skipped_unchanged_count += 1
                _emit_scan_progress(progress_cb, result.scanned_files, total_files, normalized_path, result)
                continue

            metadata = None
            should_skip_pdf_backend = extension == ".pdf" and not pdf_backend_ok
            if should_skip_pdf_backend:
                skipped_pdf_backend_count += 1
            else:
                try:
                    metadata = extract_metadata_by_extension(file_path, extension)
                except Exception as exc:  # noqa: BLE001
                    result.errors.append(f"Metadata failed for {normalized_path}: {exc}")
                    metadata = None

            title = metadata.title if metadata and metadata.title else file_path.stem
            author = metadata.author if metadata else None
            publisher = metadata.publisher if metadata else None
            language = metadata.language if metadata else None

            thumb_out = _thumbnail_path_for(repository, normalized_path)
            thumbnail_path: str | None = None
            if not should_skip_pdf_backend:
                try:
                    thumbnail_path = build_thumbnail_by_extension(
                        file_path=file_path,
                        extension=extension,
                        output_path=thumb_out,
                        title_fallback=title,
                    )
                except Exception as exc:  # noqa: BLE001
                    result.errors.append(f"Thumbnail failed for {normalized_path}: {exc}")

            payload = _build_payload(
                normalized_path=normalized_path,
                file_path=file_path,
                extension=extension,
                title=title,
                author=author,
                publisher=publisher,
                language=language,
                thumbnail_path=thumbnail_path,
                fingerprints=fingerprints,
            )

            duplicate = repository.find_duplicate_name(payload["file_name"] or "", extension, normalized_path)
            if _cleanup_stale_duplicate_if_needed(repository, duplicate):
                duplicate = None
            if duplicate:
                result.name_conflicts.append(
                    ScanConflict(
                        file_name=payload["file_name"] or file_name(file_path),
                        incoming_path=normalized_path,
                        existing_path=str(duplicate["path"]),
                        existing_title=(duplicate.get("title") or duplicate.get("file_name")),
                    )
                )
                _emit_scan_progress(progress_cb, result.scanned_files, total_files, normalized_path, result)
                continue

            inserted = repository.upsert_book(payload)
            if inserted:
                result.added_count += 1
            else:
                result.updated_count += 1
            prior = existing if isinstance(existing, dict) else {}
            existing_by_path[normalized_path] = {
                "path": normalized_path,
                "thumbnail_path": thumbnail_path,
                "fingerprint_sha256": fingerprints.sha256 or str(prior.get("fingerprint_sha256") or ""),
                "fingerprint_size_mtime": fingerprints.size_mtime or str(prior.get("fingerprint_size_mtime") or ""),
                "fingerprint_quick": fingerprints.quick or str(prior.get("fingerprint_quick") or ""),
            }
            _emit_scan_progress(progress_cb, result.scanned_files, total_files, normalized_path, result)

        if root_scan_succeeded:
            successfully_scanned_roots.append(raw_root)
        else:
            failed_scanned_roots.append(raw_root)

    if skipped_pdf_backend_count > 0:
        result.warnings.append(
            {
                "code": "pdf_backend_unavailable",
                "count": skipped_pdf_backend_count,
                "reason": pdf_backend_reason or "Unknown fitz import error.",
            }
        )

    removed_missing, removed_missing_image_books = _remove_missing_books_in_scope(
        repository,
        successfully_scanned_roots,
        resource_type=None,
        exclude_text_novel=True,
        protected_roots=failed_scanned_roots,
    )
    if removed_missing > 0:
        result.removed_missing_count += removed_missing
        result.removed_missing_book_count += removed_missing
    result.removed_ineligible_image_book_count += removed_missing_image_books

    stale_image_book_ids: list[int] = []
    for path_value, record in existing_by_path.items():
        if str(record.get("extension") or "").lower() != IMAGE_FOLDER_BOOK_EXTENSION:
            continue
        if path_value in eligible_image_book_paths:
            continue
        if repository._path_in_roots(path_value, failed_scanned_roots):
            continue
        if not repository._path_in_roots(path_value, successfully_scanned_roots):
            continue
        resource_id = str(record.get("resource_id") or "")
        book_id = repository.get_book_int_id(resource_id) if resource_id else None
        if book_id is None:
            continue
        stale_image_book_ids.append(book_id)
        _log_missing_entry(
            resource_type="book",
            title=Path(path_value).name,
            path_value=path_value,
            reason="image folder no longer eligible during scan",
        )
    if stale_image_book_ids:
        removed = repository.delete_books_by_ids(stale_image_book_ids)
        result.removed_ineligible_image_book_count += removed

    return result
