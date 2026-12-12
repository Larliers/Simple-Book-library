from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import os

from PIL import Image

from bookhub.library.media_sanitizer import sanitize_image_for_ui
from bookhub.library.formats.registry import get_library_format_handler
from bookhub.library.metadata import regenerate_thumbnail_for_record
from bookhub.library.models import (
    COMIC_MEDIA_KIND_VIDEO,
    COMIC_VIDEO_EXTENSIONS,
    IMAGE_FOLDER_BOOK_EXTENSION,
    ThumbnailTaskResult,
)
from bookhub.library.formats.cbz import prepare_cbz_for_external_viewer, read_cbz_cover_bytes
from bookhub.library.preview_cache_migrate import safe_unlink_under_preview
from bookhub.library.preview_paths import build_preview_path, is_preview_variant_uri, uri_to_path
from bookhub.library.repository import LibraryRepository
from bookhub.library.video_frame import extract_video_frame
from bookhub.library.text_cover import (
    find_text_cover,
    generate_text_cover_thumbnail,
    text_cover_fingerprint,
    text_thumbnail_output_path,
)


def _materialize_comic_cover_file(preview_dir: Path, record: dict[str, object]) -> Path | None:
    """Resolve a readable cover file path for folder comics or CBZ archives."""
    cover_key = str(record.get("cover_image_path") or "")
    comic_path = Path(str(record.get("path") or ""))
    if comic_path.suffix.lower() == ".cbz" and "::" in cover_key:
        member = cover_key.split("::", 1)[1]
        original_path = build_preview_path(
            preview_root=preview_dir,
            resource_type="comic",
            variant="original",
            source_key=cover_key,
            extension=Path(member).suffix or ".jpg",
        )
        if original_path.exists() and original_path.is_file():
            return original_path
        _name, cover_bytes, _count = read_cbz_cover_bytes(comic_path)
        if not cover_bytes:
            return None
        original_path.parent.mkdir(parents=True, exist_ok=True)
        original_path.write_bytes(cover_bytes)
        return original_path
    source = Path(cover_key)
    if source.exists() and source.is_file():
        return source
    return None


def resolve_comic_open_path(preview_dir: Path, record: dict[str, object]) -> Path | None:
    """Return a local path suitable for external open (folder comic, CBZ, or video)."""
    comic_path = Path(str(record.get("path") or ""))
    if comic_path.suffix.lower() in COMIC_VIDEO_EXTENSIONS:
        # Videos are played directly; opening the stored WebP would show a still.
        return comic_path if comic_path.is_file() else None
    cover_key = str(record.get("cover_image_path") or "")
    if comic_path.suffix.lower() == ".cbz":
        return prepare_cbz_for_external_viewer(comic_path, preview_dir)
    source = Path(cover_key)
    if source.exists() and source.is_file():
        return source
    return None


def build_thumbnail_output_path(preview_dir: Path, source_path: str) -> Path:
    return build_preview_path(
        preview_root=preview_dir,
        resource_type="book",
        variant="compressed",
        source_key=source_path,
        extension=".webp",
    )


def generate_image_folder_thumbnail(cover_path: Path, output_path: Path) -> str:
    """Build a safe first-frame thumbnail for an image-folder book."""
    sanitized_source = output_path.with_suffix(".imgfolder_cover_sanitized.png")
    try:
        sanitize_result = sanitize_image_for_ui(cover_path, sanitized_source)
        if not sanitize_result.ok or not sanitize_result.output_path:
            raise OSError(sanitize_result.message or f"Unable to decode image: {cover_path}")
        resampling = getattr(Image, "Resampling", None)
        lanczos = resampling.LANCZOS if resampling is not None else Image.LANCZOS
        with Image.open(sanitize_result.output_path) as image:
            thumbnail = image.convert("RGB")
            thumbnail.thumbnail((420, 620), lanczos)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            thumbnail.save(output_path, format="WEBP", quality=80, method=4)
        return output_path.resolve(strict=False).as_uri()
    finally:
        try:
            sanitized_source.unlink(missing_ok=True)
        except OSError:
            pass


def cleanup_library_thumbnails(
    repository: LibraryRepository,
    *,
    roots: list[str] | None = None,
    progress_cb=None,
) -> ThumbnailTaskResult:
    result = ThumbnailTaskResult(task_kind="cleanup", task_scope="library")
    records = repository.list_active_books_for_thumbnail_task(roots=roots)
    result.total = len(records)

    for index, record in enumerate(records, start=1):
        source_path = str(record.get("path") or "")
        if progress_cb is not None:
            progress_cb(index, result.total, source_path)
        thumb_file = uri_to_path(record.get("thumbnail_path"))
        try:
            if thumb_file is not None:
                if not safe_unlink_under_preview(thumb_file, repository.preview_dir):
                    result.failed += 1
                    result.errors.append(f"Refused delete outside preview dir: {thumb_file}")
                    continue
            result.succeeded += 1
        except OSError as exc:
            result.failed += 1
            result.errors.append(f"Delete failed: {thumb_file} -> {exc}")

    try:
        repository.clear_all_thumbnail_paths(roots=roots)
    except Exception as exc:  # noqa: BLE001
        result.failed += 1
        result.errors.append(f"Database thumbnail_path cleanup failed: {exc}")

    return result


def regenerate_library_thumbnails(
    repository: LibraryRepository,
    *,
    roots: list[str] | None = None,
    progress_cb=None,
) -> ThumbnailTaskResult:
    result = ThumbnailTaskResult(task_kind="regenerate", task_scope="library")
    records = repository.list_active_books_for_thumbnail_task(roots=roots)
    result.total = len(records)

    for index, record in enumerate(records, start=1):
        book_id = int(record["id"])
        source_path = str(record["path"])
        extension = str(record["extension"] or "").lower()
        title_fallback = str(record.get("title") or record.get("file_name") or "")

        if progress_cb is not None:
            progress_cb(index, result.total, source_path)

        source = Path(source_path)
        if extension == IMAGE_FOLDER_BOOK_EXTENSION:
            manual_thumbnail = uri_to_path(record.get("thumbnail_path"))
            if (
                str(record.get("cover_source") or "") == "manual"
                and manual_thumbnail is not None
                and manual_thumbnail.exists()
                and manual_thumbnail.is_file()
            ):
                result.skipped += 1
                continue
            cover_path = Path(str(record.get("cover_image_path") or ""))
            if not source.exists() or not source.is_dir() or not cover_path.exists() or not cover_path.is_file():
                result.skipped += 1
                continue
            output_path = build_thumbnail_output_path(repository.preview_dir, source_path)
            try:
                thumbnail_path = generate_image_folder_thumbnail(cover_path, output_path)
                cover_stat = cover_path.stat()
                repository.update_book_thumbnail_state(
                    book_id,
                    thumbnail_path=thumbnail_path,
                    cover_source=None,
                    cover_fingerprint=f"{int(cover_stat.st_size)}:{int(cover_stat.st_mtime_ns)}",
                )
                result.succeeded += 1
            except Exception as exc:  # noqa: BLE001
                result.failed += 1
                repository.update_book_thumbnail_state(
                    book_id,
                    thumbnail_path=None,
                    cover_source=None,
                    cover_fingerprint=None,
                )
                result.errors.append(f"Regenerate failed: {cover_path} -> {exc}")
            continue

        if not source.exists() or not source.is_file():
            result.skipped += 1
            continue

        if get_library_format_handler(source, extension) is None:
            result.skipped += 1
            continue

        output_path = build_thumbnail_output_path(repository.preview_dir, source_path)
        try:
            thumbnail_path = regenerate_thumbnail_for_record(
                extension=extension,
                source_path=source_path,
                output_path=str(output_path),
                title_fallback=title_fallback,
            )
            repository.update_book_thumbnail_path(book_id, thumbnail_path)
            result.succeeded += 1
        except Exception as exc:  # noqa: BLE001
            result.failed += 1
            repository.update_book_thumbnail_path(book_id, None)
            result.errors.append(f"Regenerate failed: {source_path} -> {exc}")

    return result


def cleanup_text_novel_thumbnails(
    repository: LibraryRepository,
    *,
    roots: list[str] | None = None,
    progress_cb=None,
) -> ThumbnailTaskResult:
    result = ThumbnailTaskResult(task_kind="cleanup", task_scope="text_novel")
    records = repository.list_active_text_novels_for_thumbnail_task(roots=roots)
    result.total = len(records)

    for index, record in enumerate(records, start=1):
        source_path = str(record.get("path") or "")
        if progress_cb is not None:
            progress_cb(index, result.total, source_path)
        thumb_file = uri_to_path(record.get("thumbnail_path"))
        try:
            if thumb_file is not None and not safe_unlink_under_preview(thumb_file, repository.preview_dir):
                result.failed += 1
                result.errors.append(f"Refused delete outside preview dir: {thumb_file}")
                continue
            repository.update_book_thumbnail_state(
                int(record["id"]),
                thumbnail_path=None,
                cover_source=None,
                cover_fingerprint=None,
            )
            result.succeeded += 1
        except OSError as exc:
            result.failed += 1
            result.errors.append(f"Delete failed: {thumb_file} -> {exc}")

    return result


def regenerate_text_novel_thumbnails(
    repository: LibraryRepository,
    *,
    roots: list[str] | None = None,
    progress_cb=None,
) -> ThumbnailTaskResult:
    result = ThumbnailTaskResult(task_kind="regenerate", task_scope="text_novel")
    records = repository.list_active_text_novels_for_thumbnail_task(roots=roots)
    result.total = len(records)

    for index, record in enumerate(records, start=1):
        book_id = int(record["id"])
        source_path = str(record.get("path") or "")
        if progress_cb is not None:
            progress_cb(index, result.total, source_path)

        text_path = Path(source_path)
        if not text_path.exists() or not text_path.is_file():
            result.skipped += 1
            continue

        existing_thumbnail = str(record.get("thumbnail_path") or "")
        existing_file = uri_to_path(existing_thumbnail)
        manual_cover = (
            str(record.get("cover_source") or "") == "manual"
            and existing_file is not None
            and existing_file.is_file()
        )
        if manual_cover:
            result.skipped += 1
            continue

        sidecar = find_text_cover(text_path)
        if sidecar is None:
            if existing_file is not None:
                safe_unlink_under_preview(existing_file, repository.preview_dir)
            repository.update_book_thumbnail_state(
                book_id,
                thumbnail_path=None,
                cover_source=None,
                cover_fingerprint=None,
            )
            result.skipped += 1
            continue

        try:
            output_path = text_thumbnail_output_path(repository, source_path)
            thumbnail_path = generate_text_cover_thumbnail(sidecar, output_path)
            repository.update_book_thumbnail_state(
                book_id,
                thumbnail_path=thumbnail_path,
                cover_source="sidecar",
                cover_fingerprint=text_cover_fingerprint(sidecar),
            )
            if existing_file is not None and existing_file != output_path:
                safe_unlink_under_preview(existing_file, repository.preview_dir)
            result.succeeded += 1
        except Exception as exc:  # noqa: BLE001
            result.failed += 1
            result.errors.append(f"Text novel regenerate failed: {sidecar} -> {exc}")

    return result


def cleanup_comic_thumbnails(
    repository: LibraryRepository,
    *,
    roots: list[str] | None = None,
    progress_cb=None,
) -> ThumbnailTaskResult:
    result = ThumbnailTaskResult(task_kind="cleanup", task_scope="comic")
    records = repository.list_active_comics_for_thumbnail_task(roots=roots)
    result.total = len(records)

    for index, record in enumerate(records, start=1):
        source_path = str(record.get("path") or "")
        if progress_cb is not None:
            progress_cb(index, result.total, source_path)
        thumb_file = uri_to_path(record.get("thumbnail_path"))
        if str(record.get("media_kind") or "") == COMIC_MEDIA_KIND_VIDEO:
            # Video rows key their frame cache on the video path, not a cover image.
            candidates = (
                thumb_file,
                build_preview_path(
                    preview_root=repository.preview_dir,
                    resource_type="comic",
                    variant="compressed",
                    source_key=source_path,
                    extension=".webp",
                ),
                build_preview_path(
                    preview_root=repository.preview_dir,
                    resource_type="comic",
                    variant="compressed",
                    source_key=source_path,
                    extension=".png",
                ),
            )
            try:
                for candidate in candidates:
                    if candidate is None:
                        continue
                    # Frame caches never live outside preview_dir; a miss is not an error.
                    safe_unlink_under_preview(candidate, repository.preview_dir)
                result.succeeded += 1
            except OSError as exc:
                result.failed += 1
                result.errors.append(f"Delete failed: {thumb_file} -> {exc}")
            continue
        cover_source = Path(str(record.get("cover_image_path") or ""))
        original_file = build_preview_path(
            preview_root=repository.preview_dir,
            resource_type="comic",
            variant="original",
            source_key=str(record.get("cover_image_path") or ""),
            extension=cover_source.suffix,
        )
        compressed_file = build_preview_path(
            preview_root=repository.preview_dir,
            resource_type="comic",
            variant="compressed",
            source_key=str(record.get("cover_image_path") or ""),
            extension=".webp",
        )
        try:
            for candidate in (thumb_file, original_file, compressed_file):
                if candidate is None:
                    continue
                if not safe_unlink_under_preview(candidate, repository.preview_dir):
                    result.failed += 1
                    result.errors.append(f"Refused delete outside preview dir: {candidate}")
                    continue
            result.succeeded += 1
        except OSError as exc:
            result.failed += 1
            result.errors.append(f"Delete failed: {thumb_file} -> {exc}")

    try:
        repository.clear_all_comic_thumbnail_paths(roots=roots)
    except Exception as exc:  # noqa: BLE001
        result.failed += 1
        result.errors.append(f"Comic thumbnail_path cleanup failed: {exc}")

    return result


def regenerate_comic_thumbnails(
    repository: LibraryRepository,
    *,
    roots: list[str] | None = None,
    only_missing: bool = False,
    workers: int | None = None,
    progress_cb=None,
) -> ThumbnailTaskResult:
    task_kind = "regenerate_missing" if only_missing else "regenerate"
    result = ThumbnailTaskResult(task_kind=task_kind, task_scope="comic")
    records = repository.list_active_comics_for_thumbnail_task(roots=roots)
    selected = [record for record in records if _should_regenerate_comic_record(record, only_missing=only_missing)]
    result.total = len(selected)
    if result.total <= 0:
        return result

    video_records = [r for r in selected if str(r.get("media_kind") or "") == COMIC_MEDIA_KIND_VIDEO]
    image_records = [r for r in selected if str(r.get("media_kind") or "") != COMIC_MEDIA_KIND_VIDEO]
    completed = 0

    # Videos decode through QtMultimedia on this thread: one QMediaPlayer per file with a
    # local event loop, so serial execution keeps memory bounded and avoids plugin races.
    for record in video_records:
        completed += 1
        comic_id = int(record["id"])
        video_path = str(record.get("path") or "")
        if progress_cb is not None:
            progress_cb(completed, result.total, video_path)
        try:
            payload = render_video_first_frame(repository.preview_dir, dict(record))
        except Exception as exc:  # noqa: BLE001
            result.failed += 1
            result.errors.append(f"Video first frame failed: {video_path} -> {exc}")
            continue

        duration_ms = int(payload.get("duration_ms") or 0)
        media_width = int(payload.get("media_width") or 0)
        media_height = int(payload.get("media_height") or 0)
        fingerprint = str(payload.get("cover_fingerprint") or "")
        status = str(payload.get("status") or "failed")
        if status == "ok":
            repository.update_comic_video_metadata(
                comic_id,
                duration_ms=duration_ms,
                media_width=media_width,
                media_height=media_height,
                thumbnail_path=str(payload.get("thumbnail_uri") or "") or None,
                cover_fingerprint=fingerprint or None,
                touch_thumbnail=True,
            )
            result.succeeded += 1
            continue
        if status == "skipped":
            # Source disappeared between scan and thumbnail task; keep the row untouched.
            repository.update_comic_thumbnail_path(comic_id, None)
            result.skipped += 1
            continue
        # Failed decode: still store whatever duration/resolution the backend reported so
        # the detail panel can show "时长" even without a cover image.
        repository.update_comic_video_metadata(
            comic_id,
            duration_ms=duration_ms or None,
            media_width=media_width or None,
            media_height=media_height or None,
            thumbnail_path=None,
            cover_fingerprint=fingerprint or None,
            touch_thumbnail=True,
        )
        result.failed += 1
        result.errors.append(
            f"Video first frame failed: {video_path} -> {payload.get('error') or 'unknown error'}"
        )

    if not image_records:
        return result

    worker_count = _normalize_worker_count(workers)
    futures = {}
    executor = ThreadPoolExecutor(max_workers=worker_count)
    try:
        for record in image_records:
            future = executor.submit(_render_comic_thumbnail, repository.preview_dir, record)
            futures[future] = record

        for future in as_completed(futures):
            record = futures[future]
            completed += 1
            comic_id = int(record["id"])
            source_path = str(record.get("cover_image_path") or "")
            display_path = str(record.get("path") or source_path)
            if progress_cb is not None:
                progress_cb(completed, result.total, display_path)
            try:
                payload = future.result()
            except Exception as exc:  # noqa: BLE001
                result.failed += 1
                result.errors.append(f"Comic regenerate failed: {source_path} -> {exc}")
                continue

            status = str(payload.get("status") or "failed")
            if status == "skipped":
                result.skipped += 1
                repository.update_comic_thumbnail_path(comic_id, None)
                continue
            if status == "failed":
                result.failed += 1
                error_message = str(payload.get("error") or "unknown error")
                result.errors.append(f"Comic regenerate failed: {source_path} -> {error_message}")
                fallback_uri = payload.get("fallback_uri")
                if isinstance(fallback_uri, str) and fallback_uri.strip():
                    repository.update_comic_thumbnail_path(comic_id, fallback_uri)
                else:
                    repository.update_comic_thumbnail_path(comic_id, None)
                continue

            thumbnail_uri = str(payload.get("thumbnail_uri") or "")
            cover_fingerprint = str(payload.get("cover_fingerprint") or "")
            repository.update_comic_thumbnail_state(
                comic_id,
                thumbnail_path=thumbnail_uri or None,
                cover_fingerprint=cover_fingerprint or None,
            )
            original_path = payload.get("original_path")
            if isinstance(original_path, str) and original_path.strip():
                safe_unlink_under_preview(Path(original_path), repository.preview_dir)
            result.succeeded += 1
    finally:
        # Without cancel_futures a cancelled task would still wait for every queued render.
        executor.shutdown(wait=True, cancel_futures=True)
    return result


def _normalize_worker_count(workers: int | None) -> int:
    if isinstance(workers, int) and workers > 0:
        return min(16, max(1, workers))
    cpu = os.cpu_count() or 4
    return max(2, min(8, cpu - 1))


def _cover_fingerprint(path: Path) -> str:
    stat = path.stat()
    return f"{int(stat.st_size)}:{int(stat.st_mtime)}"


def _should_regenerate_comic_record(
    record: dict[str, object],
    *,
    only_missing: bool,
    preview_dir: Path | None = None,
) -> bool:
    if str(record.get("media_kind") or "") == COMIC_MEDIA_KIND_VIDEO:
        return _should_regenerate_video_record(record, only_missing=only_missing)
    cover_key = str(record.get("cover_image_path") or "")
    comic_path = Path(str(record.get("path") or ""))
    is_cbz = comic_path.suffix.lower() == ".cbz" and "::" in cover_key
    if is_cbz:
        if not comic_path.exists() or not comic_path.is_file():
            return True
    else:
        source = Path(cover_key)
        if not source.exists() or not source.is_file():
            return True
    if not only_missing:
        return True

    thumbnail_uri = str(record.get("thumbnail_path") or "")
    if not thumbnail_uri:
        return True
    if is_preview_variant_uri(thumbnail_uri, resource_type="comic", variant="original"):
        return True
    thumb_path = uri_to_path(thumbnail_uri)
    if thumb_path is None or not thumb_path.exists() or not thumb_path.is_file():
        return True

    stored_fingerprint = str(record.get("cover_fingerprint") or "")
    if stored_fingerprint.startswith("manual:"):
        return False
    if is_cbz:
        try:
            from bookhub.library.metadata import file_size_mtime_token

            member = cover_key.split("::", 1)[1]
            current_fingerprint = f"{member}:{file_size_mtime_token(comic_path)}"
        except OSError:
            return True
        if not stored_fingerprint or stored_fingerprint != current_fingerprint:
            return True
        return False
    source = Path(cover_key)
    try:
        current_fingerprint = _cover_fingerprint(source)
    except OSError:
        return True
    if not stored_fingerprint or stored_fingerprint != current_fingerprint:
        return True
    return False


def _should_regenerate_video_record(record: dict[str, object], *, only_missing: bool) -> bool:
    """Video rows need a frame when the file changed or the stored WebP vanished."""
    video_path = Path(str(record.get("path") or ""))
    if not video_path.exists() or not video_path.is_file():
        return True
    if not only_missing:
        return True
    thumbnail_uri = str(record.get("thumbnail_path") or "")
    if not thumbnail_uri:
        return True
    if is_preview_variant_uri(thumbnail_uri, resource_type="comic", variant="original"):
        return True
    thumb_path = uri_to_path(thumbnail_uri)
    if thumb_path is None or not thumb_path.exists() or not thumb_path.is_file():
        return True
    stored_fingerprint = str(record.get("cover_fingerprint") or "")
    if stored_fingerprint.startswith("manual:"):
        return False
    try:
        current_fingerprint = _cover_fingerprint(video_path)
    except OSError:
        return True
    if not stored_fingerprint or stored_fingerprint != current_fingerprint:
        return True
    return False


def render_video_first_frame(preview_dir: Path, record: dict[str, object]) -> dict[str, object]:
    """Extract frame 0 for one video row and report the facts to persist."""
    video_path = Path(str(record.get("path") or ""))
    if not video_path.exists() or not video_path.is_file():
        return {"status": "skipped", "reason": "source missing"}
    output_path = build_preview_path(
        preview_root=preview_dir,
        resource_type="comic",
        variant="compressed",
        source_key=str(video_path),
        extension=".webp",
    )
    frame = extract_video_frame(video_path, output_path)
    try:
        fingerprint = _cover_fingerprint(video_path)
    except OSError:
        fingerprint = ""
    if not frame.ok:
        # Duration/resolution may still be known; the caller stores them anyway.
        return {
            "status": "failed",
            "error": frame.reason or "first frame unavailable",
            "duration_ms": int(frame.duration_ms or 0),
            "media_width": int(frame.width or 0),
            "media_height": int(frame.height or 0),
            "cover_fingerprint": fingerprint,
        }
    return {
        "status": "ok",
        "thumbnail_uri": str(frame.thumbnail_uri or ""),
        "duration_ms": int(frame.duration_ms or 0),
        "media_width": int(frame.width or 0),
        "media_height": int(frame.height or 0),
        "cover_fingerprint": fingerprint,
    }


def _render_comic_thumbnail(preview_dir: Path, record: dict[str, object]) -> dict[str, str]:
    cover_key = str(record.get("cover_image_path") or "")
    thumbnail_uri = str(record.get("thumbnail_path") or "")
    source = _materialize_comic_cover_file(preview_dir, record)
    if source is None:
        return {"status": "skipped"}

    output_path = build_preview_path(
        preview_root=preview_dir,
        resource_type="comic",
        variant="compressed",
        source_key=cover_key,
        extension=".webp",
    )
    original_path = build_preview_path(
        preview_root=preview_dir,
        resource_type="comic",
        variant="original",
        source_key=cover_key,
        extension=source.suffix,
    )
    sanitized_source = output_path.with_suffix(".comic_cover_sanitized.png")
    try:
        sanitize_result = sanitize_image_for_ui(source, sanitized_source)
        source_for_thumb = Path(sanitize_result.output_path) if sanitize_result.ok and sanitize_result.output_path else source
        with Image.open(str(source_for_thumb)) as img:
            img = img.convert("RGB")
            img.thumbnail((420, 620))
            output_path.parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path, format="WEBP", quality=80, method=4)
        comic_path = Path(str(record.get("path") or ""))
        if comic_path.suffix.lower() == ".cbz" and "::" in cover_key:
            from bookhub.library.metadata import file_size_mtime_token

            member = cover_key.split("::", 1)[1]
            cover_fingerprint = f"{member}:{file_size_mtime_token(comic_path)}"
        else:
            cover_fingerprint = _cover_fingerprint(source)
        return {
            "status": "ok",
            "thumbnail_uri": output_path.resolve(strict=False).as_uri(),
            "cover_fingerprint": cover_fingerprint,
            "original_path": str(original_path),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "status": "failed",
            "error": str(exc),
            "fallback_uri": thumbnail_uri,
        }
