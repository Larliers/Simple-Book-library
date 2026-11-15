from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import os

from PIL import Image

from bookhub.library.media_sanitizer import sanitize_image_for_ui
from bookhub.library.formats.registry import get_library_format_handler
from bookhub.library.metadata import regenerate_thumbnail_for_record
from bookhub.library.models import IMAGE_FOLDER_BOOK_EXTENSION, ThumbnailTaskResult
from bookhub.library.formats.cbz import prepare_cbz_for_external_viewer, read_cbz_cover_bytes
from bookhub.library.preview_cache_migrate import safe_unlink_under_preview
from bookhub.library.preview_paths import build_preview_path, is_preview_variant_uri, uri_to_path
from bookhub.library.repository import LibraryRepository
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
    """Return a local image path suitable for external open (folder comic or CBZ)."""
    cover_key = str(record.get("cover_image_path") or "")
    comic_path = Path(str(record.get("path") or ""))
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

    worker_count = _normalize_worker_count(workers)
    futures = {}
    executor = ThreadPoolExecutor(max_workers=worker_count)
    try:
        for record in selected:
            future = executor.submit(_render_comic_thumbnail, repository.preview_dir, record)
            futures[future] = record

        completed = 0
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
