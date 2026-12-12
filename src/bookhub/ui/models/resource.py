from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class ResourceItem:
    resource_id: str
    title: str
    author: str = ""
    status: str = "UNREAD"
    tags: list[str] = field(default_factory=list)
    resource_type: str = "book"
    path: str = ""
    thumbnail_path: str | None = None
    publisher: str | None = None
    language: str | None = None
    is_missing: bool = False
    file_name: str = ""
    extension: str = ""
    info_text: str | None = None
    cover_image_path: str | None = None
    image_count: int = 0
    series: str = ""
    # Experimental comic video scan: ``image_folder`` / ``cbz`` / ``video``.
    media_kind: str = ""
    duration_ms: int = 0
    media_width: int = 0
    media_height: int = 0
    # Effective source mtime (folder_modified_at or folder_mtime); video segment sorting.
    media_mtime: int = 0
