from __future__ import annotations

import json
import hashlib
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from pypinyin import Style, lazy_pinyin

from bookhub.app_paths import default_db_path, default_scan_report_path
from bookhub.library.collection_rules import (
    available_collection_rule_fields,
    matches_collection_rule,
    source_name_for_record,
    validate_collection_rule,
)
from bookhub.library.data_paths import DEFAULT_PREVIEW_DIR, resolve_preview_dir
from bookhub.library.error_logs import append_scan_log
from bookhub.library.models import (
    COMIC_MEDIA_KIND_CBZ,
    COMIC_MEDIA_KIND_IMAGE_FOLDER,
    COMIC_MEDIA_KIND_VIDEO,
    COMIC_MEDIA_KINDS,
    COMIC_SCAN_STRATEGIES,
    COMIC_SCAN_STRATEGY_SNAPSHOT,
    COMIC_TITLE_CONFLICT_POLICIES,
    COMIC_TITLE_CONFLICT_SKIP_INCOMING,
    HASH_STRATEGIES,
    HASH_STRATEGY_QUICK,
    DEFAULT_TEXT_PREVIEW_CHARS,
    TEXT_ENCODING_PREFERENCES,
    TEXT_ENCODING_SIMPLIFIED,
    TEXT_PREVIEW_CHAR_OPTIONS,
    ComicScanStrategy,
    HashStrategy,
    normalize_comic_media_kind,
)
from bookhub.library.preview_paths import ensure_preview_structure

DEFAULT_SCAN_DEPTH = 2
SCAN_DEPTH_MIN = 1
SCAN_DEPTH_MAX = 3
DEFAULT_CARD_SPACING = 18
CARD_SPACING_MIN = 6
CARD_SPACING_MAX = 40
DEFAULT_TOPBAR_SEARCH_FONT_SIZE = 15
TOPBAR_SEARCH_FONT_SIZE_MIN = 12
TOPBAR_SEARCH_FONT_SIZE_MAX = 20
DEFAULT_COVER_SELECTED_BORDER_WIDTH = 2
COVER_SELECTED_BORDER_WIDTH_MIN = 1
COVER_SELECTED_BORDER_WIDTH_MAX = 6
# Empty color means "follow the active skin".
DEFAULT_COVER_SELECTED_BORDER_COLOR = ""
DEFAULT_GRID_COLUMNS = 0  # 0 = auto (fit by max card width)
GRID_COLUMN_OPTIONS = {0, 4, 5, 6, 7, 8, 10, 12}
DEFAULT_VIEWPORT_BUFFER_SCREENS = 2
VIEWPORT_BUFFER_SCREEN_OPTIONS = {1, 2, 3, 4, 5, 6}
UI_DEFAULTS_MIGRATION_KEY = "ui_defaults_migration_v1"
SIDEBAR_TITLE_MAX_LENGTH = 32
COLLECTION_KIND_BOOK = "book"
COLLECTION_KIND_TEXT_NOVEL = "text_novel"
COLLECTION_KIND_COMIC = "comic"
ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR = "text_novel_author"
AUTHOR_ARCHIVE_ENABLED_SETTING = "text_novel_author_archive_enabled"
TAG_HIGHLIGHTS_SETTING = "tag_highlights"
IGNORED_TAGS_SETTING = "ignored_tags"
TAG_HIGHLIGHT_COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")
TAG_HIGHLIGHT_PRESET_COLORS = frozenset({"#ffe58a", "#bfeacf", "#f7c7d8", "#c8e2fa", "#dacdf7"})
BOOK_FIELD_SORT_ORDERS = frozenset(
    {
        "file_mtime_asc",
        "file_mtime_desc",
        "title_asc",
        "title_desc",
        "author_asc",
        "author_desc",
        "tags_asc",
        "tags_desc",
        "path_asc",
        "path_desc",
    }
)
TEXT_NOVEL_FIELD_SORT_ORDERS = BOOK_FIELD_SORT_ORDERS | {"series_asc", "series_desc"}
# Experimental video segment keeps its own whitelist so manga sorting never accepts
# duration keys (manga folders have no runtime to compare).
COMIC_VIDEO_SORT_ORDERS = frozenset(
    {
        "folder_mtime_asc",
        "folder_mtime_desc",
        "folder_name_asc",
        "folder_name_desc",
        "duration_asc",
        "duration_desc",
    }
)
DEFAULT_COMIC_VIDEO_SORT_ORDER = "folder_name_asc"
COLLECTION_KINDS = frozenset(
    {COLLECTION_KIND_BOOK, COLLECTION_KIND_TEXT_NOVEL, COLLECTION_KIND_COMIC}
)
TAG_MANAGER_SCOPE_KEYS = ("library", "text_novel", "comic")
DEFAULT_TAG_MANAGER_SCOPES = {key: True for key in TAG_MANAGER_SCOPE_KEYS}
_LEGACY_FIELD_TAG_RE = re.compile(r"^(author|publisher|language|series)\s*[:：]", re.IGNORECASE)
DEFAULT_FAVORITES_COLLECTION_NAME = "收藏"
FAVORITES_MIGRATED_SETTING = "favorites_migrated_to_collections"
SHORTCUT_ACTION_IDS = (
    "exit_collection",
    "reopen_recent_collection",
    "open_resource",
    "open_folder",
    "quick_add",
    "edit_cover",
    "remove_from_collection",
    "remove_from_library",
    "focus_search",
    "clear_search",
    "go_library",
    "go_text_novel",
    "go_comic",
)
DEFAULT_SHORTCUT_BINDINGS = {
    "focus_search": "Ctrl+KeyF",
    "clear_search": "Ctrl+Shift+KeyF",
    "go_library": "Alt+Digit1",
    "go_text_novel": "Alt+Digit2",
    "go_comic": "Alt+Digit3",
}
SHORTCUT_MOUSE_TOKENS = frozenset({"MouseBack", "MouseForward"})
SHORTCUT_MODIFIERS = ("Ctrl", "Alt", "Shift", "Meta")
SHORTCUT_KEY_CODES = frozenset(
    {f"Key{letter}" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    | {f"Digit{digit}" for digit in "0123456789"}
    | {f"Numpad{digit}" for digit in "0123456789"}
    | {f"F{number}" for number in range(1, 25)}
    | {
        "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight",
        "Home", "End", "PageUp", "PageDown", "Insert", "Delete", "Backspace",
        "Backquote", "Minus", "Equal", "BracketLeft", "BracketRight", "Backslash",
        "Semicolon", "Quote", "Comma", "Period", "Slash",
        "NumpadAdd", "NumpadSubtract", "NumpadMultiply", "NumpadDivide", "NumpadDecimal",
    }
)
RESERVED_SHORTCUT_TOKENS = frozenset(
    {
        "F5", "Ctrl+KeyR", "Ctrl+KeyW", "Ctrl+KeyQ",
        "Ctrl+Equal", "Ctrl+Shift+Equal", "Ctrl+Minus", "Ctrl+Digit0", "Ctrl+Numpad0",
        "Ctrl+NumpadAdd", "Ctrl+NumpadSubtract", "Alt+F4",
    }
)

DEFAULT_DB_PATH = default_db_path()
DEFAULT_SCAN_REPORT_PATH = default_scan_report_path()


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_collection_kind(kind: str | None) -> str:
    value = str(kind or COLLECTION_KIND_BOOK).strip().lower()
    if value not in COLLECTION_KINDS:
        return COLLECTION_KIND_BOOK
    return value


def book_collection_kind(resource_type: str | None) -> str:
    if str(resource_type or "").strip() == COLLECTION_KIND_TEXT_NOVEL:
        return COLLECTION_KIND_TEXT_NOVEL
    return COLLECTION_KIND_BOOK


def is_valid_shortcut_input_token(input_token: str) -> bool:
    token = str(input_token or "")
    if not token:
        return True
    if token in SHORTCUT_MOUSE_TOKENS:
        return True
    if token in RESERVED_SHORTCUT_TOKENS:
        return False
    parts = token.split("+")
    key_code = parts[-1]
    modifiers = parts[:-1]
    expected_modifiers = [name for name in SHORTCUT_MODIFIERS if name in modifiers]
    return modifiers == expected_modifiers and key_code in SHORTCUT_KEY_CODES


def _normalize_sidebar_title(title: Any) -> str:
    return str(title or "").replace("\r", " ").replace("\n", " ").strip()


def _normalize_scan_depth(value: int | str | None) -> int:
    try:
        parsed = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        parsed = DEFAULT_SCAN_DEPTH
    return min(SCAN_DEPTH_MAX, max(SCAN_DEPTH_MIN, parsed))


def _normalize_text_preview_chars(value: int | str | None) -> int:
    try:
        parsed = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return DEFAULT_TEXT_PREVIEW_CHARS
    return parsed if parsed in TEXT_PREVIEW_CHAR_OPTIONS else DEFAULT_TEXT_PREVIEW_CHARS


def _normalize_card_spacing(value: int | str | None) -> int:
    try:
        spacing = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        spacing = DEFAULT_CARD_SPACING
    return min(CARD_SPACING_MAX, max(CARD_SPACING_MIN, spacing))


def _normalize_topbar_search_font_size(value: int | str | None) -> int:
    try:
        size = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        size = DEFAULT_TOPBAR_SEARCH_FONT_SIZE
    return min(TOPBAR_SEARCH_FONT_SIZE_MAX, max(TOPBAR_SEARCH_FONT_SIZE_MIN, size))


def _normalize_cover_selected_border_width(value: int | str | None) -> int:
    try:
        width = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        width = DEFAULT_COVER_SELECTED_BORDER_WIDTH
    return min(COVER_SELECTED_BORDER_WIDTH_MAX, max(COVER_SELECTED_BORDER_WIDTH_MIN, width))


def _normalize_cover_selected_border_color(value: str | None) -> str:
    text = str(value or "").strip().upper()
    if not text:
        return ""
    if text.startswith("#"):
        text = text[1:]
    if len(text) != 6:
        return DEFAULT_COVER_SELECTED_BORDER_COLOR
    valid = "0123456789ABCDEF"
    if any(ch not in valid for ch in text):
        return DEFAULT_COVER_SELECTED_BORDER_COLOR
    return f"#{text}"


class LibraryRepository:
    def __init__(
        self,
        db_path: str | Path | None = None,
        scan_report_path: str | Path | None = None,
        preview_dir: str | Path | None = None,
    ) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.scan_report_path = Path(scan_report_path) if scan_report_path else DEFAULT_SCAN_REPORT_PATH
        self._preview_dir_override = Path(preview_dir) if preview_dir is not None else None
        self.preview_dir = DEFAULT_PREVIEW_DIR.resolve(strict=False)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.scan_report_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._init_collections_tables()
        self._migrate_typed_collections()
        self._ensure_defaults()
        self.backfill_book_file_mtime()
        self._apply_preview_dir_from_settings_or_override()
        self.purge_marked_missing_records()

    def _apply_preview_dir_from_settings_or_override(self) -> None:
        if self._preview_dir_override is not None:
            resolved, _used_default = resolve_preview_dir(str(self._preview_dir_override), create=True)
        else:
            raw = self.get_preview_cache_dir_setting()
            resolved, _used_default = resolve_preview_dir(raw or None, create=True)
        self.preview_dir = resolved
        ensure_preview_structure(self.preview_dir)

    def get_preview_cache_dir_setting(self) -> str:
        raw = self.get_setting("preview_cache_dir", "")
        return str(raw or "").strip()

    def set_preview_cache_dir(self, path: str | None) -> None:
        text = str(path or "").strip()
        self.set_setting("preview_cache_dir", text)

    def get_preview_dir_effective(self) -> Path:
        return self.preview_dir.resolve(strict=False)

    def iter_thumbnail_uris(self, *, limit: int | None = None) -> list[str]:
        uris: list[str] = []
        with self._connection() as conn:
            book_sql = "SELECT thumbnail_path FROM books WHERE thumbnail_path IS NOT NULL AND thumbnail_path != ''"
            comic_sql = "SELECT thumbnail_path FROM comics WHERE thumbnail_path IS NOT NULL AND thumbnail_path != ''"
            if limit is not None and limit > 0:
                book_sql += f" LIMIT {int(limit)}"
                comic_sql += f" LIMIT {int(limit)}"
            for row in conn.execute(book_sql).fetchall():
                uris.append(str(row["thumbnail_path"]))
            for row in conn.execute(comic_sql).fetchall():
                uris.append(str(row["thumbnail_path"]))
        return uris

    def rewrite_thumbnail_uris_for_root_move(self, old_root: Path, new_root: Path) -> int:
        """Rewrite books/comics thumbnail_path URIs that live under old_root to new_root."""
        from bookhub.library.preview_cache_migrate import rewire_thumbnail_uri

        rewritten = 0
        old_resolved = Path(old_root).resolve(strict=False)
        new_resolved = Path(new_root).resolve(strict=False)
        with self._connection() as conn:
            for table in ("books", "comics"):
                rows = conn.execute(
                    f"SELECT id, thumbnail_path FROM {table} "  # noqa: S608
                    "WHERE thumbnail_path IS NOT NULL AND thumbnail_path != ''"
                ).fetchall()
                for row in rows:
                    old_uri = str(row["thumbnail_path"] or "")
                    new_uri = rewire_thumbnail_uri(old_uri, old_resolved, new_resolved)
                    if new_uri is None or new_uri == old_uri:
                        continue
                    conn.execute(
                        f"UPDATE {table} SET thumbnail_path = ?, updated_at = ? WHERE id = ?",  # noqa: S608
                        (new_uri, now_utc_iso(), int(row["id"])),
                    )
                    rewritten += 1
        return rewritten

    def purge_marked_missing_records(self) -> int:
        """Delete legacy is_missing=1 rows (product rule: missing sources are removed, not restored)."""
        with self._connection() as conn:
            book_rows = conn.execute("SELECT id, title, path FROM books WHERE is_missing = 1").fetchall()
            comic_rows = conn.execute("SELECT id, title, path FROM comics WHERE is_missing = 1").fetchall()
            book_ids = [int(row["id"]) for row in book_rows]
            comic_ids = [int(row["id"]) for row in comic_rows]
            if book_ids:
                self._purge_book_links(conn, book_ids)
                placeholders = ",".join(["?"] * len(book_ids))
                conn.execute(f"DELETE FROM books WHERE id IN ({placeholders})", tuple(book_ids))  # noqa: S608
            if comic_ids:
                self._purge_comic_links(conn, comic_ids)
                placeholders = ",".join(["?"] * len(comic_ids))
                conn.execute(f"DELETE FROM comics WHERE id IN ({placeholders})", tuple(comic_ids))  # noqa: S608
        deleted = len(book_ids) + len(comic_ids)
        if deleted > 0:
            for row in book_rows:
                append_scan_log(
                    "missing_removed | type=book | title="
                    f"{row['title'] or 'Unknown'} | path={row['path'] or ''} | reason=legacy is_missing purged"
                )
            for row in comic_rows:
                append_scan_log(
                    "missing_removed | type=comic_folder | title="
                    f"{row['title'] or 'Unknown'} | path={row['path'] or ''} | reason=legacy is_missing purged"
                )
        return deleted

    @contextmanager
    def _connection(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _purge_book_links(conn: sqlite3.Connection, book_ids: list[int]) -> None:
        ids = [int(item) for item in book_ids if int(item) > 0]
        if not ids:
            return
        placeholders = ",".join(["?"] * len(ids))
        conn.execute(f"DELETE FROM favorite_books WHERE book_id IN ({placeholders})", tuple(ids))  # noqa: S608
        conn.execute(f"DELETE FROM collection_books WHERE book_id IN ({placeholders})", tuple(ids))  # noqa: S608
        conn.execute(f"DELETE FROM collection_rule_book_exclusions WHERE book_id IN ({placeholders})", tuple(ids))  # noqa: S608

    @staticmethod
    def _purge_comic_links(conn: sqlite3.Connection, comic_ids: list[int]) -> None:
        ids = [int(item) for item in comic_ids if int(item) > 0]
        if not ids:
            return
        placeholders = ",".join(["?"] * len(ids))
        conn.execute(f"DELETE FROM favorite_comics WHERE comic_id IN ({placeholders})", tuple(ids))  # noqa: S608
        conn.execute(f"DELETE FROM collection_comics WHERE comic_id IN ({placeholders})", tuple(ids))  # noqa: S608
        conn.execute(f"DELETE FROM collection_rule_comic_exclusions WHERE comic_id IN ({placeholders})", tuple(ids))  # noqa: S608

    def _cleanup_orphan_links(self, conn: sqlite3.Connection) -> None:
        tables = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "favorite_books" in tables and "books" in tables:
            conn.execute("DELETE FROM favorite_books WHERE book_id NOT IN (SELECT id FROM books)")
        if "collection_books" in tables and "books" in tables:
            conn.execute("DELETE FROM collection_books WHERE book_id NOT IN (SELECT id FROM books)")
        if "favorite_comics" in tables and "comics" in tables:
            conn.execute("DELETE FROM favorite_comics WHERE comic_id NOT IN (SELECT id FROM comics)")
        if "collection_comics" in tables and "comics" in tables:
            conn.execute("DELETE FROM collection_comics WHERE comic_id NOT IN (SELECT id FROM comics)")
        if "collection_comics" in tables and "collections" in tables:
            conn.execute(
                "DELETE FROM collection_comics WHERE collection_id NOT IN (SELECT id FROM collections)"
            )
        if "collection_rule_book_exclusions" in tables and "books" in tables:
            conn.execute(
                "DELETE FROM collection_rule_book_exclusions WHERE book_id NOT IN (SELECT id FROM books)"
            )
        if "collection_rule_comic_exclusions" in tables and "comics" in tables:
            conn.execute(
                "DELETE FROM collection_rule_comic_exclusions WHERE comic_id NOT IN (SELECT id FROM comics)"
            )

    def _init_db(self) -> None:
        with self._connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS library_roots (
                    path TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS comic_roots (
                    path TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS text_roots (
                    path TEXT PRIMARY KEY,
                    rules_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_id TEXT NOT NULL UNIQUE,
                    file_name TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    title TEXT,
                    author TEXT,
                    series TEXT,
                    publisher TEXT,
                    language TEXT,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    import_tags_json TEXT NOT NULL DEFAULT '[]',
                    manual_tags_json TEXT NOT NULL DEFAULT '[]',
                    hidden_tags_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'UNREAD',
                    resource_type TEXT NOT NULL DEFAULT 'book',
                    path TEXT NOT NULL UNIQUE,
                    thumbnail_path TEXT,
                    cover_image_path TEXT,
                    cover_source TEXT,
                    cover_fingerprint TEXT,
                    info_text TEXT,
                    is_missing INTEGER NOT NULL DEFAULT 0,
                    missing_reason TEXT,
                    fingerprint_sha256 TEXT,
                    fingerprint_size_mtime TEXT,
                    fingerprint_quick TEXT,
                    file_mtime INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_books_name_ext ON books(file_name, extension);
                CREATE INDEX IF NOT EXISTS idx_books_missing ON books(is_missing);
                CREATE INDEX IF NOT EXISTS idx_books_fp_sha256 ON books(fingerprint_sha256);
                CREATE INDEX IF NOT EXISTS idx_books_fp_size_mtime ON books(fingerprint_size_mtime);
                CREATE INDEX IF NOT EXISTS idx_books_fp_quick ON books(fingerprint_quick);

                CREATE TABLE IF NOT EXISTS comics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_id TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    path TEXT NOT NULL UNIQUE,
                    comic_root TEXT,
                    media_kind TEXT NOT NULL DEFAULT 'image_folder',
                    cover_image_path TEXT,
                    thumbnail_path TEXT,
                    cover_fingerprint TEXT,
                    folder_size_mtime TEXT,
                    folder_mtime INTEGER NOT NULL DEFAULT 0,
                    folder_modified_at INTEGER NOT NULL DEFAULT 0,
                    image_count INTEGER NOT NULL DEFAULT 0,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    media_width INTEGER NOT NULL DEFAULT 0,
                    media_height INTEGER NOT NULL DEFAULT 0,
                    info_text TEXT,
                    is_missing INTEGER NOT NULL DEFAULT 0,
                    missing_reason TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_comics_title ON comics(title);
                CREATE INDEX IF NOT EXISTS idx_comics_missing ON comics(is_missing);

                CREATE TABLE IF NOT EXISTS favorite_comics (
                    comic_id INTEGER PRIMARY KEY,
                    added_at TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (comic_id) REFERENCES comics(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS scan_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    trigger TEXT NOT NULL,
                    summary_json TEXT NOT NULL
                );
                """
            )
            self._ensure_column(conn, "books", "info_text", "ALTER TABLE books ADD COLUMN info_text TEXT")
            self._ensure_column(conn, "books", "series", "ALTER TABLE books ADD COLUMN series TEXT")
            self._ensure_column(
                conn, "books", "import_tags_json",
                "ALTER TABLE books ADD COLUMN import_tags_json TEXT NOT NULL DEFAULT '[]'",
            )
            legacy_tags = self._ensure_column(
                conn, "books", "manual_tags_json",
                "ALTER TABLE books ADD COLUMN manual_tags_json TEXT NOT NULL DEFAULT '[]'",
            )
            self._ensure_column(
                conn, "books", "hidden_tags_json",
                "ALTER TABLE books ADD COLUMN hidden_tags_json TEXT NOT NULL DEFAULT '[]'",
            )
            if legacy_tags:
                conn.execute(
                    "UPDATE books SET manual_tags_json = tags_json "
                    "WHERE COALESCE(resource_type, '') = 'text_novel'"
                )
            self._ensure_column(conn, "books", "cover_source", "ALTER TABLE books ADD COLUMN cover_source TEXT")
            self._ensure_column(conn, "books", "cover_fingerprint", "ALTER TABLE books ADD COLUMN cover_fingerprint TEXT")
            self._ensure_column(conn, "books", "cover_image_path", "ALTER TABLE books ADD COLUMN cover_image_path TEXT")
            self._ensure_column(conn, "books", "file_mtime", "ALTER TABLE books ADD COLUMN file_mtime INTEGER NOT NULL DEFAULT 0")
            conn.execute(
                """
                UPDATE books
                SET cover_source = 'manual'
                WHERE COALESCE(resource_type, '') = 'text_novel'
                  AND thumbnail_path IS NOT NULL AND thumbnail_path != ''
                  AND cover_source IS NULL
                """
            )
            self._ensure_column(conn, "comics", "cover_fingerprint", "ALTER TABLE comics ADD COLUMN cover_fingerprint TEXT")
            self._ensure_column(
                conn,
                "comics",
                "tags_json",
                "ALTER TABLE comics ADD COLUMN tags_json TEXT NOT NULL DEFAULT '[]'",
            )
            self._ensure_column(conn, "comics", "folder_size_mtime", "ALTER TABLE comics ADD COLUMN folder_size_mtime TEXT")
            self._ensure_column(conn, "comics", "folder_mtime", "ALTER TABLE comics ADD COLUMN folder_mtime INTEGER")
            self._ensure_column(conn, "comics", "folder_modified_at", "ALTER TABLE comics ADD COLUMN folder_modified_at INTEGER")
            # Experimental video scan (2026-12): comics also hold per-file video rows.
            self._ensure_column(
                conn,
                "comics",
                "media_kind",
                "ALTER TABLE comics ADD COLUMN media_kind TEXT NOT NULL DEFAULT 'image_folder'",
            )
            self._ensure_column(
                conn,
                "comics",
                "duration_ms",
                "ALTER TABLE comics ADD COLUMN duration_ms INTEGER NOT NULL DEFAULT 0",
            )
            self._ensure_column(
                conn,
                "comics",
                "media_width",
                "ALTER TABLE comics ADD COLUMN media_width INTEGER NOT NULL DEFAULT 0",
            )
            self._ensure_column(
                conn,
                "comics",
                "media_height",
                "ALTER TABLE comics ADD COLUMN media_height INTEGER NOT NULL DEFAULT 0",
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_comics_media_kind ON comics(media_kind)"
            )
            # Legacy rows predate media_kind: CBZ rows carry a .cbz path, folders keep the default.
            conn.execute(
                """
                UPDATE comics
                SET media_kind = 'cbz'
                WHERE media_kind = 'image_folder'
                  AND lower(path) LIKE '%.cbz'
                """
            )
            self._ensure_column(
                conn,
                "library_roots",
                "scan_strategy",
                "ALTER TABLE library_roots ADD COLUMN scan_strategy TEXT",
            )
            self._ensure_column(
                conn,
                "comic_roots",
                "scan_strategy",
                "ALTER TABLE comic_roots ADD COLUMN scan_strategy TEXT",
            )
            self._ensure_column(
                conn,
                "text_roots",
                "scan_strategy",
                "ALTER TABLE text_roots ADD COLUMN scan_strategy TEXT",
            )

    @staticmethod
    def _ensure_column(conn: sqlite3.Connection, table_name: str, column_name: str, ddl_sql: str) -> bool:
        columns = conn.execute(f"PRAGMA table_info({table_name})").fetchall()  # noqa: S608
        names = {str(row["name"]) for row in columns}
        if column_name in names:
            return False
        conn.execute(ddl_sql)
        return True

    def _ensure_defaults(self) -> None:
        if self.get_setting("scan_depth", None) is None:
            self.set_setting("scan_depth", 2)
        if self.get_setting("hash_strategy", None) is None:
            self.set_setting("hash_strategy", HASH_STRATEGY_QUICK)
        if self.get_setting("per_root_scan_strategy_enabled", None) is None:
            self.set_setting("per_root_scan_strategy_enabled", False)
        if self.get_setting("comic_scan_strategy", None) is None:
            self.set_setting("comic_scan_strategy", COMIC_SCAN_STRATEGY_SNAPSHOT)
        if self.get_setting("comic_title_conflict_policy", None) is None:
            self.set_setting("comic_title_conflict_policy", COMIC_TITLE_CONFLICT_SKIP_INCOMING)
        if self.get_setting("text_encoding_preference", None) is None:
            self.set_setting("text_encoding_preference", TEXT_ENCODING_SIMPLIFIED)
        if self.get_setting("card_spacing", None) is None:
            self.set_setting("card_spacing", DEFAULT_CARD_SPACING)
        if self.get_setting("topbar_search_font_size", None) is None:
            self.set_setting("topbar_search_font_size", DEFAULT_TOPBAR_SEARCH_FONT_SIZE)
        if self.get_setting("cover_selected_border_width_px", None) is None:
            self.set_setting("cover_selected_border_width_px", DEFAULT_COVER_SELECTED_BORDER_WIDTH)
        if self.get_setting("cover_selected_border_color_hex", None) is None:
            self.set_setting("cover_selected_border_color_hex", DEFAULT_COVER_SELECTED_BORDER_COLOR)
        if self.get_setting("text_preview_chars", None) is None:
            self.set_setting("text_preview_chars", DEFAULT_TEXT_PREVIEW_CHARS)
        if self.get_setting("text_novel_view_mode", None) is None:
            self.set_setting("text_novel_view_mode", "grid")
        if self.get_setting("text_rule_preview_result_height", None) is None:
            self.set_setting("text_rule_preview_result_height", 180)
        if self.get_setting("text_rule_dialog_size", None) is None:
            self.set_setting("text_rule_dialog_size", [1320, 820])
        if self.get_setting("text_rule_presets", None) is None:
            self.set_setting("text_rule_presets", [])
        if self.get_setting("scan_on_startup", None) is None:
            self.set_setting("scan_on_startup", False)
        if self.get_setting("auto_scan_on_path_change", None) is None:
            self.set_setting("auto_scan_on_path_change", True)
        if self.get_setting("language_code", None) is None:
            self.set_setting("language_code", "en")
        if self.get_setting("font_source", None) is None:
            self.set_setting("font_source", "system")
        if self.get_setting("font_family", None) is None:
            self.set_setting("font_family", "")
        if self.get_setting("comic_placeholder_copy_enabled", None) is None:
            self.set_setting("comic_placeholder_copy_enabled", True)
        if self.get_setting("auto_generate_comic_thumbnails_after_scan", None) is None:
            self.set_setting("auto_generate_comic_thumbnails_after_scan", True)
        if self.get_setting("comic_thumbnail_workers", None) is None:
            self.set_setting("comic_thumbnail_workers", "auto")
        if self.get_setting("comic_view_mode", None) is None:
            self.set_setting("comic_view_mode", "pagination")
        if self.get_setting("comic_page_size", None) is None:
            self.set_setting("comic_page_size", 48)
        if self.get_setting("viewport_buffer_screens", None) is None:
            self.set_setting("viewport_buffer_screens", DEFAULT_VIEWPORT_BUFFER_SCREENS)
        if self.get_setting("grid_columns", None) is None:
            self.set_setting("grid_columns", DEFAULT_GRID_COLUMNS)
        if self.get_setting("recommendation_items_per_category", None) is None:
            self.set_setting("recommendation_items_per_category", 6)
        if self.get_setting("recommendation_columns_per_category", None) is None:
            self.set_setting("recommendation_columns_per_category", 2)
        if self.get_setting("tag_manager_scopes", None) is None:
            self.set_setting("tag_manager_scopes", DEFAULT_TAG_MANAGER_SCOPES)
        if self.get_setting("shortcut_bindings", None) is None:
            self.set_setting("shortcut_bindings", {})
        if self.get_setting("comic_sort_order_main", None) is None:
            self.set_setting("comic_sort_order_main", "folder_mtime_desc")
        if self.get_setting("comic_sort_order_fav", None) is None:
            self.set_setting("comic_sort_order_fav", "folder_mtime_desc")
        if self.get_setting("text_novel_sort_order_main", None) is None:
            self.set_setting("text_novel_sort_order_main", "file_mtime_desc")
        if self.get_setting("text_novel_sort_order_fav", None) is None:
            self.set_setting("text_novel_sort_order_fav", "file_mtime_desc")
        if self.get_setting("library_sort_order_main", None) is None:
            self.set_setting("library_sort_order_main", "title_asc")
        if self.get_setting("library_sort_order_fav", None) is None:
            self.set_setting("library_sort_order_fav", "added_desc")
        if self.get_setting("preview_cache_dir", None) is None:
            self.set_setting("preview_cache_dir", "")
        self._migrate_ui_defaults_v1()
        with self._connection() as conn:
            self._cleanup_orphan_links(conn)

    def _migrate_ui_defaults_v1(self) -> None:
        """One-time move off the pre-4K defaults; values the user changed are kept."""
        if self.get_setting(UI_DEFAULTS_MIGRATION_KEY, None):
            return
        old_to_new = (
            ("grid_columns", 6, DEFAULT_GRID_COLUMNS),
            ("viewport_buffer_screens", 3, DEFAULT_VIEWPORT_BUFFER_SCREENS),
            ("card_spacing", 14, DEFAULT_CARD_SPACING),
        )
        for key, old, new in old_to_new:
            raw = self.get_setting(key, None)
            try:
                matches = raw is not None and int(raw) == old
            except (TypeError, ValueError):
                matches = False
            if matches:
                self.set_setting(key, new)
        color = str(self.get_setting("cover_selected_border_color_hex", "") or "").strip().upper()
        if color in {"#8EA7C6", "8EA7C6"}:
            self.set_setting("cover_selected_border_color_hex", DEFAULT_COVER_SELECTED_BORDER_COLOR)
        self.set_setting(UI_DEFAULTS_MIGRATION_KEY, True)

    @staticmethod
    def normalize_path(path: str | Path) -> str:
        expanded = Path(path).expanduser()
        return str(expanded.resolve(strict=False))

    def set_setting(self, key: str, value: Any) -> None:
        serialized = json.dumps(value, ensure_ascii=False)
        with self._connection() as conn:
            existing = conn.execute("SELECT key FROM app_settings WHERE key = ?", (key,)).fetchone()
            if existing:
                conn.execute(
                    "UPDATE app_settings SET value = ?, updated_at = ? WHERE key = ?",
                    (serialized, now_utc_iso(), key),
                )
            else:
                conn.execute(
                    "INSERT INTO app_settings(key, value, updated_at) VALUES(?, ?, ?)",
                    (key, serialized, now_utc_iso()),
                )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._connection() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return default

    def get_scan_depth(self) -> int:
        return _normalize_scan_depth(self.get_setting("scan_depth", DEFAULT_SCAN_DEPTH))

    def set_scan_depth(self, depth: int) -> None:
        self.set_setting("scan_depth", _normalize_scan_depth(depth))

    def get_hash_strategy(self) -> HashStrategy:
        strategy = str(self.get_setting("hash_strategy", HASH_STRATEGY_QUICK))
        if strategy not in HASH_STRATEGIES:
            strategy = HASH_STRATEGY_QUICK
        return strategy  # type: ignore[return-value]

    def set_hash_strategy(self, strategy: str) -> None:
        normalized = strategy if strategy in HASH_STRATEGIES else HASH_STRATEGY_QUICK
        self.set_setting("hash_strategy", normalized)

    def get_per_root_scan_strategy_enabled(self) -> bool:
        return bool(self.get_setting("per_root_scan_strategy_enabled", False))

    def set_per_root_scan_strategy_enabled(self, enabled: bool) -> None:
        self.set_setting("per_root_scan_strategy_enabled", bool(enabled))

    def get_comic_scan_strategy(self) -> ComicScanStrategy:
        strategy = str(self.get_setting("comic_scan_strategy", COMIC_SCAN_STRATEGY_SNAPSHOT))
        if strategy not in COMIC_SCAN_STRATEGIES:
            strategy = COMIC_SCAN_STRATEGY_SNAPSHOT
        return strategy  # type: ignore[return-value]

    def set_comic_scan_strategy(self, strategy: str) -> None:
        normalized = strategy if strategy in COMIC_SCAN_STRATEGIES else COMIC_SCAN_STRATEGY_SNAPSHOT
        self.set_setting("comic_scan_strategy", normalized)

    def get_comic_title_conflict_policy(self) -> str:
        policy = str(self.get_setting("comic_title_conflict_policy", COMIC_TITLE_CONFLICT_SKIP_INCOMING))
        if policy not in COMIC_TITLE_CONFLICT_POLICIES:
            return COMIC_TITLE_CONFLICT_SKIP_INCOMING
        return policy

    def set_comic_title_conflict_policy(self, policy: str) -> None:
        normalized = policy if policy in COMIC_TITLE_CONFLICT_POLICIES else COMIC_TITLE_CONFLICT_SKIP_INCOMING
        self.set_setting("comic_title_conflict_policy", normalized)

    def get_text_encoding_preference(self) -> str:
        value = str(self.get_setting("text_encoding_preference", TEXT_ENCODING_SIMPLIFIED))
        if value not in TEXT_ENCODING_PREFERENCES:
            return TEXT_ENCODING_SIMPLIFIED
        return value

    def set_text_encoding_preference(self, preference: str) -> None:
        normalized = preference if preference in TEXT_ENCODING_PREFERENCES else TEXT_ENCODING_SIMPLIFIED
        self.set_setting("text_encoding_preference", normalized)

    def get_card_spacing(self) -> int:
        raw = self.get_setting("card_spacing", DEFAULT_CARD_SPACING)
        return _normalize_card_spacing(raw)

    def set_card_spacing(self, spacing: int) -> None:
        self.set_setting("card_spacing", _normalize_card_spacing(spacing))

    def get_topbar_search_font_size(self) -> int:
        raw = self.get_setting("topbar_search_font_size", DEFAULT_TOPBAR_SEARCH_FONT_SIZE)
        return _normalize_topbar_search_font_size(raw)

    def set_topbar_search_font_size(self, size: int) -> None:
        self.set_setting("topbar_search_font_size", _normalize_topbar_search_font_size(size))

    def get_cover_selected_border_width(self) -> int:
        raw = self.get_setting("cover_selected_border_width_px", DEFAULT_COVER_SELECTED_BORDER_WIDTH)
        return _normalize_cover_selected_border_width(raw)

    def set_cover_selected_border_width(self, width: int) -> None:
        self.set_setting("cover_selected_border_width_px", _normalize_cover_selected_border_width(width))

    def get_cover_selected_border_color(self) -> str:
        raw = self.get_setting("cover_selected_border_color_hex", DEFAULT_COVER_SELECTED_BORDER_COLOR)
        return _normalize_cover_selected_border_color(raw)

    def set_cover_selected_border_color(self, color: str) -> None:
        self.set_setting("cover_selected_border_color_hex", _normalize_cover_selected_border_color(color))

    def get_text_preview_chars(self) -> int:
        return _normalize_text_preview_chars(self.get_setting("text_preview_chars", DEFAULT_TEXT_PREVIEW_CHARS))

    def set_text_preview_chars(self, size: int) -> None:
        self.set_setting("text_preview_chars", _normalize_text_preview_chars(size))

    def get_text_rule_preview_result_height(self) -> int:
        raw = self.get_setting("text_rule_preview_result_height", 180)
        try:
            value = int(raw)
        except (TypeError, ValueError):
            value = 180
        return min(420, max(96, value))

    def set_text_rule_preview_result_height(self, height: int) -> None:
        self.set_setting("text_rule_preview_result_height", min(420, max(96, int(height))))

    def get_text_rule_dialog_size(self) -> tuple[int, int]:
        raw = self.get_setting("text_rule_dialog_size", [1320, 820])
        if not isinstance(raw, (list, tuple)) or len(raw) != 2:
            return (1320, 820)
        try:
            width = int(raw[0])
            height = int(raw[1])
        except (TypeError, ValueError):
            return (1320, 820)
        return (min(1920, max(1100, width)), min(1200, max(700, height)))

    def set_text_rule_dialog_size(self, width: int, height: int) -> None:
        normalized_width = min(1920, max(1100, int(width)))
        normalized_height = min(1200, max(700, int(height)))
        self.set_setting("text_rule_dialog_size", [normalized_width, normalized_height])

    def get_text_rule_presets(self) -> list[dict[str, Any]]:
        return self._normalize_text_rule_presets(self.get_setting("text_rule_presets", []))

    def set_text_rule_presets(self, presets: list[dict[str, Any]]) -> None:
        self.set_setting("text_rule_presets", self._normalize_text_rule_presets(presets))

    @staticmethod
    def _normalize_text_rule_presets(value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list):
            return []
        normalized: list[dict[str, Any]] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            preset_id = str(item.get("id") or "").strip()
            kind = str(item.get("kind") or "").strip()
            if not preset_id or kind not in {"rule", "steps"}:
                continue
            steps = LibraryRepository._normalize_text_rule_preset_steps(item.get("steps"))
            payload: dict[str, Any] = {
                "id": preset_id,
                "kind": kind,
                "name": str(item.get("name") or "Preset").strip() or "Preset",
                "steps": steps,
            }
            if kind == "rule":
                payload["source"] = str(item.get("source") or "filename").strip() or "filename"
            normalized.append(payload)
        return normalized

    @staticmethod
    def _normalize_text_rule_preset_steps(value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list):
            return []
        steps: list[dict[str, Any]] = []
        for step in value:
            if not isinstance(step, dict):
                continue
            step_type = str(step.get("type") or "").strip()
            if not step_type:
                continue
            payload = {str(key): data for key, data in step.items()}
            payload["type"] = step_type
            steps.append(payload)
        return steps

    def get_scan_on_startup(self) -> bool:
        return bool(self.get_setting("scan_on_startup", False))

    def set_scan_on_startup(self, enabled: bool) -> None:
        self.set_setting("scan_on_startup", bool(enabled))

    def get_auto_scan_on_path_change(self) -> bool:
        return bool(self.get_setting("auto_scan_on_path_change", True))

    def set_auto_scan_on_path_change(self, enabled: bool) -> None:
        self.set_setting("auto_scan_on_path_change", bool(enabled))

    def get_sidebar_title(self) -> str:
        stored = self.get_setting("sidebar_title", "")
        if not isinstance(stored, str):
            return ""
        return _normalize_sidebar_title(stored)

    def set_sidebar_title(self, title: str) -> tuple[bool, str]:
        text = _normalize_sidebar_title(title)
        if len(text) > SIDEBAR_TITLE_MAX_LENGTH:
            return False, "too_long"
        self.set_setting("sidebar_title", text)
        return True, text

    def get_language_code(self) -> str:
        code = str(self.get_setting("language_code", "en") or "en").strip().lower()
        return code or "en"

    def set_language_code(self, code: str) -> None:
        self.set_setting("language_code", str(code or "en").strip().lower() or "en")

    def get_font_source(self) -> str:
        raw = str(self.get_setting("font_source", "system") or "system").strip().lower()
        return "project" if raw == "project" else "system"

    def set_font_source(self, source: str) -> None:
        self.set_setting("font_source", "project" if str(source).strip().lower() == "project" else "system")

    def get_font_family(self) -> str:
        return str(self.get_setting("font_family", "") or "")

    def set_font_family(self, family: str) -> None:
        self.set_setting("font_family", str(family or ""))

    @staticmethod
    def _default_comic_workers() -> int:
        cpu = os.cpu_count() or 4
        return max(2, min(8, cpu - 1))

    def get_comic_placeholder_copy_enabled(self) -> bool:
        return bool(self.get_setting("comic_placeholder_copy_enabled", True))

    def set_comic_placeholder_copy_enabled(self, enabled: bool) -> None:
        self.set_setting("comic_placeholder_copy_enabled", bool(enabled))

    def get_auto_generate_comic_thumbnails_after_scan(self) -> bool:
        return bool(self.get_setting("auto_generate_comic_thumbnails_after_scan", True))

    def set_auto_generate_comic_thumbnails_after_scan(self, enabled: bool) -> None:
        self.set_setting("auto_generate_comic_thumbnails_after_scan", bool(enabled))

    def get_comic_video_scan_enabled(self) -> bool:
        """Experimental: treat video files inside comic roots as standalone comic rows."""
        return bool(self.get_setting("comic_video_scan_enabled", False))

    def set_comic_video_scan_enabled(self, enabled: bool) -> None:
        self.set_setting("comic_video_scan_enabled", bool(enabled))

    def get_comic_thumbnail_workers_raw(self) -> str:
        raw = self.get_setting("comic_thumbnail_workers", "auto")
        if isinstance(raw, int):
            return str(max(1, min(16, int(raw))))
        text = str(raw or "auto").strip().lower()
        if text == "auto":
            return "auto"
        try:
            return str(max(1, min(16, int(text))))
        except ValueError:
            return "auto"

    def get_comic_thumbnail_workers(self) -> int:
        raw = self.get_comic_thumbnail_workers_raw()
        if raw == "auto":
            return self._default_comic_workers()
        return max(1, min(16, int(raw)))

    def set_comic_thumbnail_workers(self, value: str | int) -> None:
        text = str(value or "").strip().lower()
        if text == "auto":
            self.set_setting("comic_thumbnail_workers", "auto")
            return
        try:
            worker_count = max(1, min(16, int(text)))
        except ValueError:
            self.set_setting("comic_thumbnail_workers", "auto")
            return
        self.set_setting("comic_thumbnail_workers", worker_count)

    @staticmethod
    def _normalize_comic_view_mode(value: str | None) -> str:
        return "pagination" if str(value or "").strip().lower() == "pagination" else "waterfall"

    def get_comic_view_mode(self) -> str:
        return self._normalize_comic_view_mode(self.get_setting("comic_view_mode", "pagination"))

    def set_comic_view_mode(self, value: str) -> None:
        self.set_setting("comic_view_mode", self._normalize_comic_view_mode(value))

    @staticmethod
    def _normalize_comic_page_size(value: int | str | None) -> int:
        try:
            size = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            size = 48
        allowed = {24, 48, 72, 96}
        return size if size in allowed else 48

    def get_comic_page_size(self) -> int:
        return self._normalize_comic_page_size(self.get_setting("comic_page_size", 48))

    def set_comic_page_size(self, value: int | str) -> None:
        self.set_setting("comic_page_size", self._normalize_comic_page_size(value))

    @staticmethod
    def _normalize_viewport_buffer_screens(value: int | str | None) -> int:
        try:
            parsed = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return DEFAULT_VIEWPORT_BUFFER_SCREENS
        if parsed in VIEWPORT_BUFFER_SCREEN_OPTIONS:
            return parsed
        return DEFAULT_VIEWPORT_BUFFER_SCREENS

    def get_viewport_buffer_screens(self) -> int:
        return self._normalize_viewport_buffer_screens(
            self.get_setting("viewport_buffer_screens", DEFAULT_VIEWPORT_BUFFER_SCREENS)
        )

    def set_viewport_buffer_screens(self, value: int | str) -> None:
        self.set_setting("viewport_buffer_screens", self._normalize_viewport_buffer_screens(value))

    @staticmethod
    def _normalize_grid_columns(value: int | str | None) -> int:
        try:
            parsed = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return DEFAULT_GRID_COLUMNS
        return parsed if parsed in GRID_COLUMN_OPTIONS else DEFAULT_GRID_COLUMNS

    def get_grid_columns(self) -> int:
        return self._normalize_grid_columns(self.get_setting("grid_columns", DEFAULT_GRID_COLUMNS))

    def set_grid_columns(self, value: int | str) -> None:
        self.set_setting("grid_columns", self._normalize_grid_columns(value))

    @staticmethod
    def _normalize_text_novel_view_mode(value: str | None) -> str:
        normalized = str(value or "").strip().lower()
        return normalized if normalized in {"grid", "list"} else "grid"

    def get_text_novel_view_mode(self) -> str:
        return self._normalize_text_novel_view_mode(self.get_setting("text_novel_view_mode", "grid"))

    def set_text_novel_view_mode(self, value: str) -> None:
        self.set_setting("text_novel_view_mode", self._normalize_text_novel_view_mode(value))

    @staticmethod
    def _normalize_library_sort_order(value: str | None) -> str:
        normalized = str(value or "").strip().lower()
        return normalized if normalized in BOOK_FIELD_SORT_ORDERS else "title_asc"

    def get_library_sort_order_main(self) -> str:
        return self._normalize_library_sort_order(
            self.get_setting("library_sort_order_main", "title_asc")
        )

    def set_library_sort_order_main(self, value: str) -> None:
        self.set_setting("library_sort_order_main", self._normalize_library_sort_order(value))

    @staticmethod
    def _normalize_library_collection_sort_order(value: str | None) -> str:
        normalized = str(value or "").strip().lower()
        allowed = BOOK_FIELD_SORT_ORDERS | {"added_asc", "added_desc"}
        return normalized if normalized in allowed else "added_desc"

    def get_library_sort_order_fav(self) -> str:
        return self._normalize_library_collection_sort_order(
            self.get_setting("library_sort_order_fav", "added_desc")
        )

    def set_library_sort_order_fav(self, value: str) -> None:
        self.set_setting(
            "library_sort_order_fav",
            self._normalize_library_collection_sort_order(value),
        )

    @staticmethod
    def _normalize_text_novel_sort_order(value: str | None) -> str:
        normalized = str(value or "").strip().lower()
        return normalized if normalized in TEXT_NOVEL_FIELD_SORT_ORDERS else "file_mtime_desc"

    @staticmethod
    def _text_novel_order_clause(order_by: str | None, *, table_alias: str = "") -> str:
        return LibraryRepository._book_field_order_clause(
            order_by,
            table_alias=table_alias,
            default_order="file_mtime_desc",
        )

    @staticmethod
    def _library_order_clause(order_by: str | None, *, table_alias: str = "") -> str:
        return LibraryRepository._book_field_order_clause(
            order_by,
            table_alias=table_alias,
            default_order="title_asc",
        )

    @staticmethod
    def _book_field_order_clause(
        order_by: str | None,
        *,
        table_alias: str = "",
        default_order: str,
    ) -> str:
        prefix = f"{table_alias}." if table_alias else ""
        candidate = str(order_by or "").strip().lower()
        normalized = candidate if candidate in TEXT_NOVEL_FIELD_SORT_ORDERS else default_order
        mtime_expr = f"COALESCE({prefix}file_mtime, 0)"
        title_expr = f"lower(COALESCE({prefix}title, {prefix}file_name))"
        author_expr = f"lower(COALESCE({prefix}author, ''))"
        series_expr = f"lower(COALESCE({prefix}series, ''))"
        tags_json_expr = f"{prefix}tags_json"
        tags_expr = (
            f"lower(CASE WHEN json_valid({tags_json_expr}) THEN "
            f"CASE WHEN json_type({tags_json_expr}) = 'array' THEN "
            f"COALESCE((SELECT group_concat(tag_value, ', ') FROM ("
            f"SELECT CAST(value AS TEXT) AS tag_value FROM json_each({tags_json_expr}) "
            f"ORDER BY CAST(key AS INTEGER))), '') ELSE '' END ELSE '' END)"
        )
        path_expr = f"lower(COALESCE({prefix}path, ''))"
        stable_tail = f"{title_expr} ASC, {path_expr} ASC"
        if normalized == "file_mtime_asc":
            return f"{mtime_expr} ASC, {stable_tail}"
        if normalized == "title_asc":
            return f"{title_expr} ASC, {path_expr} ASC"
        if normalized == "title_desc":
            return f"{title_expr} DESC, {path_expr} ASC"
        field_orders = {
            "author_asc": f"{author_expr} ASC",
            "author_desc": f"{author_expr} DESC",
            "series_asc": f"{series_expr} ASC",
            "series_desc": f"{series_expr} DESC",
            "tags_asc": f"{tags_expr} ASC",
            "tags_desc": f"{tags_expr} DESC",
            "path_asc": f"{path_expr} ASC",
            "path_desc": f"{path_expr} DESC",
        }
        if normalized in field_orders:
            return f"{field_orders[normalized]}, {stable_tail}"
        if normalized == "file_mtime_desc":
            return f"{mtime_expr} DESC, {stable_tail}"
        return f"{title_expr} ASC, {path_expr} ASC"

    def get_text_novel_sort_order_main(self) -> str:
        return self._normalize_text_novel_sort_order(
            self.get_setting("text_novel_sort_order_main", "file_mtime_desc")
        )

    def set_text_novel_sort_order_main(self, value: str) -> None:
        self.set_setting("text_novel_sort_order_main", self._normalize_text_novel_sort_order(value))

    def get_text_novel_sort_order_fav(self) -> str:
        return self._normalize_text_novel_sort_order(
            self.get_setting("text_novel_sort_order_fav", "file_mtime_desc")
        )

    def set_text_novel_sort_order_fav(self, value: str) -> None:
        self.set_setting("text_novel_sort_order_fav", self._normalize_text_novel_sort_order(value))

    @staticmethod
    def _normalize_recommendation_items_per_category(value: int | str | None) -> int:
        try:
            parsed = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 6
        return parsed if parsed in {3, 6, 9, 12} else 6

    def get_recommendation_items_per_category(self) -> int:
        return self._normalize_recommendation_items_per_category(
            self.get_setting("recommendation_items_per_category", 6)
        )

    def set_recommendation_items_per_category(self, value: int | str) -> None:
        self.set_setting(
            "recommendation_items_per_category",
            self._normalize_recommendation_items_per_category(value),
        )

    def get_tag_manager_scopes(self) -> dict[str, bool]:
        raw = self.get_setting("tag_manager_scopes", DEFAULT_TAG_MANAGER_SCOPES)
        if not isinstance(raw, dict):
            return dict(DEFAULT_TAG_MANAGER_SCOPES)
        scopes = {key: bool(raw.get(key, True)) for key in TAG_MANAGER_SCOPE_KEYS}
        return scopes if any(scopes.values()) else dict(DEFAULT_TAG_MANAGER_SCOPES)

    @staticmethod
    def _normalize_tag_highlights(raw: Any) -> dict[str, Any]:
        if not isinstance(raw, dict):
            return {"byTag": {}, "customColors": []}
        by_tag = raw.get("byTag")
        colors = raw.get("customColors")
        normalized_tags = {
            tag: color.lower()
            for tag, color in (by_tag.items() if isinstance(by_tag, dict) else ())
            if isinstance(tag, str) and tag.strip()
            and isinstance(color, str) and TAG_HIGHLIGHT_COLOR_PATTERN.fullmatch(color)
        }
        normalized_colors: list[str] = []
        if isinstance(colors, list):
            for color in colors:
                if isinstance(color, str) and TAG_HIGHLIGHT_COLOR_PATTERN.fullmatch(color):
                    normalized = color.lower()
                    if normalized not in normalized_colors and normalized not in TAG_HIGHLIGHT_PRESET_COLORS:
                        normalized_colors.append(normalized)
        return {"byTag": normalized_tags, "customColors": normalized_colors}

    def get_tag_highlights(self) -> dict[str, Any]:
        return self._normalize_tag_highlights(self.get_setting(TAG_HIGHLIGHTS_SETTING))

    def update_tag_highlight(self, payload: Any) -> dict[str, Any]:
        with self._connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?", (TAG_HIGHLIGHTS_SETTING,)
            ).fetchone()
            try:
                raw = json.loads(row["value"]) if row else None
            except (TypeError, ValueError):
                raw = None
            config = self._normalize_tag_highlights(raw)
            if not isinstance(payload, dict):
                return {"ok": False, "error": "invalid_action", "config": config}
            action = payload.get("action")
            tag = payload.get("tag")
            color = payload.get("color")
            if action in {"set", "clear", "create_color"}:
                if not isinstance(tag, str) or not tag.strip():
                    return {"ok": False, "error": "invalid_tag", "config": config}
            if action in {"set", "create_color", "delete_color"}:
                if not isinstance(color, str) or not TAG_HIGHLIGHT_COLOR_PATTERN.fullmatch(color):
                    return {"ok": False, "error": "invalid_color", "config": config}
                color = color.lower()
            if action == "set":
                config["byTag"][tag] = color
            elif action == "clear":
                config["byTag"].pop(tag, None)
            elif action == "create_color":
                if color not in config["customColors"] and color not in TAG_HIGHLIGHT_PRESET_COLORS:
                    config["customColors"].append(color)
                config["byTag"][tag] = color
            elif action == "delete_color":
                config["customColors"] = [item for item in config["customColors"] if item != color]
            else:
                return {"ok": False, "error": "invalid_action", "config": config}
            conn.execute(
                "INSERT INTO app_settings(key, value, updated_at) VALUES(?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (TAG_HIGHLIGHTS_SETTING, json.dumps(config, ensure_ascii=False), now_utc_iso()),
            )
            return {"ok": True, "error": "", "config": config}

    @staticmethod
    def _normalize_ignored_tags(raw: Any) -> list[str]:
        if isinstance(raw, str):
            try:
                raw = json.loads(raw or "[]")
            except json.JSONDecodeError:
                raw = []
        if not isinstance(raw, list):
            return []
        tags: list[str] = []
        for item in raw:
            if not isinstance(item, str):
                continue
            tag = item.strip()
            if tag and tag not in tags:
                tags.append(tag)
        return tags

    def get_ignored_tags(self) -> list[str]:
        return self._normalize_ignored_tags(self.get_setting(IGNORED_TAGS_SETTING))

    def update_ignored_tags(self, payload: Any) -> dict[str, Any]:
        with self._connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?", (IGNORED_TAGS_SETTING,)
            ).fetchone()
            try:
                raw = json.loads(row["value"]) if row else None
            except (TypeError, ValueError):
                raw = None
            tags = self._normalize_ignored_tags(raw)
            if not isinstance(payload, dict):
                return {"ok": False, "error": "invalid_action", "tags": tags}
            action = payload.get("action")
            tag = payload.get("tag")
            if action not in {"ignore", "restore"}:
                return {"ok": False, "error": "invalid_action", "tags": tags}
            if not isinstance(tag, str) or not tag.strip():
                return {"ok": False, "error": "invalid_tag", "tags": tags}
            normalized = tag.strip()
            if action == "ignore":
                updated = tags if normalized in tags else [normalized, *tags]
            else:
                updated = [item for item in tags if item != normalized]
            if updated == tags:
                return {"ok": True, "error": "", "tags": tags}
            conn.execute(
                "INSERT INTO app_settings(key, value, updated_at) VALUES(?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (IGNORED_TAGS_SETTING, json.dumps(updated, ensure_ascii=False), now_utc_iso()),
            )
            return {"ok": True, "error": "", "tags": updated}

    def set_tag_manager_scopes(self, scopes: dict[str, Any]) -> dict[str, Any]:
        current = self.get_tag_manager_scopes()
        if not isinstance(scopes, dict) or set(scopes) != set(TAG_MANAGER_SCOPE_KEYS):
            return {"ok": False, "error": "invalid_scope", "scopes": current}
        if any(not isinstance(scopes[key], bool) for key in TAG_MANAGER_SCOPE_KEYS):
            return {"ok": False, "error": "invalid_scope", "scopes": current}
        normalized = {key: scopes[key] for key in TAG_MANAGER_SCOPE_KEYS}
        if not any(normalized.values()):
            return {"ok": False, "error": "empty_scope", "scopes": current}
        self.set_setting("tag_manager_scopes", normalized)
        return {"ok": True, "error": "", "scopes": normalized}

    @staticmethod
    def _normalize_recommendation_columns_per_category(value: int | str | None) -> int:
        try:
            parsed = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 2
        return parsed if parsed in {1, 2, 3} else 2

    def get_recommendation_columns_per_category(self) -> int:
        return self._normalize_recommendation_columns_per_category(
            self.get_setting("recommendation_columns_per_category", 2)
        )

    def set_recommendation_columns_per_category(self, value: int | str) -> None:
        self.set_setting(
            "recommendation_columns_per_category",
            self._normalize_recommendation_columns_per_category(value),
        )

    def get_shortcut_bindings(self) -> dict[str, str]:
        raw = self.get_setting("shortcut_bindings", {})
        stored = raw if isinstance(raw, dict) else {}
        bindings: dict[str, str] = {}
        used_tokens: set[str] = set()
        for action_id in SHORTCUT_ACTION_IDS:
            token = str(stored.get(action_id, DEFAULT_SHORTCUT_BINDINGS.get(action_id, "")) or "")
            if not is_valid_shortcut_input_token(token) or token in used_tokens:
                token = ""
            bindings[action_id] = token
            if token:
                used_tokens.add(token)
        return bindings

    def set_shortcut_binding(self, action_id: str, input_token: str) -> dict[str, Any]:
        bindings = self.get_shortcut_bindings()
        if action_id not in SHORTCUT_ACTION_IDS:
            return {
                "ok": False, "error": "invalid_action", "conflictAction": "", "bindings": bindings,
            }
        token = str(input_token or "")
        if not is_valid_shortcut_input_token(token):
            return {
                "ok": False, "error": "invalid_binding", "conflictAction": "", "bindings": bindings,
            }
        conflict_action = next(
            (key for key, value in bindings.items() if value == token and key != action_id and token),
            "",
        )
        if conflict_action:
            return {
                "ok": False,
                "error": "duplicate",
                "conflictAction": conflict_action,
                "bindings": bindings,
            }
        bindings[action_id] = token
        self.set_setting("shortcut_bindings", bindings)
        return {
            "ok": True,
            "error": "",
            "conflictAction": "",
            "bindings": bindings,
        }

    @staticmethod
    def _normalize_comic_sort_order(value: str | None) -> str:
        normalized = str(value or "").strip().lower()
        allowed = {"folder_mtime_asc", "folder_mtime_desc", "folder_name_asc", "folder_name_desc"}
        return normalized if normalized in allowed else "folder_mtime_desc"

    def get_comic_sort_order_main(self) -> str:
        return self._normalize_comic_sort_order(self.get_setting("comic_sort_order_main", "folder_mtime_desc"))

    def set_comic_sort_order_main(self, value: str) -> None:
        self.set_setting("comic_sort_order_main", self._normalize_comic_sort_order(value))

    def get_comic_sort_order_fav(self) -> str:
        return self._normalize_comic_sort_order(self.get_setting("comic_sort_order_fav", "folder_mtime_desc"))

    def set_comic_sort_order_fav(self, value: str) -> None:
        self.set_setting("comic_sort_order_fav", self._normalize_comic_sort_order(value))

    @staticmethod
    def _normalize_comic_video_sort_order(value: str | None) -> str:
        """Video segment keys, including duration; unknown values fall back to name A-Z."""
        normalized = str(value or "").strip().lower()
        return normalized if normalized in COMIC_VIDEO_SORT_ORDERS else DEFAULT_COMIC_VIDEO_SORT_ORDER

    def get_comic_video_sort_order(self) -> str:
        """Experimental video segment order; filenames read better than folder dates."""
        return self._normalize_comic_video_sort_order(
            self.get_setting("comic_video_sort_order", DEFAULT_COMIC_VIDEO_SORT_ORDER)
        )

    def set_comic_video_sort_order(self, value: str) -> None:
        self.set_setting("comic_video_sort_order", self._normalize_comic_video_sort_order(value))

    def list_roots(self) -> list[str]:
        with self._connection() as conn:
            rows = conn.execute("SELECT path FROM library_roots ORDER BY lower(path)").fetchall()
        return [str(row["path"]) for row in rows]

    def list_roots_with_strategy(self) -> list[dict[str, str | None]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT path, scan_strategy FROM library_roots ORDER BY lower(path)"
            ).fetchall()
        return [
            {
                "path": str(row["path"]),
                "scan_strategy": self._normalize_root_scan_strategy(row["scan_strategy"]),
            }
            for row in rows
        ]

    @staticmethod
    def _normalize_root_scan_strategy(value: Any) -> str | None:
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None

    def set_root_scan_strategy(self, kind: str, path: str | Path, strategy: str | None) -> None:
        normalized_kind = str(kind or "").strip().lower()
        if normalized_kind not in {"library", "comic", "text"}:
            raise ValueError(f"Unsupported root kind: {kind}")
        normalized_path = self.normalize_path(path)
        normalized_strategy = self._normalize_root_scan_strategy(strategy)
        if normalized_strategy is not None:
            allowed = COMIC_SCAN_STRATEGIES if normalized_kind == "comic" else HASH_STRATEGIES
            if normalized_strategy not in allowed:
                raise ValueError(f"Unsupported scan strategy: {strategy}")
        table_name = {
            "library": "library_roots",
            "comic": "comic_roots",
            "text": "text_roots",
        }[normalized_kind]
        timestamp = now_utc_iso()
        with self._connection() as conn:
            cursor = conn.execute(
                f"""
                UPDATE {table_name}
                SET scan_strategy = ?, updated_at = ?
                WHERE path = ?
                """,  # noqa: S608
                (normalized_strategy, timestamp, normalized_path),
            )
            if int(cursor.rowcount or 0) <= 0:
                raise ValueError(f"Root not found: {normalized_path}")

    def add_root(self, path: str | Path) -> str:
        normalized = self.normalize_path(path)
        timestamp = now_utc_iso()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO library_roots(path, created_at, updated_at)
                VALUES(?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (normalized, timestamp, timestamp),
            )
        return normalized

    def remove_root(self, path: str | Path) -> int:
        normalized = self.normalize_path(path)
        root_prefix = normalized.rstrip("\\/") + os.sep
        with self._connection() as conn:
            conn.execute("DELETE FROM library_roots WHERE path = ?", (normalized,))
            rows = conn.execute(
                """
                SELECT id FROM books
                WHERE 1=1
                AND resource_type != 'text_novel'
                AND (path = ? OR substr(path, 1, length(?)) = ?)
                """,
                (normalized, root_prefix, root_prefix),
            ).fetchall()
            book_ids = [int(row["id"]) for row in rows]
            self._purge_book_links(conn, book_ids)
            cursor = conn.execute(
                """
                DELETE FROM books
                WHERE 1=1
                AND resource_type != 'text_novel'
                AND (path = ? OR substr(path, 1, length(?)) = ?)
                """,
                (normalized, root_prefix, root_prefix),
            )
            deleted_count = cursor.rowcount if cursor.rowcount is not None else 0
        return max(0, int(deleted_count))

    def list_comic_roots(self) -> list[str]:
        with self._connection() as conn:
            rows = conn.execute("SELECT path FROM comic_roots ORDER BY lower(path)").fetchall()
        return [str(row["path"]) for row in rows]

    def list_comic_roots_with_strategy(self) -> list[dict[str, str | None]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT path, scan_strategy FROM comic_roots ORDER BY lower(path)"
            ).fetchall()
        return [
            {
                "path": str(row["path"]),
                "scan_strategy": self._normalize_root_scan_strategy(row["scan_strategy"]),
            }
            for row in rows
        ]

    def add_comic_root(self, path: str | Path) -> str:
        normalized = self.normalize_path(path)
        timestamp = now_utc_iso()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO comic_roots(path, created_at, updated_at)
                VALUES(?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (normalized, timestamp, timestamp),
            )
        return normalized

    def remove_comic_root(self, path: str | Path) -> int:
        normalized = self.normalize_path(path)
        root_prefix = normalized.rstrip("\\/") + os.sep
        with self._connection() as conn:
            conn.execute("DELETE FROM comic_roots WHERE path = ?", (normalized,))
            rows = conn.execute(
                """
                SELECT id FROM comics
                WHERE 1=1
                AND (path = ? OR substr(path, 1, length(?)) = ?)
                """,
                (normalized, root_prefix, root_prefix),
            ).fetchall()
            comic_ids = [int(row["id"]) for row in rows]
            self._purge_comic_links(conn, comic_ids)
            cursor = conn.execute(
                """
                DELETE FROM comics
                WHERE 1=1
                AND (path = ? OR substr(path, 1, length(?)) = ?)
                """,
                (normalized, root_prefix, root_prefix),
            )
            deleted_count = cursor.rowcount if cursor.rowcount is not None else 0
        return max(0, int(deleted_count))

    def list_text_roots(self) -> list[str]:
        with self._connection() as conn:
            rows = conn.execute("SELECT path FROM text_roots ORDER BY lower(path)").fetchall()
        return [str(row["path"]) for row in rows]

    def list_text_roots_with_rules(self) -> list[dict[str, str | None]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT path, rules_json, scan_strategy FROM text_roots ORDER BY lower(path)"
            ).fetchall()
        return [
            {
                "path": str(row["path"]),
                "rules_json": str(row["rules_json"] or "{}"),
                "scan_strategy": self._normalize_root_scan_strategy(row["scan_strategy"]),
            }
            for row in rows
        ]

    def add_text_root(self, path: str | Path) -> str:
        normalized = self.normalize_path(path)
        timestamp = now_utc_iso()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO text_roots(path, rules_json, created_at, updated_at)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (normalized, "{}", timestamp, timestamp),
            )
        return normalized

    def remove_text_root(self, path: str | Path) -> int:
        normalized = self.normalize_path(path)
        root_prefix = normalized.rstrip("\\/") + os.sep
        with self._connection() as conn:
            conn.execute("DELETE FROM text_roots WHERE path = ?", (normalized,))
            rows = conn.execute(
                """
                SELECT id FROM books
                WHERE 1=1
                AND resource_type = 'text_novel'
                AND (path = ? OR substr(path, 1, length(?)) = ?)
                """,
                (normalized, root_prefix, root_prefix),
            ).fetchall()
            book_ids = [int(row["id"]) for row in rows]
            self._purge_book_links(conn, book_ids)
            cursor = conn.execute(
                """
                DELETE FROM books
                WHERE 1=1
                AND resource_type = 'text_novel'
                AND (path = ? OR substr(path, 1, length(?)) = ?)
                """,
                (normalized, root_prefix, root_prefix),
            )
            deleted_count = cursor.rowcount if cursor.rowcount is not None else 0
        return max(0, int(deleted_count))

    def get_text_root_rules_json(self, path: str | Path) -> str:
        normalized = self.normalize_path(path)
        with self._connection() as conn:
            row = conn.execute("SELECT rules_json FROM text_roots WHERE path = ?", (normalized,)).fetchone()
        if not row:
            return "{}"
        return str(row["rules_json"] or "{}")

    def set_text_root_rules_json(self, path: str | Path, rules_json: str) -> None:
        normalized = self.normalize_path(path)
        timestamp = now_utc_iso()
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO text_roots(path, rules_json, created_at, updated_at)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET rules_json = excluded.rules_json, updated_at = excluded.updated_at
                """,
                (normalized, str(rules_json or "{}"), timestamp, timestamp),
            )

    def find_duplicate_name(self, file_name: str, extension: str, incoming_path: str) -> dict[str, Any] | None:
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT id, path, title, file_name, resource_type
                FROM books
                WHERE lower(file_name) = lower(?)
                AND lower(extension) = lower(?)
                AND is_missing = 0
                AND path != ?
                LIMIT 1
                """,
                (file_name, extension, incoming_path),
            ).fetchone()
        return dict(row) if row else None

    def find_comic_title_conflict(
        self,
        comic_root: str,
        title: str,
        incoming_path: str,
    ) -> dict[str, Any] | None:
        """Same comic_root + same title (case-insensitive), different path.

        Video rows never take part: their titles are disambiguated with the parent folder
        name so a `01.mp4` in two chapters stays addressable (experimental video scan).
        """
        normalized_root = self.normalize_path(comic_root)
        normalized_incoming = self.normalize_path(incoming_path)
        title_text = str(title or "").strip()
        if not normalized_root or not title_text:
            return None
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT id, path, title, comic_root, folder_mtime, folder_modified_at
                FROM comics
                WHERE comic_root = ?
                  AND lower(title) = lower(?)
                  AND media_kind != ?
                  AND is_missing = 0
                  AND path != ?
                LIMIT 1
                """,
                (normalized_root, title_text, COMIC_MEDIA_KIND_VIDEO, normalized_incoming),
            ).fetchone()
        return dict(row) if row else None

    def delete_book_by_id(self, book_id: int) -> None:
        with self._connection() as conn:
            self._purge_book_links(conn, [int(book_id)])
            conn.execute("DELETE FROM books WHERE id = ?", (int(book_id),))

    def delete_books_by_ids(self, book_ids: list[int]) -> int:
        ids = [int(item) for item in book_ids if int(item) > 0]
        if not ids:
            return 0
        placeholders = ",".join(["?"] * len(ids))
        with self._connection() as conn:
            self._purge_book_links(conn, ids)
            cursor = conn.execute(f"DELETE FROM books WHERE id IN ({placeholders})", tuple(ids))  # noqa: S608
            deleted = cursor.rowcount if cursor.rowcount is not None else 0
        return max(0, int(deleted))

    def delete_comics_by_ids(self, comic_ids: list[int]) -> int:
        ids = [int(item) for item in comic_ids if int(item) > 0]
        if not ids:
            return 0
        placeholders = ",".join(["?"] * len(ids))
        with self._connection() as conn:
            self._purge_comic_links(conn, ids)
            cursor = conn.execute(f"DELETE FROM comics WHERE id IN ({placeholders})", tuple(ids))  # noqa: S608
            deleted = cursor.rowcount if cursor.rowcount is not None else 0
        return max(0, int(deleted))

    @staticmethod
    def _comic_order_clause(order_by: str | None) -> str:
        normalized = str(order_by or "").strip().lower()
        mtime_expr = "COALESCE(NULLIF(folder_modified_at, 0), folder_mtime, 0)"
        if normalized == "folder_mtime_asc":
            return f"{mtime_expr} ASC, lower(title) ASC"
        if normalized == "folder_name_asc":
            return "lower(title) ASC"
        if normalized == "folder_name_desc":
            return "lower(title) DESC"
        return f"{mtime_expr} DESC, lower(title) ASC"

    @staticmethod
    def _fingerprint_or_none(value: object) -> str | None:
        text = str(value or "").strip()
        return text or None

    @staticmethod
    def _mtime_from_size_mtime(value: object) -> int:
        text = str(value or "").strip()
        if ":" not in text:
            return 0
        _size, _sep, tail = text.rpartition(":")
        try:
            parsed = int(float(tail))
        except ValueError:
            return 0
        return parsed if parsed > 0 else 0

    @staticmethod
    def _resolve_file_mtime(payload: dict[str, Any], fingerprint_size_mtime: str | None) -> int:
        raw = payload.get("file_mtime")
        try:
            if raw is not None and str(raw).strip() != "":
                parsed = int(raw)
                if parsed > 0:
                    return parsed
        except (TypeError, ValueError):
            pass
        return LibraryRepository._mtime_from_size_mtime(fingerprint_size_mtime)

    def map_library_books_for_scan(self, roots: list[str]) -> dict[str, dict[str, Any]]:
        """Lightweight path→fingerprint/thumb map for Library incremental scan (excludes text_novel)."""
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT resource_id, path, extension, tags_json, status, thumbnail_path, cover_image_path,
                       cover_source, cover_fingerprint,
                       fingerprint_sha256, fingerprint_size_mtime, fingerprint_quick
                FROM books
                WHERE is_missing = 0
                  AND COALESCE(resource_type, '') != 'text_novel'
                """
            ).fetchall()
        mapped: dict[str, dict[str, Any]] = {}
        for row in rows:
            path_value = str(row["path"] or "")
            if not path_value or not self._path_in_roots(path_value, roots):
                continue
            mapped[path_value] = {
                "path": path_value,
                "resource_id": row["resource_id"] or "",
                "extension": row["extension"] or "",
                "tags_json": row["tags_json"] or "[]",
                "status": row["status"] or "UNREAD",
                "thumbnail_path": row["thumbnail_path"],
                "cover_image_path": row["cover_image_path"] or "",
                "cover_source": row["cover_source"] or "",
                "cover_fingerprint": row["cover_fingerprint"] or "",
                "fingerprint_sha256": row["fingerprint_sha256"] or "",
                "fingerprint_size_mtime": row["fingerprint_size_mtime"] or "",
                "fingerprint_quick": row["fingerprint_quick"] or "",
            }
        return mapped

    def map_text_novels_for_scan(self, roots: list[str]) -> dict[str, dict[str, Any]]:
        """Path map for Text Novel incremental scan: fingerprints plus current rule fields."""
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT path, title, author, series, tags_json, info_text, thumbnail_path, cover_source, cover_fingerprint,
                       fingerprint_sha256, fingerprint_size_mtime, fingerprint_quick
                FROM books
                WHERE is_missing = 0
                  AND COALESCE(resource_type, '') = 'text_novel'
                """
            ).fetchall()
        mapped: dict[str, dict[str, Any]] = {}
        for row in rows:
            path_value = str(row["path"] or "")
            if not path_value or not self._path_in_roots(path_value, roots):
                continue
            mapped[path_value] = {
                "path": path_value,
                "title": row["title"] or "",
                "author": row["author"] or "",
                "series": row["series"] or "",
                "tags_json": row["tags_json"] or "[]",
                "info_text": row["info_text"] or "",
                "thumbnail_path": row["thumbnail_path"],
                "cover_source": row["cover_source"] or "",
                "cover_fingerprint": row["cover_fingerprint"] or "",
                "fingerprint_sha256": row["fingerprint_sha256"] or "",
                "fingerprint_size_mtime": row["fingerprint_size_mtime"] or "",
                "fingerprint_quick": row["fingerprint_quick"] or "",
            }
        return mapped

    def update_text_novel_metadata(
        self,
        path: str,
        *,
        title: str,
        author: str | None,
        series: str | None,
        tags: list[str],
        info_text: str | None,
        defer_archive: bool = False,
    ) -> bool:
        imported = self._normalized_tag_values(tags)
        import_tags_json = json.dumps(imported, ensure_ascii=False)
        title_text = str(title or "")
        author_text = str(author or "")
        series_text = str(series or "")
        info_value = str(info_text or "")
        with self._connection() as conn:
            existing = conn.execute(
                """
                SELECT id, title, author, series, tags_json, import_tags_json,
                       manual_tags_json, hidden_tags_json, info_text
                FROM books
                WHERE path = ? AND COALESCE(resource_type, '') = 'text_novel'
                """,
                (path,),
            ).fetchone()
            if not existing:
                return False
            tags_json = json.dumps(
                self._effective_text_tags(imported, existing["manual_tags_json"], existing["hidden_tags_json"]),
                ensure_ascii=False,
            )
            if (
                str(existing["title"] or "") == title_text
                and str(existing["author"] or "") == author_text
                and str(existing["series"] or "") == series_text
                and self._normalized_tag_values(existing["import_tags_json"]) == imported
                and self._normalized_tag_values(existing["tags_json"]) == self._normalized_tag_values(tags_json)
                and str(existing["info_text"] or "") == info_value
            ):
                return False
            conn.execute(
                """
                UPDATE books
                SET title = ?, author = ?, series = ?, tags_json = ?, import_tags_json = ?,
                    info_text = ?, updated_at = ?
                WHERE id = ?
                """,
                (title_text, author_text or None, series_text or None, tags_json, import_tags_json,
                 info_value or None, now_utc_iso(), int(existing["id"])),
            )
            if (not defer_archive and str(existing["author"] or "") != author_text
                    and self._author_archive_enabled(conn)):
                self._reconcile_author_archive(conn)
        return True

    def upsert_book(self, payload: dict[str, Any]) -> bool:
        path = payload["path"]
        timestamp = now_utc_iso()
        fp_sha = self._fingerprint_or_none(payload.get("fingerprint_sha256"))
        fp_size = self._fingerprint_or_none(payload.get("fingerprint_size_mtime"))
        fp_quick = self._fingerprint_or_none(payload.get("fingerprint_quick"))
        file_mtime = self._resolve_file_mtime(payload, fp_size)
        incoming_cover_source = (
            self._normalize_book_cover_source(payload.get("cover_source"))
            if "cover_source" in payload
            else None
        )
        with self._connection() as conn:
            existing = conn.execute(
                "SELECT id, resource_id, cover_image_path, cover_source, cover_fingerprint, "
                "tags_json, status, manual_tags_json, hidden_tags_json FROM books WHERE path = ?",
                (path,),
            ).fetchone()
            resource_type = payload.get("resource_type", "book")
            if "tags_json" in payload:
                tags_json = payload["tags_json"]
            else:
                tags_json = (existing["tags_json"] or "[]") if existing else "[]"
            if "status" in payload:
                status = payload["status"]
            else:
                status = (existing["status"] or "UNREAD") if existing else "UNREAD"
            import_tags_json = "[]"
            manual_tags_json = "[]"
            hidden_tags_json = "[]"
            if resource_type == COLLECTION_KIND_TEXT_NOVEL:
                imported = self._normalized_tag_values(tags_json)
                manual = self._normalized_tag_values(existing["manual_tags_json"]) if existing else []
                hidden = self._normalized_tag_values(existing["hidden_tags_json"]) if existing else []
                tags_json = json.dumps(self._effective_text_tags(imported, manual, hidden), ensure_ascii=False)
                import_tags_json = json.dumps(imported, ensure_ascii=False)
                manual_tags_json = json.dumps(manual, ensure_ascii=False)
                hidden_tags_json = json.dumps(hidden, ensure_ascii=False)
            if existing:
                cover_source = incoming_cover_source if "cover_source" in payload else existing["cover_source"]
                cover_fingerprint = (
                    payload.get("cover_fingerprint")
                    if "cover_fingerprint" in payload
                    else existing["cover_fingerprint"]
                )
                cover_image_path = (
                    payload.get("cover_image_path")
                    if "cover_image_path" in payload
                    else existing["cover_image_path"]
                )
                conn.execute(
                    """
                    UPDATE books
                    SET file_name = ?, extension = ?, title = ?, author = ?, series = ?, publisher = ?, language = ?,
                        tags_json = ?, import_tags_json = ?, manual_tags_json = ?, hidden_tags_json = ?,
                        status = ?, resource_type = ?, thumbnail_path = ?,
                        cover_image_path = ?, cover_source = ?, cover_fingerprint = ?, info_text = ?,
                        is_missing = 0, missing_reason = NULL,
                        fingerprint_sha256 = COALESCE(?, fingerprint_sha256),
                        fingerprint_size_mtime = COALESCE(?, fingerprint_size_mtime),
                        fingerprint_quick = COALESCE(?, fingerprint_quick),
                        file_mtime = CASE WHEN ? > 0 THEN ? ELSE file_mtime END,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        payload["file_name"],
                        payload["extension"],
                        payload.get("title"),
                        payload.get("author"),
                        payload.get("series"),
                        payload.get("publisher"),
                        payload.get("language"),
                        tags_json,
                        import_tags_json,
                        manual_tags_json,
                        hidden_tags_json,
                        status,
                        payload.get("resource_type", "book"),
                        payload.get("thumbnail_path"),
                        cover_image_path,
                        cover_source,
                        cover_fingerprint,
                        payload.get("info_text"),
                        fp_sha,
                        fp_size,
                        fp_quick,
                        file_mtime,
                        file_mtime,
                        timestamp,
                        existing["id"],
                    ),
                )
                return False

            resource_id = payload.get("resource_id") or uuid4().hex
            conn.execute(
                """
                INSERT INTO books(
                    resource_id, file_name, extension, title, author, series, publisher, language,
                    tags_json, import_tags_json, manual_tags_json, hidden_tags_json,
                    status, resource_type, path, thumbnail_path, cover_image_path, cover_source, cover_fingerprint,
                    info_text, is_missing, missing_reason,
                    fingerprint_sha256, fingerprint_size_mtime, fingerprint_quick, file_mtime, created_at, updated_at
                )
                VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resource_id,
                    payload["file_name"],
                    payload["extension"],
                    payload.get("title"),
                    payload.get("author"),
                    payload.get("series"),
                    payload.get("publisher"),
                    payload.get("language"),
                    tags_json,
                    import_tags_json,
                    manual_tags_json,
                    hidden_tags_json,
                    status,
                    payload.get("resource_type", "book"),
                    path,
                    payload.get("thumbnail_path"),
                    payload.get("cover_image_path"),
                    incoming_cover_source,
                    payload.get("cover_fingerprint"),
                    payload.get("info_text"),
                    fp_sha,
                    fp_size,
                    fp_quick,
                    file_mtime,
                    timestamp,
                    timestamp,
                ),
            )
            return True

    def count_catalog(self) -> dict[str, int]:
        """Visible homepage totals. Page payloads drop missing rows, so this count does too."""
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN COALESCE(resource_type, '') != ? AND is_missing = 0 THEN 1 ELSE 0 END), 0) AS books,
                    COALESCE(SUM(CASE WHEN COALESCE(resource_type, '') = ? AND is_missing = 0 THEN 1 ELSE 0 END), 0) AS novels
                FROM books
                """,
                (COLLECTION_KIND_TEXT_NOVEL, COLLECTION_KIND_TEXT_NOVEL),
            ).fetchone()
            comics = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN media_kind != ? THEN 1 ELSE 0 END), 0) AS comics,
                    COALESCE(SUM(CASE WHEN media_kind = ? THEN 1 ELSE 0 END), 0) AS videos
                FROM comics
                WHERE is_missing = 0
                """,
                (COMIC_MEDIA_KIND_VIDEO, COMIC_MEDIA_KIND_VIDEO),
            ).fetchone()
        return {
            "books": int(row["books"] or 0),
            "novels": int(row["novels"] or 0),
            "comics": int(comics["comics"] or 0),
            "videos": int(comics["videos"] or 0),
        }

    def list_books(
        self,
        include_missing: bool | None = None,
        *,
        resource_type: str | None = None,
        exclude_resource_type: str | None = None,
        order_by: str | None = None,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []
        if include_missing is True:
            conditions.append("is_missing = 1")
        elif include_missing is False:
            conditions.append("is_missing = 0")
        if resource_type is not None:
            conditions.append("COALESCE(resource_type, '') = ?")
            params.append(str(resource_type))
        if exclude_resource_type is not None:
            conditions.append("COALESCE(resource_type, '') != ?")
            params.append(str(exclude_resource_type))
        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        if order_by:
            order_clause = self._text_novel_order_clause(order_by)
        else:
            order_clause = "lower(COALESCE(title, file_name))"

        query = f"""
            SELECT {self._BOOK_ROW_COLUMNS}
            FROM books
            {where_clause}
            ORDER BY {order_clause}
        """
        with self._connection() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()  # noqa: S608
        return [self._book_record(row) for row in rows]

    _BOOK_ROW_COLUMNS = """resource_id, file_name, extension, title, author, series, publisher, language, tags_json, status,
                   resource_type, path, thumbnail_path, cover_image_path, cover_source, cover_fingerprint,
                   info_text, is_missing, missing_reason, file_mtime"""

    @staticmethod
    def _book_record(row: sqlite3.Row) -> dict[str, Any]:
        tags_value = row["tags_json"] or "[]"
        try:
            tags = json.loads(tags_value)
        except json.JSONDecodeError:
            tags = []
        if not isinstance(tags, list):
            tags = []
        return {
            "resource_id": row["resource_id"],
            "file_name": row["file_name"],
            "extension": row["extension"],
            "title": row["title"] or Path(row["file_name"]).stem,
            "author": row["author"] or "",
            "series": row["series"] or "",
            "publisher": row["publisher"],
            "language": row["language"],
            "tags": [str(item) for item in tags],
            "status": row["status"],
            "resource_type": row["resource_type"],
            "path": row["path"],
            "thumbnail_path": row["thumbnail_path"],
            "cover_image_path": row["cover_image_path"],
            "cover_source": row["cover_source"],
            "cover_fingerprint": row["cover_fingerprint"],
            "info_text": row["info_text"],
            "is_missing": bool(row["is_missing"]),
            "missing_reason": row["missing_reason"],
            "file_mtime": int(row["file_mtime"] or 0),
        }

    def get_book_row_by_resource_id(self, resource_id: str) -> dict[str, Any] | None:
        """Single-row lookup backed by the UNIQUE index on books.resource_id; includes missing rows."""
        with self._connection() as conn:
            row = conn.execute(
                f"SELECT {self._BOOK_ROW_COLUMNS} FROM books WHERE resource_id = ?",  # noqa: S608
                (str(resource_id or ""),),
            ).fetchone()
        return self._book_record(row) if row else None

    @staticmethod
    def _path_in_roots(path_value: str, roots: list[str]) -> bool:
        normalized_path = os.path.normcase(os.path.normpath(str(path_value or "")))
        for root in roots:
            normalized_root = os.path.normcase(os.path.normpath(str(root or "")))
            if not normalized_root:
                continue
            if normalized_path == normalized_root:
                return True
            if normalized_path.startswith(normalized_root + os.sep):
                return True
        return False

    def list_books_in_roots(self, roots: list[str], *, resource_type: str | None = None) -> list[dict[str, Any]]:
        records = self.list_books(include_missing=False)
        scoped: list[dict[str, Any]] = []
        for record in records:
            if resource_type is not None and str(record.get("resource_type") or "") != resource_type:
                continue
            if self._path_in_roots(str(record.get("path") or ""), roots):
                scoped.append(record)
        return scoped

    def list_comics_in_roots(self, roots: list[str]) -> list[dict[str, Any]]:
        records = self.list_comics(include_missing=False)
        return [record for record in records if self._path_in_roots(str(record.get("path") or ""), roots)]

    def read_scan_report(self) -> dict[str, Any]:
        default: dict[str, Any] = {
            "added_count": 0,
            "updated_count": 0,
            "ignored_unsupported": 0,
            "skipped_unchanged_count": 0,
            "name_conflicts": [],
            "removed_missing_count": 0,
            "removed_missing_book_count": 0,
            "removed_missing_comic_count": 0,
            "errors": [],
            "warnings": [],
            "unsupported_files": [],
            "scanned_files": 0,
            "text_added_count": 0,
            "text_updated_count": 0,
            "text_scanned_files": 0,
            "text_errors": [],
            "comic_placeholder_copied_count": 0,
            "comic_thumbnail_enqueued_count": 0,
            "comic_thumbnail_workers_used": 0,
            "comic_large_image_downscaled_count": 0,
            "updated_at": None,
        }
        if not self.scan_report_path.exists():
            return default
        try:
            data = json.loads(self.scan_report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default
        if not isinstance(data, dict):
            return default
        merged = dict(default)
        merged.update(data)
        return merged

    def write_scan_report(self, summary: dict[str, Any]) -> None:
        payload = dict(summary)
        payload["updated_at"] = now_utc_iso()
        self.scan_report_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def record_scan_event(self, trigger: str, summary: dict[str, Any]) -> None:
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO scan_events(created_at, trigger, summary_json) VALUES(?, ?, ?)",
                (now_utc_iso(), trigger, json.dumps(summary, ensure_ascii=False)),
            )

    def list_active_books_for_thumbnail_task(self, roots: list[str] | None = None) -> list[dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT id, resource_id, file_name, extension, title, path, thumbnail_path,
                       cover_image_path, cover_source, cover_fingerprint
                FROM books
                WHERE is_missing = 0
                AND resource_type != 'text_novel'
                ORDER BY lower(COALESCE(title, file_name))
                """
            ).fetchall()
        records = [dict(row) for row in rows]
        if not roots:
            return records
        return [record for record in records if self._path_in_roots(str(record.get("path") or ""), roots)]

    def list_active_text_novels_for_thumbnail_task(self, roots: list[str] | None = None) -> list[dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT id, resource_id, file_name, extension, title, path, thumbnail_path,
                       cover_source, cover_fingerprint
                FROM books
                WHERE is_missing = 0
                  AND resource_type = 'text_novel'
                ORDER BY lower(COALESCE(title, file_name))
                """
            ).fetchall()
        records = [dict(row) for row in rows]
        if not roots:
            return records
        return [record for record in records if self._path_in_roots(str(record.get("path") or ""), roots)]

    def list_active_comics_for_thumbnail_task(self, roots: list[str] | None = None) -> list[dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT id, resource_id, title, path, media_kind, cover_image_path, thumbnail_path
                     , cover_fingerprint, folder_size_mtime, duration_ms, media_width, media_height
                FROM comics
                WHERE is_missing = 0
                ORDER BY lower(title)
                """
            ).fetchall()
        records = [dict(row) for row in rows]
        for record in records:
            record["media_kind"] = normalize_comic_media_kind(record.get("media_kind"))
        if not roots:
            return records
        return [record for record in records if self._path_in_roots(str(record.get("path") or ""), roots)]

    def clear_all_thumbnail_paths(self, roots: list[str] | None = None) -> int:
        if roots:
            records = self.list_active_books_for_thumbnail_task(roots=roots)
            ids = [int(record["id"]) for record in records if record.get("thumbnail_path")]
            if not ids:
                return 0
            placeholders = ",".join(["?"] * len(ids))
            with self._connection() as conn:
                cursor = conn.execute(
                    f"UPDATE books SET thumbnail_path = NULL, updated_at = ? WHERE id IN ({placeholders})",  # noqa: S608
                    (now_utc_iso(), *ids),
                )
                changed = cursor.rowcount if cursor.rowcount is not None else 0
            return max(0, int(changed))
        with self._connection() as conn:
            cursor = conn.execute(
                """
                UPDATE books
                SET thumbnail_path = NULL, updated_at = ?
                WHERE thumbnail_path IS NOT NULL AND thumbnail_path != ''
                """,
                (now_utc_iso(),),
            )
            changed = cursor.rowcount if cursor.rowcount is not None else 0
        return max(0, int(changed))

    def update_book_thumbnail_path(self, book_id: int, thumbnail_path: str | None) -> None:
        with self._connection() as conn:
            conn.execute(
                "UPDATE books SET thumbnail_path = ?, updated_at = ? WHERE id = ?",
                (thumbnail_path, now_utc_iso(), int(book_id)),
            )

    def update_book_thumbnail_state(
        self,
        book_id: int,
        *,
        thumbnail_path: str | None,
        cover_source: str | None,
        cover_fingerprint: str | None = None,
    ) -> None:
        normalized_source = self._normalize_book_cover_source(cover_source)
        with self._connection() as conn:
            conn.execute(
                """
                UPDATE books
                SET thumbnail_path = ?, cover_source = ?, cover_fingerprint = ?, updated_at = ?
                WHERE id = ?
                """,
                (thumbnail_path, normalized_source, cover_fingerprint, now_utc_iso(), int(book_id)),
            )

    @staticmethod
    def _normalize_book_cover_source(value: object) -> str | None:
        normalized = str(value or "").strip().lower() or None
        if normalized not in {None, "manual", "sidecar"}:
            raise ValueError(f"Unsupported cover source: {value}")
        return normalized

    def clear_all_comic_thumbnail_paths(self, roots: list[str] | None = None) -> int:
        if roots:
            records = self.list_active_comics_for_thumbnail_task(roots=roots)
            ids = [int(record["id"]) for record in records if record.get("thumbnail_path")]
            if not ids:
                return 0
            placeholders = ",".join(["?"] * len(ids))
            with self._connection() as conn:
                cursor = conn.execute(
                    f"UPDATE comics SET thumbnail_path = NULL, updated_at = ? WHERE id IN ({placeholders})",  # noqa: S608
                    (now_utc_iso(), *ids),
                )
                changed = cursor.rowcount if cursor.rowcount is not None else 0
            return max(0, int(changed))
        with self._connection() as conn:
            cursor = conn.execute(
                """
                UPDATE comics
                SET thumbnail_path = NULL, updated_at = ?
                WHERE thumbnail_path IS NOT NULL AND thumbnail_path != ''
                """,
                (now_utc_iso(),),
            )
            changed = cursor.rowcount if cursor.rowcount is not None else 0
        return max(0, int(changed))

    def update_comic_thumbnail_path(self, comic_id: int, thumbnail_path: str | None) -> None:
        with self._connection() as conn:
            conn.execute(
                "UPDATE comics SET thumbnail_path = ?, updated_at = ? WHERE id = ?",
                (thumbnail_path, now_utc_iso(), int(comic_id)),
            )

    def update_comic_thumbnail_state(
        self,
        comic_id: int,
        *,
        thumbnail_path: str | None,
        cover_fingerprint: str | None = None,
    ) -> None:
        with self._connection() as conn:
            conn.execute(
                "UPDATE comics SET thumbnail_path = ?, cover_fingerprint = ?, updated_at = ? WHERE id = ?",
                (thumbnail_path, cover_fingerprint, now_utc_iso(), int(comic_id)),
            )

    def update_comic_video_metadata(
        self,
        comic_id: int,
        *,
        duration_ms: int | None = None,
        media_width: int | None = None,
        media_height: int | None = None,
        thumbnail_path: str | None = None,
        cover_fingerprint: str | None = None,
        touch_thumbnail: bool = False,
    ) -> None:
        """Store first-frame/duration facts for a video row.

        Only the fields that are supplied are written, so a failed frame extraction can
        still record the duration it managed to read.
        """
        assignments = ["updated_at = ?"]
        params: list[Any] = [now_utc_iso()]
        if duration_ms is not None:
            assignments.append("duration_ms = ?")
            params.append(max(0, int(duration_ms)))
        if media_width is not None:
            assignments.append("media_width = ?")
            params.append(max(0, int(media_width)))
        if media_height is not None:
            assignments.append("media_height = ?")
            params.append(max(0, int(media_height)))
        if touch_thumbnail:
            assignments.append("thumbnail_path = ?")
            params.append(thumbnail_path)
        if cover_fingerprint is not None:
            assignments.append("cover_fingerprint = ?")
            params.append(cover_fingerprint)
        params.append(int(comic_id))
        with self._connection() as conn:
            conn.execute(
                f"UPDATE comics SET {', '.join(assignments)} WHERE id = ?",  # noqa: S608
                tuple(params),
            )

    def get_book_int_id(self, resource_id: str) -> int | None:
        """Return the integer primary key for a given resource_id (UUID hex)."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT id FROM books WHERE resource_id = ?",
                (resource_id,),
            ).fetchone()
        return int(row["id"]) if row else None

    def upsert_comic(self, payload: dict[str, Any]) -> bool:
        path = payload["path"]
        timestamp = now_utc_iso()
        media_kind = normalize_comic_media_kind(payload.get("media_kind"))
        duration_ms = max(0, int(payload.get("duration_ms") or 0))
        media_width = max(0, int(payload.get("media_width") or 0))
        media_height = max(0, int(payload.get("media_height") or 0))
        with self._connection() as conn:
            existing = conn.execute("SELECT id FROM comics WHERE path = ?", (path,)).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE comics
                    SET title = ?, comic_root = ?, media_kind = ?, cover_image_path = ?, thumbnail_path = ?,
                        cover_fingerprint = ?, folder_size_mtime = ?, folder_mtime = ?, folder_modified_at = ?, image_count = ?,
                        duration_ms = ?, media_width = ?, media_height = ?,
                        info_text = ?, is_missing = 0, missing_reason = NULL, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        payload["title"],
                        payload.get("comic_root"),
                        media_kind,
                        payload.get("cover_image_path"),
                        payload.get("thumbnail_path"),
                        payload.get("cover_fingerprint"),
                        payload.get("folder_size_mtime"),
                        int(payload.get("folder_mtime") or 0),
                        int(payload.get("folder_modified_at") or 0),
                        int(payload.get("image_count") or 0),
                        duration_ms,
                        media_width,
                        media_height,
                        payload.get("info_text"),
                        timestamp,
                        existing["id"],
                    ),
                )
                return False

            resource_id = payload.get("resource_id") or uuid4().hex
            conn.execute(
                """
                INSERT INTO comics(
                    resource_id, title, path, comic_root, media_kind, cover_image_path, thumbnail_path, cover_fingerprint,
                    folder_size_mtime, folder_mtime, folder_modified_at, image_count,
                    duration_ms, media_width, media_height,
                    info_text, is_missing, missing_reason, created_at, updated_at
                )
                VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, ?, ?)
                """,
                (
                    resource_id,
                    payload["title"],
                    path,
                    payload.get("comic_root"),
                    media_kind,
                    payload.get("cover_image_path"),
                    payload.get("thumbnail_path"),
                    payload.get("cover_fingerprint"),
                    payload.get("folder_size_mtime"),
                    int(payload.get("folder_mtime") or 0),
                    int(payload.get("folder_modified_at") or 0),
                    int(payload.get("image_count") or 0),
                    duration_ms,
                    media_width,
                    media_height,
                    payload.get("info_text"),
                    timestamp,
                    timestamp,
                ),
            )
            return True

    def list_comics(self, include_missing: bool | None = None, order_by: str = "folder_mtime_desc") -> list[dict[str, Any]]:
        where_clause = ""
        if include_missing is True:
            where_clause = "WHERE is_missing = 1"
        elif include_missing is False:
            where_clause = "WHERE is_missing = 0"
        order_clause = self._comic_order_clause(order_by)

        query = f"""
            SELECT {self._COMIC_ROW_COLUMNS}
            FROM comics
            {where_clause}
            ORDER BY {order_clause}
        """
        with self._connection() as conn:
            rows = conn.execute(query).fetchall()
        return [self._comic_record(row) for row in rows]

    _COMIC_ROW_COLUMNS = """resource_id, title, tags_json, path, comic_root, media_kind, cover_image_path, thumbnail_path,
                   cover_fingerprint, folder_size_mtime, folder_mtime, folder_modified_at,
                   image_count, duration_ms, media_width, media_height, info_text, is_missing, missing_reason"""

    @staticmethod
    def _comic_record(row: sqlite3.Row) -> dict[str, Any]:
        record = dict(row)
        record["media_kind"] = normalize_comic_media_kind(record.get("media_kind"))
        try:
            tags = json.loads(record.get("tags_json") or "[]")
        except (TypeError, json.JSONDecodeError):
            tags = []
        record["tags"] = [str(item) for item in tags] if isinstance(tags, list) else []
        return record

    def get_comic_row_by_resource_id(self, resource_id: str) -> dict[str, Any] | None:
        """Single-row lookup backed by the UNIQUE index on comics.resource_id; includes missing rows."""
        with self._connection() as conn:
            row = conn.execute(
                f"SELECT {self._COMIC_ROW_COLUMNS} FROM comics WHERE resource_id = ?",  # noqa: S608
                (str(resource_id or ""),),
            ).fetchone()
        return self._comic_record(row) if row else None

    def backfill_book_file_mtime(self) -> int:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT id, path, fingerprint_size_mtime
                FROM books
                WHERE COALESCE(file_mtime, 0) <= 0
                """
            ).fetchall()
            updated = 0
            for row in rows:
                book_id = int(row["id"])
                mtime = self._mtime_from_size_mtime(row["fingerprint_size_mtime"])
                if mtime <= 0:
                    path_value = str(row["path"] or "")
                    file_path = Path(path_value)
                    if not path_value or not file_path.exists() or not file_path.is_file():
                        continue
                    try:
                        mtime = int(file_path.stat().st_mtime)
                    except OSError as exc:
                        append_scan_log(
                            f"book_file_mtime_backfill_failed | id={book_id} | path={path_value} | reason={exc}"
                        )
                        continue
                if mtime <= 0:
                    continue
                conn.execute(
                    "UPDATE books SET file_mtime = ?, updated_at = ? WHERE id = ?",
                    (mtime, now_utc_iso(), book_id),
                )
                updated += 1
        return updated

    def backfill_comic_folder_modified_at(self) -> int:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT id, path
                FROM comics
                WHERE COALESCE(folder_modified_at, 0) <= 0
                """
            ).fetchall()
            updated = 0
            for row in rows:
                comic_id = int(row["id"])
                path_value = str(row["path"] or "")
                folder_path = Path(path_value)
                if not path_value or not folder_path.exists() or not folder_path.is_dir():
                    continue
                try:
                    folder_mtime = int(folder_path.stat().st_mtime)
                except OSError as exc:
                    append_scan_log(
                        f"comic_folder_mtime_backfill_failed | id={comic_id} | path={path_value} | reason={exc}"
                    )
                    continue
                conn.execute(
                    "UPDATE comics SET folder_modified_at = ?, updated_at = ? WHERE id = ?",
                    (folder_mtime, now_utc_iso(), comic_id),
                )
                updated += 1
        return updated

    def get_comic_int_id(self, resource_id: str) -> int | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT id FROM comics WHERE resource_id = ?",
                (resource_id,),
            ).fetchone()
        return int(row["id"]) if row else None

    def add_comic_to_favorites(self, comic_id: int) -> None:
        import datetime
        with self._connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO favorite_comics (comic_id, added_at) VALUES (?, ?)",
                (comic_id, datetime.datetime.now().isoformat()),
            )

    def remove_comic_from_favorites(self, comic_id: int) -> None:
        with self._connection() as conn:
            conn.execute(
                "DELETE FROM favorite_comics WHERE comic_id = ?",
                (comic_id,),
            )

    def get_favorite_comics(self, order: str = "desc", order_by: str | None = None) -> list[dict[str, Any]]:
        order_text = str(order or "").strip().lower()
        order_sql = "ASC" if order_text == "asc" else "DESC"
        order_clause = self._comic_order_clause(order_by) if order_by else f"fc.added_at {order_sql}"
        query = f"""SELECT c.*, fc.added_at AS favorite_added_at
                    FROM comics c
                    INNER JOIN favorite_comics fc ON c.id = fc.comic_id
                    ORDER BY {order_clause}, fc.added_at DESC"""
        with self._connection() as conn:
            rows = conn.execute(query).fetchall()
        return [dict(row) for row in rows]

    def is_favorite_comic(self, comic_id: int) -> bool:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM favorite_comics WHERE comic_id = ?",
                (comic_id,),
            ).fetchone()
        return row is not None


    # ==================================================================
    # Collections & Favorites (added by _final_implement.py)
    # ==================================================================

    def _init_collections_tables(self) -> None:
        """Create collections/favorites tables if they don't exist."""
        with self._connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS collections (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    name        TEXT    NOT NULL,
                    description TEXT    NOT NULL DEFAULT '',
                    kind        TEXT    NOT NULL DEFAULT 'book',
                    created_at  TEXT    NOT NULL DEFAULT '',
                    rule_enabled INTEGER NOT NULL DEFAULT 0,
                    rule_json TEXT NOT NULL DEFAULT '{"version":2,"matchMode":"all","conditions":[]}',
                    rule_updated_at TEXT
                    ,archive_preset TEXT NOT NULL DEFAULT ''
                    ,archive_key TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS collection_books (
                    collection_id INTEGER NOT NULL,
                    book_id       INTEGER NOT NULL,
                    added_at      TEXT    NOT NULL DEFAULT '',
                    manual_source INTEGER NOT NULL DEFAULT 1,
                    rule_source   INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (collection_id, book_id),
                    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS collection_comics (
                    collection_id INTEGER NOT NULL,
                    comic_id      INTEGER NOT NULL,
                    added_at      TEXT    NOT NULL DEFAULT '',
                    manual_source INTEGER NOT NULL DEFAULT 1,
                    rule_source   INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (collection_id, comic_id),
                    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS favorite_books (
                    book_id  INTEGER PRIMARY KEY,
                    added_at TEXT    NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS collection_rule_book_exclusions (
                    collection_id INTEGER NOT NULL,
                    book_id INTEGER NOT NULL,
                    excluded_at TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (collection_id, book_id),
                    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE,
                    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS collection_rule_comic_exclusions (
                    collection_id INTEGER NOT NULL,
                    comic_id INTEGER NOT NULL,
                    excluded_at TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (collection_id, comic_id),
                    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE,
                    FOREIGN KEY (comic_id) REFERENCES comics(id) ON DELETE CASCADE
                );
            """)
            self._ensure_column(
                conn,
                "collections",
                "kind",
                "ALTER TABLE collections ADD COLUMN kind TEXT NOT NULL DEFAULT 'book'",
            )
            self._ensure_column(
                conn,
                "collections",
                "rule_enabled",
                "ALTER TABLE collections ADD COLUMN rule_enabled INTEGER NOT NULL DEFAULT 0",
            )
            self._ensure_column(
                conn,
                "collections",
                "rule_json",
                "ALTER TABLE collections ADD COLUMN rule_json TEXT NOT NULL DEFAULT '{\"version\":2,\"matchMode\":\"all\",\"conditions\":[]}'",
            )
            self._ensure_column(
                conn,
                "collections",
                "rule_updated_at",
                "ALTER TABLE collections ADD COLUMN rule_updated_at TEXT",
            )
            self._ensure_column(conn, "collections", "archive_preset", "ALTER TABLE collections ADD COLUMN archive_preset TEXT NOT NULL DEFAULT ''")
            self._ensure_column(conn, "collections", "archive_key", "ALTER TABLE collections ADD COLUMN archive_key TEXT NOT NULL DEFAULT ''")
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_collections_archive_key "
                "ON collections(archive_preset, archive_key) "
                "WHERE archive_preset = 'text_novel_author' AND archive_key != ''"
            )
            for table_name in ("collection_books", "collection_comics"):
                self._ensure_column(
                    conn,
                    table_name,
                    "manual_source",
                    f"ALTER TABLE {table_name} ADD COLUMN manual_source INTEGER NOT NULL DEFAULT 1",
                )
                self._ensure_column(
                    conn,
                    table_name,
                    "rule_source",
                    f"ALTER TABLE {table_name} ADD COLUMN rule_source INTEGER NOT NULL DEFAULT 0",
                )

    def _migrate_typed_collections(self) -> None:
        """Split mixed collections by kind and fold favorites into default named lists."""
        with self._connection() as conn:
            conn.execute(
                "UPDATE collections SET kind = ? WHERE kind IS NULL OR trim(kind) = ''",
                (COLLECTION_KIND_BOOK,),
            )
            conn.execute(
                """
                DELETE FROM collection_books
                WHERE collection_id IN (SELECT id FROM collections WHERE kind = ?)
                  AND book_id IN (SELECT id FROM books WHERE resource_type = ?)
                """,
                (COLLECTION_KIND_BOOK, COLLECTION_KIND_TEXT_NOVEL),
            )
            conn.execute(
                """
                DELETE FROM collection_books
                WHERE collection_id IN (SELECT id FROM collections WHERE kind = ?)
                  AND book_id IN (
                      SELECT id FROM books WHERE COALESCE(resource_type, '') != ?
                  )
                """,
                (COLLECTION_KIND_TEXT_NOVEL, COLLECTION_KIND_TEXT_NOVEL),
            )
        if self.get_setting(FAVORITES_MIGRATED_SETTING, False):
            return
        self._migrate_favorite_books_into_collections()
        self._migrate_favorite_comics_into_collections()
        self.set_setting(FAVORITES_MIGRATED_SETTING, True)

    def _ensure_named_collection(self, name: str, kind: str) -> int:
        kind_value = normalize_collection_kind(kind)
        with self._connection() as conn:
            row = conn.execute(
                "SELECT id FROM collections WHERE name = ? AND kind = ? ORDER BY id ASC LIMIT 1",
                (name, kind_value),
            ).fetchone()
            if row:
                return int(row["id"])
            cur = conn.execute(
                "INSERT INTO collections (name, description, kind, created_at) VALUES (?, '', ?, ?)",
                (name, kind_value, now_utc_iso()),
            )
            return int(cur.lastrowid)

    def _migrate_favorite_books_into_collections(self) -> None:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT fb.book_id, fb.added_at, b.resource_type
                FROM favorite_books fb
                INNER JOIN books b ON b.id = fb.book_id
                """
            ).fetchall()
        if not rows:
            return
        by_kind: dict[str, list[tuple[int, str]]] = {
            COLLECTION_KIND_BOOK: [],
            COLLECTION_KIND_TEXT_NOVEL: [],
        }
        for row in rows:
            kind = book_collection_kind(row["resource_type"])
            by_kind[kind].append((int(row["book_id"]), str(row["added_at"] or now_utc_iso())))
        for kind, members in by_kind.items():
            if not members:
                continue
            cid = self._ensure_named_collection(DEFAULT_FAVORITES_COLLECTION_NAME, kind)
            with self._connection() as conn:
                conn.executemany(
                    "INSERT OR IGNORE INTO collection_books (collection_id, book_id, added_at) VALUES (?, ?, ?)",
                    [(cid, book_id, added_at) for book_id, added_at in members],
                )

    def _migrate_favorite_comics_into_collections(self) -> None:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT comic_id, added_at FROM favorite_comics"
            ).fetchall()
        if not rows:
            return
        cid = self._ensure_named_collection(DEFAULT_FAVORITES_COLLECTION_NAME, COLLECTION_KIND_COMIC)
        with self._connection() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO collection_comics (collection_id, comic_id, added_at) VALUES (?, ?, ?)",
                [
                    (cid, int(row["comic_id"]), str(row["added_at"] or now_utc_iso()))
                    for row in rows
                ],
            )

    # -- Collections --------------------------------------------------

    def create_collection(self, name: str, description: str = "", kind: str = COLLECTION_KIND_BOOK) -> int:
        """Create a new collection and return its id."""
        self._init_collections_tables()
        kind_value = normalize_collection_kind(kind)
        with self._connection() as conn:
            cur = conn.execute(
                "INSERT INTO collections (name, description, kind, created_at) VALUES (?, ?, ?, ?)",
                (name, description, kind_value, now_utc_iso()),
            )
            return cur.lastrowid

    @staticmethod
    def _collection_rule_storage(kind: str) -> tuple[str, str, str, str]:
        if kind == COLLECTION_KIND_COMIC:
            return "comics", "collection_comics", "comic_id", "collection_rule_comic_exclusions"
        return "books", "collection_books", "book_id", "collection_rule_book_exclusions"

    @staticmethod
    def _collection_rule_resource_payload(record: dict[str, Any], kind: str) -> dict[str, Any]:
        return {
            "id": int(record["id"]),
            "resourceId": str(record.get("resource_id") or ""),
            "kind": kind,
            "title": str(record.get("title") or record.get("file_name") or ""),
            "sourceName": source_name_for_record(record, kind),
            "path": str(record.get("path") or ""),
        }

    def _collection_rule_resources(
        self,
        conn: sqlite3.Connection,
        kind: str,
    ) -> list[dict[str, Any]]:
        if kind == COLLECTION_KIND_COMIC:
            rows = conn.execute(
                "SELECT id, resource_id, title, tags_json, path FROM comics WHERE is_missing = 0 ORDER BY id"
            ).fetchall()
        elif kind == COLLECTION_KIND_TEXT_NOVEL:
            rows = conn.execute(
                "SELECT id, resource_id, file_name, extension, title, author, publisher, language, "
                "series, tags_json, path FROM books "
                "WHERE is_missing = 0 AND COALESCE(resource_type, '') = ? ORDER BY id",
                (COLLECTION_KIND_TEXT_NOVEL,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, resource_id, file_name, extension, title, author, publisher, language, "
                "tags_json, path FROM books "
                "WHERE is_missing = 0 AND COALESCE(resource_type, '') != ? ORDER BY id",
                (COLLECTION_KIND_TEXT_NOVEL,),
            ).fetchall()
        return [dict(row) for row in rows]

    def _collection_rule_preview_in_connection(
        self,
        conn: sqlite3.Connection,
        *,
        collection: dict[str, Any],
        enabled: bool,
        rule: dict[str, Any],
        disable_mode: str = "",
    ) -> dict[str, Any]:
        collection_id = int(collection["id"])
        kind = normalize_collection_kind(collection.get("kind"))
        _resource_table, link_table, resource_column, exclusion_table = self._collection_rule_storage(kind)
        resources = self._collection_rule_resources(conn, kind)
        resource_by_id = {int(item["id"]): item for item in resources}
        link_rows = conn.execute(
            f"SELECT {resource_column} AS resource_id, manual_source, rule_source, added_at "  # noqa: S608
            f"FROM {link_table} WHERE collection_id = ?",  # noqa: S608
            (collection_id,),
        ).fetchall()
        links = {int(row["resource_id"]): dict(row) for row in link_rows}
        exclusion_rows = conn.execute(
            f"SELECT {resource_column} AS resource_id FROM {exclusion_table} WHERE collection_id = ?",  # noqa: S608
            (collection_id,),
        ).fetchall()
        exclusion_ids = {int(row["resource_id"]) for row in exclusion_rows}

        matched = (
            [
                item
                for item in resources
                if matches_collection_rule(item, rule, kind=kind)
            ]
            if enabled
            else []
        )
        matched_ids = {int(item["id"]) for item in matched}
        excluded = [item for item in matched if int(item["id"]) in exclusion_ids]
        effective = [item for item in matched if int(item["id"]) not in exclusion_ids]
        effective_ids = {int(item["id"]) for item in effective}
        add = [item for item in effective if int(item["id"]) not in links]
        manual_kept = [
            resource_by_id[resource_id]
            for resource_id, link in links.items()
            if int(link.get("manual_source") or 0) and resource_id in resource_by_id
        ]
        if not enabled and disable_mode == "convert":
            existing_manual_ids = {int(item["id"]) for item in manual_kept}
            manual_kept.extend(
                resource_by_id[resource_id]
                for resource_id, link in links.items()
                if int(link.get("rule_source") or 0)
                and resource_id in resource_by_id
                and resource_id not in existing_manual_ids
            )
        remove = [
            resource_by_id[resource_id]
            for resource_id, link in links.items()
            if int(link.get("rule_source") or 0)
            and resource_id not in effective_ids
            and not int(link.get("manual_source") or 0)
            and resource_id in resource_by_id
            and not (not enabled and disable_mode == "convert")
        ]

        def payloads(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [self._collection_rule_resource_payload(item, kind) for item in items]

        return {
            "collection": {
                "id": collection_id,
                "name": str(collection.get("name") or ""),
                "kind": kind,
            },
            "enabled": bool(enabled),
            "rule": rule,
            "disableMode": disable_mode,
            "summary": {
                "matched": len(matched),
                "add": len(add),
                "remove": len(remove),
                "manual_kept": len(manual_kept),
                "excluded": len(excluded),
            },
            "matched": payloads(matched),
            "add": payloads(add),
            "remove": payloads(remove),
            "manualKept": payloads(manual_kept),
            "excluded": payloads(excluded),
            "_effective_ids": effective_ids,
            "_matched_ids": matched_ids,
            "_links": links,
            "_exclusion_ids": exclusion_ids,
        }

    @staticmethod
    def _public_collection_rule_preview(preview: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in preview.items() if not key.startswith("_")}

    def preview_collection_rule(
        self,
        collection_id: int,
        *,
        enabled: bool,
        rule: dict[str, Any],
        disable_mode: str = "",
    ) -> dict[str, Any]:
        normalized_disable_mode = str(disable_mode or "").strip().lower()
        if normalized_disable_mode not in {"", "remove", "convert"}:
            raise ValueError("invalid_disable_mode")
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM collections WHERE id = ?", (int(collection_id),)).fetchone()
            if not row:
                raise ValueError("collection_not_found")
            normalized_rule = validate_collection_rule(
                rule, enabled=bool(enabled), kind=normalize_collection_kind(row["kind"]),
            )
            if bool(row["rule_enabled"]) and not enabled and not normalized_disable_mode:
                raise ValueError("disable_mode_required")
            preview = self._collection_rule_preview_in_connection(
                conn,
                collection=dict(row),
                enabled=bool(enabled),
                rule=normalized_rule,
                disable_mode=normalized_disable_mode,
            )
        return self._public_collection_rule_preview(preview)

    def _reconcile_enabled_collection_rule(
        self,
        conn: sqlite3.Connection,
        *,
        collection: dict[str, Any],
        rule: dict[str, Any],
    ) -> dict[str, Any]:
        collection_id = int(collection["id"])
        kind = normalize_collection_kind(collection.get("kind"))
        _resource_table, link_table, resource_column, exclusion_table = self._collection_rule_storage(kind)
        preview = self._collection_rule_preview_in_connection(
            conn,
            collection=collection,
            enabled=True,
            rule=rule,
        )
        matched_ids = set(preview["_matched_ids"])
        effective_ids = set(preview["_effective_ids"])
        links = dict(preview["_links"])
        stale_exclusions = set(preview["_exclusion_ids"]) - matched_ids
        for resource_id in stale_exclusions:
            conn.execute(
                f"DELETE FROM {exclusion_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                (collection_id, int(resource_id)),
            )
        for resource_id in effective_ids:
            if resource_id in links:
                conn.execute(
                    f"UPDATE {link_table} SET rule_source = 1 WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, int(resource_id)),
                )
            else:
                conn.execute(
                    f"INSERT INTO {link_table} "  # noqa: S608
                    f"(collection_id, {resource_column}, added_at, manual_source, rule_source) "
                    "VALUES (?, ?, ?, 0, 1)",
                    (collection_id, int(resource_id), now_utc_iso()),
                )
        for resource_id, link in links.items():
            if not int(link.get("rule_source") or 0) or resource_id in effective_ids:
                continue
            if int(link.get("manual_source") or 0):
                conn.execute(
                    f"UPDATE {link_table} SET rule_source = 0 WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, int(resource_id)),
                )
            else:
                conn.execute(
                    f"DELETE FROM {link_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, int(resource_id)),
                )
        return preview

    def _reconcile_resource_collection_rules(
        self, conn: sqlite3.Connection, kind: str, resource_db_id: int,
    ) -> None:
        """Apply every enabled same-kind rule to one changed resource, inside its write transaction."""
        resource_table, link_table, resource_column, exclusion_table = self._collection_rule_storage(kind)
        resource_row = conn.execute(
            f"SELECT * FROM {resource_table} WHERE id = ?", (int(resource_db_id),),  # noqa: S608
        ).fetchone()
        if not resource_row:
            return
        resource = dict(resource_row)
        rows = conn.execute(
            "SELECT id, rule_json FROM collections WHERE kind = ? AND rule_enabled = 1 AND archive_preset = '' ORDER BY id",
            (kind,),
        ).fetchall()
        for collection in rows:
            collection_id = int(collection["id"])
            rule = validate_collection_rule(json.loads(collection["rule_json"]), enabled=True, kind=kind)
            matched = not resource["is_missing"] and matches_collection_rule(resource, rule, kind=kind)
            exclusion = conn.execute(
                f"SELECT 1 FROM {exclusion_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                (collection_id, resource_db_id),
            ).fetchone()
            if exclusion and not matched:
                conn.execute(
                    f"DELETE FROM {exclusion_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, resource_db_id),
                )
            effective = matched and not exclusion
            link = conn.execute(
                f"SELECT manual_source, rule_source FROM {link_table} "  # noqa: S608
                f"WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                (collection_id, resource_db_id),
            ).fetchone()
            if effective:
                conn.execute(
                    f"INSERT INTO {link_table} "  # noqa: S608
                    f"(collection_id, {resource_column}, added_at, manual_source, rule_source) "
                    "VALUES (?, ?, ?, 0, 1) "
                    f"ON CONFLICT(collection_id, {resource_column}) DO UPDATE SET rule_source = 1",  # noqa: S608
                    (collection_id, resource_db_id, now_utc_iso()),
                )
            elif link and int(link["rule_source"] or 0):
                if int(link["manual_source"] or 0):
                    conn.execute(
                        f"UPDATE {link_table} SET rule_source = 0 "  # noqa: S608
                        f"WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                        (collection_id, resource_db_id),
                    )
                else:
                    conn.execute(
                        f"DELETE FROM {link_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                        (collection_id, resource_db_id),
                    )

    @staticmethod
    def _author_archive_enabled(conn: sqlite3.Connection) -> bool:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (AUTHOR_ARCHIVE_ENABLED_SETTING,)).fetchone()
        if not row:
            return False
        try:
            return bool(json.loads(row["value"]))
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _author_archive_rule(author: str) -> dict[str, Any]:
        return {"version": 2, "matchMode": "all", "conditions": [
            {"field": "author", "operator": "equals", "value": author, "caseSensitive": False}
        ]}

    @staticmethod
    def _has_custom_collection_rule(collection: dict[str, Any]) -> bool:
        if bool(collection["rule_enabled"]):
            return True
        try:
            rule = json.loads(str(collection["rule_json"] or "{}"))
            return not isinstance(rule, dict) or bool(rule.get("conditions"))
        except (TypeError, ValueError):
            return True

    def _author_archive_snapshot(self, conn: sqlite3.Connection) -> str:
        """Hash all data that can change this preset's preview or resulting membership."""
        statements = (
            ("SELECT id, path, title, author, is_missing, updated_at FROM books WHERE resource_type = ? ORDER BY id", (COLLECTION_KIND_TEXT_NOVEL,)),
            ("SELECT id, name, description, kind, created_at, rule_enabled, rule_json, archive_preset, archive_key FROM collections ORDER BY id", ()),
            ("SELECT cb.collection_id, cb.book_id, cb.added_at, cb.manual_source, cb.rule_source FROM collection_books cb "
             "JOIN collections c ON c.id = cb.collection_id WHERE c.kind = ? ORDER BY cb.collection_id, cb.book_id", (COLLECTION_KIND_TEXT_NOVEL,)),
            ("SELECT e.collection_id, e.book_id, e.excluded_at FROM collection_rule_book_exclusions e "
             "JOIN collections c ON c.id = e.collection_id WHERE c.kind = ? ORDER BY e.collection_id, e.book_id", (COLLECTION_KIND_TEXT_NOVEL,)),
            ("SELECT value FROM app_settings WHERE key = ?", (AUTHOR_ARCHIVE_ENABLED_SETTING,)),
        )
        digest = hashlib.sha256()
        for query, params in statements:
            rows = [tuple(row) for row in conn.execute(query, params).fetchall()]
            digest.update(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        return digest.hexdigest()

    def _author_archive_plan(self, conn: sqlite3.Connection) -> dict[str, Any]:
        books = conn.execute(
            "SELECT id, author, path FROM books WHERE resource_type = ? AND is_missing = 0 ORDER BY id",
            (COLLECTION_KIND_TEXT_NOVEL,),
        ).fetchall()
        groups: dict[str, dict[str, Any]] = {}
        missing = 0
        for book in books:
            name = str(book["author"] or "").strip()
            if not name:
                missing += 1
                continue
            key = name.casefold()
            group = groups.setdefault(key, {"author": name, "key": key, "bookIds": [], "examples": []})
            group["bookIds"].append(int(book["id"]))
            if len(group["examples"]) < 3:
                group["examples"].append(str(book["path"] or ""))
        collections = [dict(row) for row in conn.execute(
            "SELECT * FROM collections WHERE kind = ? ORDER BY id", (COLLECTION_KIND_TEXT_NOVEL,)
        ).fetchall()]
        by_name: dict[str, list[dict[str, Any]]] = {}
        managed: dict[str, dict[str, Any]] = {}
        for collection in collections:
            by_name.setdefault(str(collection["name"] or "").strip().casefold(), []).append(collection)
            if collection["archive_preset"] == ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR:
                managed[str(collection["archive_key"])] = collection
        rows = []
        for key, group in sorted(groups.items(), key=lambda item: item[0]):
            same = by_name.get(key, [])
            owner = managed.get(key)
            if len(same) > 1 or (owner and any(int(c["id"]) != int(owner["id"]) for c in same)):
                action, reason, collection = "conflict", "duplicate_name", None
            elif owner:
                action, reason, collection = "existing", "", owner
            elif same:
                candidate = same[0]
                if candidate["archive_preset"] or self._has_custom_collection_rule(candidate):
                    action, reason, collection = "conflict", "custom_rule", None
                else:
                    action, reason, collection = "reuse", "", candidate
            else:
                action, reason, collection = "create", "", None
            rows.append({**group, "count": len(group["bookIds"]), "action": action,
                         "reason": reason, "collectionId": int(collection["id"]) if collection else None})
        return {"rows": rows, "managed": managed, "missingAuthorCount": missing,
                "summary": {action: sum(row["action"] == action for row in rows)
                            for action in ("create", "reuse", "existing", "conflict")}}

    def preview_archive_preset(self, *, enabled: bool, disable_mode: str = "", page: int = 1, page_size: int = 20) -> dict[str, Any]:
        if disable_mode not in {"", "remove", "convert"} or (enabled and disable_mode) or (not enabled and disable_mode not in {"remove", "convert"}):
            raise ValueError("invalid_disable_mode")
        self._init_collections_tables()
        with self._connection() as conn:
            conn.execute("BEGIN")
            plan = self._author_archive_plan(conn)
            active = self._author_archive_enabled(conn)
            auto_counts = {int(row[0]): int(row[1]) for row in conn.execute(
                "SELECT cb.collection_id, COUNT(*) FROM collection_books cb "
                "JOIN collections c ON c.id = cb.collection_id "
                "WHERE c.archive_preset = ? AND cb.rule_source = 1 GROUP BY cb.collection_id",
                (ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR,)).fetchall()} if not enabled else {}
            rows = plan["rows"] if enabled else [
                {"author": c["name"], "key": key, "collectionId": int(c["id"]), "action": disable_mode,
                 "count": auto_counts.get(int(c["id"]), 0)}
                for key, c in sorted(plan["managed"].items())
            ]
            fingerprint = self._author_archive_snapshot(conn)
        size = max(1, min(100, int(page_size)))
        number = max(1, int(page))
        return {"id": ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR, "enabled": active, "targetEnabled": bool(enabled),
                "disableMode": disable_mode, "fingerprint": fingerprint,
                "summary": {**plan["summary"], "missingAuthorCount": plan["missingAuthorCount"],
                            "authorCount": len(plan["rows"]), "managedCount": len(plan["managed"]),
                            "affectedMembers": sum(int(r["count"]) for r in rows if r["action"] != "conflict")},
                "rows": {"total": len(rows), "page": number, "pageSize": size,
                         "items": [{k: v for k, v in row.items() if k != "bookIds"} for row in rows[(number-1)*size:number*size]]}}

    def _reconcile_author_archive(self, conn: sqlite3.Connection) -> dict[str, int]:
        plan = self._author_archive_plan(conn)
        now = now_utc_iso()
        managed = dict(plan["managed"])
        frozen_ids = {int(managed[row["key"]]["id"]) for row in plan["rows"]
                      if row["action"] == "conflict" and row["key"] in managed}
        desired: set[tuple[int, int]] = set()
        matched: set[tuple[int, int]] = set()
        for row in plan["rows"]:
            if row["action"] == "conflict":
                continue
            key = row["key"]
            collection = managed.get(key)
            if collection is None:
                if row["action"] == "reuse":
                    conn.execute("UPDATE collections SET archive_preset = ?, archive_key = ? WHERE id = ?",
                                 (ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR, key, row["collectionId"]))
                    collection_id = int(row["collectionId"])
                else:
                    cursor = conn.execute(
                        "INSERT INTO collections(name, kind, created_at, archive_preset, archive_key) VALUES (?, ?, ?, ?, ?)",
                        (row["author"], COLLECTION_KIND_TEXT_NOVEL, now, ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR, key))
                    collection_id = int(cursor.lastrowid)
                managed[key] = {"id": collection_id, "name": row["author"], "archive_key": key}
            else:
                collection_id = int(collection["id"])
            rule_json = json.dumps(self._author_archive_rule(row["author"]), ensure_ascii=False, separators=(",", ":"))
            conn.execute("UPDATE collections SET rule_enabled = 1, rule_json = ?, rule_updated_at = ? "
                         "WHERE id = ? AND (rule_enabled != 1 OR rule_json != ?)",
                         (rule_json, now, collection_id, rule_json))
            matched.update((collection_id, book_id) for book_id in row["bookIds"])
        managed_ids = [int(c["id"]) for c in managed.values() if int(c["id"]) not in frozen_ids]
        if not managed_ids:
            return {"collectionsEvaluated": 0, "matched": 0, "added": 0, "removed": 0, "manualKept": 0, "excluded": 0}
        excluded = {(int(r[0]), int(r[1])) for r in conn.execute(
            "SELECT e.collection_id, e.book_id FROM collection_rule_book_exclusions e "
            "JOIN collections c ON c.id = e.collection_id WHERE c.archive_preset = ?",
            (ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR,)).fetchall() if int(r[0]) not in frozen_ids}
        stale_exclusions = excluded - matched
        conn.executemany("DELETE FROM collection_rule_book_exclusions WHERE collection_id = ? AND book_id = ?", stale_exclusions)
        desired = matched - excluded
        links = {(int(r[0]), int(r[1])): (int(r[2]), int(r[3])) for r in conn.execute(
            "SELECT cb.collection_id, cb.book_id, cb.manual_source, cb.rule_source FROM collection_books cb "
            "JOIN collections c ON c.id = cb.collection_id WHERE c.archive_preset = ?",
            (ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR,)).fetchall() if int(r[0]) not in frozen_ids}
        to_add = desired - {key for key, value in links.items() if value[1]}
        to_remove = {key for key, value in links.items() if value[1]} - desired
        conn.executemany(
            "INSERT INTO collection_books(collection_id, book_id, added_at, manual_source, rule_source) VALUES (?, ?, ?, 0, 1) "
            "ON CONFLICT(collection_id, book_id) DO UPDATE SET rule_source = 1",
            [(cid, bid, now) for cid, bid in to_add])
        conn.executemany("UPDATE collection_books SET rule_source = 0 WHERE collection_id = ? AND book_id = ? AND manual_source = 1",
                         [key for key in to_remove if links[key][0]])
        conn.executemany("DELETE FROM collection_books WHERE collection_id = ? AND book_id = ? AND manual_source = 0",
                         [key for key in to_remove if not links[key][0]])
        return {"collectionsEvaluated": len(managed_ids), "matched": len(matched), "added": len(to_add),
                "removed": len(to_remove), "manualKept": sum(links[key][0] for key in to_remove), "excluded": len(excluded & matched)}

    def save_archive_preset(self, *, enabled: bool, disable_mode: str, fingerprint: str) -> dict[str, Any]:
        if disable_mode not in {"", "remove", "convert"} or (enabled and disable_mode) or (not enabled and disable_mode not in {"remove", "convert"}):
            raise ValueError("invalid_disable_mode")
        self._init_collections_tables()
        with self._connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if fingerprint != self._author_archive_snapshot(conn):
                raise ValueError("stale_preview")
            if enabled:
                summary = self._reconcile_author_archive(conn)
            else:
                ids = [int(row[0]) for row in conn.execute(
                    "SELECT id FROM collections WHERE archive_preset = ?", (ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR,)).fetchall()]
                for cid in ids:
                    if disable_mode == "convert":
                        conn.execute("UPDATE collection_books SET manual_source = 1, rule_source = 0 WHERE collection_id = ? AND rule_source = 1", (cid,))
                    else:
                        conn.execute("UPDATE collection_books SET rule_source = 0 WHERE collection_id = ? AND rule_source = 1", (cid,))
                        conn.execute("DELETE FROM collection_books WHERE collection_id = ? AND manual_source = 0 AND rule_source = 0", (cid,))
                    conn.execute("UPDATE collections SET rule_enabled = 0 WHERE id = ?", (cid,))
                summary = {"collectionsEvaluated": len(ids)}
            conn.execute(
                "INSERT INTO app_settings(key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (AUTHOR_ARCHIVE_ENABLED_SETTING, json.dumps(bool(enabled)), now_utc_iso()))
        return {"id": ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR, "enabled": bool(enabled), "summary": summary}

    def save_collection_rule(
        self,
        collection_id: int,
        *,
        enabled: bool,
        rule: dict[str, Any],
        disable_mode: str = "",
    ) -> dict[str, Any]:
        normalized_disable_mode = str(disable_mode or "").strip().lower()
        if normalized_disable_mode not in {"", "remove", "convert"}:
            raise ValueError("invalid_disable_mode")
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM collections WHERE id = ?", (int(collection_id),)).fetchone()
            if not row:
                raise ValueError("collection_not_found")
            collection = dict(row)
            if collection.get("archive_preset") == ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR and self._author_archive_enabled(conn):
                raise ValueError("archive_preset_managed")
            kind = normalize_collection_kind(collection.get("kind"))
            normalized_rule = validate_collection_rule(rule, enabled=bool(enabled), kind=kind)
            _resource_table, link_table, resource_column, exclusion_table = self._collection_rule_storage(kind)
            if bool(collection.get("rule_enabled")) and not enabled and not normalized_disable_mode:
                raise ValueError("disable_mode_required")
            now = now_utc_iso()
            if not enabled:
                preview = self._collection_rule_preview_in_connection(
                    conn,
                    collection=collection,
                    enabled=False,
                    rule=normalized_rule,
                    disable_mode=normalized_disable_mode,
                )
                if normalized_disable_mode == "convert":
                    conn.execute(
                        f"UPDATE {link_table} SET manual_source = 1, rule_source = 0 "  # noqa: S608
                        "WHERE collection_id = ? AND rule_source = 1",
                        (int(collection_id),),
                    )
                else:
                    conn.execute(
                        f"UPDATE {link_table} SET rule_source = 0 WHERE collection_id = ? AND rule_source = 1",  # noqa: S608
                        (int(collection_id),),
                    )
                    conn.execute(
                        f"DELETE FROM {link_table} WHERE collection_id = ? AND manual_source = 0 AND rule_source = 0",  # noqa: S608
                        (int(collection_id),),
                    )
                conn.execute(f"DELETE FROM {exclusion_table} WHERE collection_id = ?", (int(collection_id),))  # noqa: S608
            else:
                preview = self._reconcile_enabled_collection_rule(
                    conn,
                    collection=collection,
                    rule=normalized_rule,
                )
            conn.execute(
                "UPDATE collections SET rule_enabled = ?, rule_json = ?, rule_updated_at = ?, archive_preset = '', archive_key = '' WHERE id = ?",
                (
                    1 if enabled else 0,
                    json.dumps(normalized_rule, ensure_ascii=False, separators=(",", ":")),
                    now,
                    int(collection_id),
                ),
            )
        return self._public_collection_rule_preview(preview)

    def apply_enabled_collection_rules(self, kinds: set[str] | list[str] | tuple[str, ...]) -> dict[str, int]:
        kind_values = {normalize_collection_kind(kind) for kind in kinds}
        if not kind_values:
            return {
                "collectionsEvaluated": 0,
                "matched": 0,
                "added": 0,
                "removed": 0,
                "manualKept": 0,
                "excluded": 0,
            }
        summary = {
            "collectionsEvaluated": 0,
            "matched": 0,
            "added": 0,
            "removed": 0,
            "manualKept": 0,
            "excluded": 0,
        }
        placeholders = ",".join("?" for _ in kind_values)
        with self._connection() as conn:
            if COLLECTION_KIND_TEXT_NOVEL in kind_values and self._author_archive_enabled(conn):
                archived = self._reconcile_author_archive(conn)
                for key in summary:
                    summary[key] += archived[key]
            rows = conn.execute(
                f"SELECT * FROM collections WHERE rule_enabled = 1 AND archive_preset = '' AND kind IN ({placeholders}) ORDER BY id",  # noqa: S608
                tuple(sorted(kind_values)),
            ).fetchall()
            for row in rows:
                collection = dict(row)
                rule = validate_collection_rule(
                    json.loads(str(collection.get("rule_json") or "{}")),
                    enabled=True,
                    kind=normalize_collection_kind(collection.get("kind")),
                )
                preview = self._reconcile_enabled_collection_rule(
                    conn,
                    collection=collection,
                    rule=rule,
                )
                current = preview["summary"]
                summary["collectionsEvaluated"] += 1
                summary["matched"] += int(current["matched"])
                summary["added"] += int(current["add"])
                summary["removed"] += int(current["remove"])
                summary["manualKept"] += int(current["manual_kept"])
                summary["excluded"] += int(current["excluded"])
        return summary

    def get_collection_rule(self, collection_id: int) -> dict[str, Any]:
        self._init_collections_tables()
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM collections WHERE id = ?", (int(collection_id),)).fetchone()
            if not row:
                raise ValueError("collection_not_found")
            collection = dict(row)
            kind = normalize_collection_kind(collection.get("kind"))
            resource_table, link_table, resource_column, exclusion_table = self._collection_rule_storage(kind)
            try:
                raw_rule = json.loads(str(collection.get("rule_json") or "{}"))
                rule = validate_collection_rule(raw_rule, enabled=bool(collection.get("rule_enabled")), kind=kind)
            except (json.JSONDecodeError, ValueError):
                rule = {"version": 2, "matchMode": "all", "conditions": []}
            if kind == COLLECTION_KIND_COMIC:
                rows = conn.execute(
                    f"SELECT r.id, r.resource_id, r.title, r.path FROM {exclusion_table} e "  # noqa: S608
                    f"INNER JOIN {resource_table} r ON r.id = e.{resource_column} "
                    "WHERE e.collection_id = ? ORDER BY e.excluded_at, r.id",
                    (int(collection_id),),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT r.id, r.resource_id, r.file_name, r.extension, r.title, r.path "  # noqa: S608
                    f"FROM {exclusion_table} e INNER JOIN {resource_table} r ON r.id = e.{resource_column} "
                    "WHERE e.collection_id = ? ORDER BY e.excluded_at, r.id",
                    (int(collection_id),),
                ).fetchall()
            auto_row = conn.execute(
                f"SELECT COUNT(*) AS count FROM {link_table} WHERE collection_id = ? AND rule_source = 1",  # noqa: S608
                (int(collection_id),),
            ).fetchone()
            exclusions = [self._collection_rule_resource_payload(dict(item), kind) for item in rows]
        return {
            "id": int(collection["id"]),
            "name": str(collection.get("name") or ""),
            "kind": kind,
            "enabled": bool(collection.get("rule_enabled")),
            "rule": rule,
            "availableFields": list(available_collection_rule_fields(kind)),
            "updatedAt": collection.get("rule_updated_at"),
            "autoMemberCount": int(auto_row["count"] if auto_row else 0),
            "excludedCount": len(exclusions),
            "exclusions": exclusions,
            "archivePreset": str(collection.get("archive_preset") or ""),
            "archiveManaged": bool(collection.get("archive_preset") == ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR and self.get_setting(AUTHOR_ARCHIVE_ENABLED_SETTING, False)),
        }

    def get_collection_rule_summaries(self) -> list[dict[str, Any]]:
        self._init_collections_tables()
        with self._connection() as conn:
            enabled = self._author_archive_enabled(conn)
            rows = conn.execute("""
                SELECT c.id, c.name, c.kind, c.rule_enabled, c.rule_updated_at, c.archive_preset,
                  COALESCE(b.auto_count, 0) + COALESCE(m.auto_count, 0) AS auto_count,
                  COALESCE(be.excluded_count, 0) + COALESCE(me.excluded_count, 0) AS excluded_count
                FROM collections c
                LEFT JOIN (SELECT collection_id, COUNT(*) auto_count FROM collection_books WHERE rule_source = 1 GROUP BY collection_id) b ON b.collection_id = c.id
                LEFT JOIN (SELECT collection_id, COUNT(*) auto_count FROM collection_comics WHERE rule_source = 1 GROUP BY collection_id) m ON m.collection_id = c.id
                LEFT JOIN (SELECT collection_id, COUNT(*) excluded_count FROM collection_rule_book_exclusions GROUP BY collection_id) be ON be.collection_id = c.id
                LEFT JOIN (SELECT collection_id, COUNT(*) excluded_count FROM collection_rule_comic_exclusions GROUP BY collection_id) me ON me.collection_id = c.id
                ORDER BY c.created_at DESC
            """).fetchall()
        return [{"id": int(r["id"]), "name": r["name"], "kind": r["kind"], "enabled": bool(r["rule_enabled"]),
                 "updatedAt": r["rule_updated_at"], "autoMemberCount": int(r["auto_count"]),
                 "excludedCount": int(r["excluded_count"]), "archivePreset": str(r["archive_preset"] or ""),
                 "archiveManaged": bool(enabled and r["archive_preset"] == ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR)} for r in rows]

    def clear_collection_rule_exclusion(self, collection_id: int, resource_db_id: int) -> dict[str, Any]:
        self._init_collections_tables()
        restored = False
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM collections WHERE id = ?", (int(collection_id),)).fetchone()
            if not row:
                raise ValueError("collection_not_found")
            collection = dict(row)
            kind = normalize_collection_kind(collection.get("kind"))
            resource_table, link_table, resource_column, exclusion_table = self._collection_rule_storage(kind)
            resource = conn.execute(
                f"SELECT * FROM {resource_table} WHERE id = ?",  # noqa: S608
                (int(resource_db_id),),
            ).fetchone()
            if not resource:
                raise ValueError("resource_not_found")
            if kind != COLLECTION_KIND_COMIC and book_collection_kind(resource["resource_type"]) != kind:
                raise ValueError("resource_kind_mismatch")
            conn.execute(
                f"DELETE FROM {exclusion_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                (int(collection_id), int(resource_db_id)),
            )
            if bool(collection.get("rule_enabled")):
                try:
                    rule = validate_collection_rule(
                        json.loads(str(collection.get("rule_json") or "{}")),
                        enabled=True,
                        kind=kind,
                    )
                except (json.JSONDecodeError, ValueError):
                    rule = None
                if rule and (
                    (collection.get("archive_preset") == ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR
                     and str(resource["author"] or "").strip().casefold() == str(collection.get("archive_key") or ""))
                    or matches_collection_rule(dict(resource), rule, kind=kind)
                ):
                    conn.execute(
                        f"INSERT INTO {link_table} "  # noqa: S608
                        f"(collection_id, {resource_column}, added_at, manual_source, rule_source) "
                        "VALUES (?, ?, ?, 0, 1) "
                        f"ON CONFLICT(collection_id, {resource_column}) DO UPDATE SET rule_source = 1",
                        (int(collection_id), int(resource_db_id), now_utc_iso()),
                    )
                    restored = True
        return {"ok": True, "memberRestored": restored, "collectionId": int(collection_id), "resourceId": int(resource_db_id)}

    def apply_collection_membership_changes(
        self,
        *,
        resource_db_id: int,
        kind: str,
        add_collection_ids: list[int] | tuple[int, ...] = (),
        remove_collection_ids: list[int] | tuple[int, ...] = (),
        create_name: str = "",
    ) -> dict[str, Any]:
        """Atomically update one resource's typed collection memberships."""
        kind_value = str(kind or "").strip().lower()
        if kind_value not in COLLECTION_KINDS:
            raise ValueError("invalid_kind")

        def normalized_ids(values: list[int] | tuple[int, ...]) -> set[int]:
            try:
                result = {int(value) for value in values}
            except (TypeError, ValueError) as exc:
                raise ValueError("invalid_collection") from exc
            if any(value <= 0 for value in result):
                raise ValueError("invalid_collection")
            return result

        add_ids = normalized_ids(add_collection_ids)
        remove_ids = normalized_ids(remove_collection_ids)
        if add_ids & remove_ids:
            raise ValueError("conflicting_changes")

        clean_name = str(create_name or "").strip()
        self._init_collections_tables()
        with self._connection() as conn:
            if kind_value == COLLECTION_KIND_COMIC:
                resource_row = conn.execute(
                    "SELECT id FROM comics WHERE id = ?",
                    (int(resource_db_id),),
                ).fetchone()
                link_table = "collection_comics"
                resource_column = "comic_id"
            else:
                resource_row = conn.execute(
                    "SELECT id, resource_type FROM books WHERE id = ?",
                    (int(resource_db_id),),
                ).fetchone()
                if resource_row and book_collection_kind(resource_row["resource_type"]) != kind_value:
                    raise ValueError("resource_kind_mismatch")
                link_table = "collection_books"
                resource_column = "book_id"
            if not resource_row:
                raise ValueError("resource_not_found")

            collection_rows = conn.execute(
                "SELECT id, name, rule_enabled FROM collections WHERE kind = ? ORDER BY id ASC",
                (kind_value,),
            ).fetchall()
            collection_by_id = {int(row["id"]): row for row in collection_rows}
            requested_ids = add_ids | remove_ids
            if not requested_ids.issubset(collection_by_id):
                raise ValueError("invalid_collection")

            created_collection = None
            if clean_name:
                existing = next(
                    (
                        row
                        for row in collection_rows
                        if str(row["name"] or "").strip().casefold() == clean_name.casefold()
                    ),
                    None,
                )
                if existing is None:
                    cur = conn.execute(
                        "INSERT INTO collections (name, description, kind, created_at) VALUES (?, '', ?, ?)",
                        (clean_name, kind_value, now_utc_iso()),
                    )
                    created_id = int(cur.lastrowid)
                    created_collection = {"id": created_id, "name": clean_name}
                else:
                    created_id = int(existing["id"])
                    created_collection = {"id": created_id, "name": str(existing["name"] or "")}
                add_ids.add(created_id)

            for collection_id in sorted(remove_ids):
                existing_link = conn.execute(
                    f"SELECT rule_source FROM {link_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, int(resource_db_id)),
                ).fetchone()
                conn.execute(
                    f"DELETE FROM {link_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, int(resource_db_id)),
                )
                collection_row = collection_by_id[collection_id]
                if existing_link and int(existing_link["rule_source"] or 0) and int(collection_row["rule_enabled"] or 0):
                    exclusion_table = (
                        "collection_rule_comic_exclusions"
                        if kind_value == COLLECTION_KIND_COMIC
                        else "collection_rule_book_exclusions"
                    )
                    conn.execute(
                        f"INSERT OR REPLACE INTO {exclusion_table}(collection_id, {resource_column}, excluded_at) VALUES (?, ?, ?)",  # noqa: S608
                        (collection_id, int(resource_db_id), now_utc_iso()),
                    )
            for collection_id in sorted(add_ids):
                conn.execute(
                    f"INSERT OR IGNORE INTO {link_table} "  # noqa: S608
                    f"(collection_id, {resource_column}, added_at, manual_source, rule_source) VALUES (?, ?, ?, 1, 0)",
                    (collection_id, int(resource_db_id), now_utc_iso()),
                )
                conn.execute(
                    f"UPDATE {link_table} SET manual_source = 1 WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, int(resource_db_id)),
                )
                exclusion_table = (
                    "collection_rule_comic_exclusions"
                    if kind_value == COLLECTION_KIND_COMIC
                    else "collection_rule_book_exclusions"
                )
                conn.execute(
                    f"DELETE FROM {exclusion_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                    (collection_id, int(resource_db_id)),
                )

            member_rows = conn.execute(
                f"SELECT link.collection_id FROM {link_table} AS link "  # noqa: S608
                "INNER JOIN collections AS collection ON collection.id = link.collection_id "
                f"WHERE link.{resource_column} = ? AND collection.kind = ? ORDER BY link.collection_id ASC",  # noqa: S608
                (int(resource_db_id), kind_value),
            ).fetchall()
            return {
                "created_collection": created_collection,
                "member_ids": [int(row["collection_id"]) for row in member_rows],
            }

    def apply_batch_quick_add(
        self,
        *,
        resources: list[dict[str, Any]],
        collections: dict[str, dict[str, Any]] | None = None,
        tags: list[str] | tuple[str, ...] = (),
    ) -> dict[str, Any]:
        """Atomically add mixed resources to typed collections and tags."""
        page_kinds = {
            "library": COLLECTION_KIND_BOOK,
            "text_novel": COLLECTION_KIND_TEXT_NOVEL,
            "comic": COLLECTION_KIND_COMIC,
        }
        if not isinstance(resources, list) or not resources:
            raise ValueError("invalid_payload")

        normalized_resources: list[tuple[str, str, str]] = []
        seen_resources: set[tuple[str, str]] = set()
        for resource in resources:
            if not isinstance(resource, dict):
                raise ValueError("invalid_payload")
            source_page = str(resource.get("source_page") or "").strip()
            resource_id = str(resource.get("resource_id") or "").strip()
            if source_page not in page_kinds or not resource_id:
                raise ValueError("invalid_payload")
            key = (source_page, resource_id)
            if key in seen_resources:
                continue
            seen_resources.add(key)
            normalized_resources.append((source_page, resource_id, page_kinds[source_page]))

        raw_collections = collections or {}
        if not isinstance(raw_collections, dict) or any(kind not in COLLECTION_KINDS for kind in raw_collections):
            raise ValueError("invalid_payload")

        normalized_collections: dict[str, dict[str, Any]] = {}
        for kind in COLLECTION_KINDS:
            config = raw_collections.get(kind, {})
            if not isinstance(config, dict):
                raise ValueError("invalid_payload")
            raw_ids = config.get("add_ids", [])
            raw_names = config.get("create_names", [])
            if not isinstance(raw_ids, (list, tuple)) or not isinstance(raw_names, (list, tuple)):
                raise ValueError("invalid_payload")
            try:
                add_ids = {int(value) for value in raw_ids}
            except (TypeError, ValueError) as exc:
                raise ValueError("invalid_collection") from exc
            if any(isinstance(value, bool) for value in raw_ids) or any(value <= 0 for value in add_ids):
                raise ValueError("invalid_collection")
            create_names: list[str] = []
            seen_name_keys: set[str] = set()
            for value in raw_names:
                if not isinstance(value, str):
                    raise ValueError("invalid_payload")
                clean_name = value.strip()
                if not clean_name:
                    continue
                name_key = clean_name.casefold()
                if name_key in seen_name_keys:
                    continue
                seen_name_keys.add(name_key)
                create_names.append(clean_name)
            normalized_collections[kind] = {
                "add_ids": add_ids,
                "create_names": create_names,
            }

        normalized_tags: list[str] = []
        seen_tags: set[str] = set()
        if not isinstance(tags, (list, tuple)):
            raise ValueError("invalid_payload")
        for value in tags:
            if not isinstance(value, str):
                raise ValueError("invalid_payload")
            clean_tag = value.strip()
            if not clean_tag or clean_tag in seen_tags:
                continue
            seen_tags.add(clean_tag)
            normalized_tags.append(clean_tag)

        if not normalized_tags and not any(
            config["add_ids"] or config["create_names"]
            for config in normalized_collections.values()
        ):
            raise ValueError("invalid_payload")

        self._init_collections_tables()
        created_collections: dict[str, list[dict[str, Any]]] = {
            kind: [] for kind in COLLECTION_KINDS
        }
        collection_links_added = 0
        tags_added = 0
        resource_tags: list[dict[str, Any]] = []

        with self._connection() as conn:
            resolved_resources: list[dict[str, Any]] = []
            resource_kinds: set[str] = set()
            for source_page, resource_id, kind in normalized_resources:
                if kind == COLLECTION_KIND_COMIC:
                    row = conn.execute(
                        "SELECT id, tags_json FROM comics WHERE resource_id = ?",
                        (resource_id,),
                    ).fetchone()
                    table = "comics"
                else:
                    row = conn.execute(
                        "SELECT id, resource_type, tags_json, import_tags_json, manual_tags_json, "
                        "hidden_tags_json FROM books WHERE resource_id = ?",
                        (resource_id,),
                    ).fetchone()
                    table = "books"
                    if row and book_collection_kind(row["resource_type"]) != kind:
                        raise ValueError("resource_kind_mismatch")
                if not row:
                    raise ValueError("resource_not_found")
                resource_kinds.add(kind)
                resolved_resources.append(
                    {
                        "source_page": source_page,
                        "resource_id": resource_id,
                        "kind": kind,
                        "table": table,
                        "db_id": int(row["id"]),
                        "tags": self._normalized_tag_values(row["tags_json"]),
                        "import_tags": row["import_tags_json"] if kind == COLLECTION_KIND_TEXT_NOVEL else "[]",
                        "manual_tags": row["manual_tags_json"] if kind == COLLECTION_KIND_TEXT_NOVEL else "[]",
                        "hidden_tags": row["hidden_tags_json"] if kind == COLLECTION_KIND_TEXT_NOVEL else "[]",
                    }
                )

            collection_ids_by_kind: dict[str, set[int]] = {}
            for kind, config in normalized_collections.items():
                requested_ids = set(config["add_ids"])
                create_names = list(config["create_names"])
                if (requested_ids or create_names) and kind not in resource_kinds:
                    raise ValueError("resource_kind_mismatch")
                rows = conn.execute(
                    "SELECT id, name FROM collections WHERE kind = ? ORDER BY id ASC",
                    (kind,),
                ).fetchall()
                by_id = {int(row["id"]): row for row in rows}
                if not requested_ids.issubset(by_id):
                    raise ValueError("invalid_collection")
                by_name_key = {
                    str(row["name"] or "").strip().casefold(): int(row["id"])
                    for row in rows
                }
                for clean_name in create_names:
                    name_key = clean_name.casefold()
                    collection_id = by_name_key.get(name_key)
                    if collection_id is None:
                        cursor = conn.execute(
                            "INSERT INTO collections (name, description, kind, created_at) VALUES (?, '', ?, ?)",
                            (clean_name, kind, now_utc_iso()),
                        )
                        collection_id = int(cursor.lastrowid)
                        by_name_key[name_key] = collection_id
                        created_collections[kind].append({"id": collection_id, "name": clean_name})
                    requested_ids.add(collection_id)
                collection_ids_by_kind[kind] = requested_ids

            for resource in resolved_resources:
                kind = str(resource["kind"])
                db_id = int(resource["db_id"])
                if kind == COLLECTION_KIND_COMIC:
                    link_table = "collection_comics"
                    resource_column = "comic_id"
                else:
                    link_table = "collection_books"
                    resource_column = "book_id"
                for collection_id in sorted(collection_ids_by_kind.get(kind, set())):
                    cursor = conn.execute(
                        f"INSERT OR IGNORE INTO {link_table} "  # noqa: S608
                        f"(collection_id, {resource_column}, added_at, manual_source, rule_source) VALUES (?, ?, ?, 1, 0)",
                        (collection_id, db_id, now_utc_iso()),
                    )
                    collection_links_added += max(0, int(cursor.rowcount))
                    conn.execute(
                        f"UPDATE {link_table} SET manual_source = 1 WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                        (collection_id, db_id),
                    )
                    exclusion_table = (
                        "collection_rule_comic_exclusions"
                        if kind == COLLECTION_KIND_COMIC
                        else "collection_rule_book_exclusions"
                    )
                    conn.execute(
                        f"DELETE FROM {exclusion_table} WHERE collection_id = ? AND {resource_column} = ?",  # noqa: S608
                        (collection_id, db_id),
                    )

                final_tags = list(resource["tags"])
                before_count = len(final_tags)
                for tag in normalized_tags:
                    if tag not in final_tags:
                        final_tags.append(tag)
                added_for_resource = len(final_tags) - before_count
                if added_for_resource:
                    if kind == COLLECTION_KIND_TEXT_NOVEL:
                        manual = self._normalized_tag_values(resource["manual_tags"])
                        hidden = self._normalized_tag_values(resource["hidden_tags"])
                        for tag in normalized_tags:
                            if tag not in resource["tags"] and tag not in manual:
                                manual.append(tag)
                            hidden = [value for value in hidden if value != tag]
                        final_tags = self._effective_text_tags(resource["import_tags"], manual, hidden)
                        conn.execute(
                            "UPDATE books SET tags_json = ?, manual_tags_json = ?, hidden_tags_json = ?, "
                            "updated_at = ? WHERE id = ?",
                            (json.dumps(final_tags, ensure_ascii=False), json.dumps(manual, ensure_ascii=False),
                             json.dumps(hidden, ensure_ascii=False), now_utc_iso(), db_id),
                        )
                    else:
                        conn.execute(
                            f"UPDATE {resource['table']} SET tags_json = ?, updated_at = ? WHERE id = ?",  # noqa: S608
                            (json.dumps(final_tags, ensure_ascii=False), now_utc_iso(), db_id),
                        )
                    self._reconcile_resource_collection_rules(conn, kind, db_id)
                    tags_added += added_for_resource
                resource_tags.append(
                    {
                        "source_page": resource["source_page"],
                        "resource_id": resource["resource_id"],
                        "tags": final_tags,
                    }
                )

        return {
            "summary": {
                "resource_count": len(normalized_resources),
                "collection_links_added": collection_links_added,
                "tags_added": tags_added,
            },
            "created_collections": created_collections,
            "resource_tags": resource_tags,
        }

    def get_all_collections(self, kind: str | None = None) -> list[dict]:
        """Return collections ordered by creation time (newest first)."""
        self._init_collections_tables()
        kind_value = normalize_collection_kind(kind) if kind is not None else None
        with self._connection() as conn:
            if kind_value is None:
                rows = conn.execute(
                    "SELECT * FROM collections ORDER BY created_at DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM collections WHERE kind = ? ORDER BY created_at DESC",
                    (kind_value,),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_collection_card_stats(self, kind: str) -> dict[int, dict[str, Any]]:
        """Read member counts and ordered cover candidates for one directory in a single query."""
        kind = normalize_collection_kind(kind)
        with self._connection() as conn:
            if kind == COLLECTION_KIND_COMIC:
                rows = conn.execute("""
                    SELECT cc.collection_id, c.thumbnail_path, c.cover_image_path
                    FROM collection_comics cc JOIN collections col ON col.id = cc.collection_id
                    JOIN comics c ON c.id = cc.comic_id WHERE col.kind = ?
                    ORDER BY cc.collection_id, cc.added_at DESC
                """, (kind,)).fetchall()
            else:
                type_operator = "=" if kind == COLLECTION_KIND_TEXT_NOVEL else "!="
                rows = conn.execute(f"""
                    SELECT cb.collection_id, b.thumbnail_path
                    FROM collection_books cb JOIN collections col ON col.id = cb.collection_id
                    JOIN books b ON b.id = cb.book_id
                    WHERE col.kind = ? AND COALESCE(b.resource_type, '') {type_operator} ?
                    ORDER BY cb.collection_id, cb.added_at DESC, b.title COLLATE NOCASE, b.id
                """, (kind, COLLECTION_KIND_TEXT_NOVEL)).fetchall()  # noqa: S608
        stats: dict[int, dict[str, Any]] = {}
        for row in rows:
            item = stats.setdefault(int(row["collection_id"]), {"count": 0, "covers": []})
            item["count"] += 1
            if row["thumbnail_path"] or (kind == COLLECTION_KIND_COMIC and row["cover_image_path"]):
                item["covers"].append((row["thumbnail_path"], row["cover_image_path"] if kind == COLLECTION_KIND_COMIC else None))
        return stats

    def get_collection(self, collection_id: int) -> dict | None:
        self._init_collections_tables()
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM collections WHERE id = ?",
                (int(collection_id),),
            ).fetchone()
            return dict(row) if row else None

    def get_collection_kind(self, collection_id: int) -> str | None:
        collection = self.get_collection(collection_id)
        if collection is None:
            return None
        return normalize_collection_kind(collection.get("kind"))

    def delete_collection(self, collection_id: int) -> None:
        """Delete a collection (and its member links)."""
        self._init_collections_tables()
        with self._connection() as conn:
            row = conn.execute("SELECT archive_preset FROM collections WHERE id = ?", (int(collection_id),)).fetchone()
            if row and row["archive_preset"] == ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR and self._author_archive_enabled(conn):
                raise ValueError("archive_preset_managed")
            conn.execute(
                "DELETE FROM collection_books WHERE collection_id = ?",
                (collection_id,),
            )
            conn.execute(
                "DELETE FROM collection_comics WHERE collection_id = ?",
                (collection_id,),
            )
            conn.execute(
                "DELETE FROM collections WHERE id = ?",
                (collection_id,),
            )

    def rename_collection(self, collection_id: int, new_name: str) -> None:
        """Rename a collection."""
        self._init_collections_tables()
        with self._connection() as conn:
            row = conn.execute("SELECT archive_preset FROM collections WHERE id = ?", (int(collection_id),)).fetchone()
            if row and row["archive_preset"] == ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR and self._author_archive_enabled(conn):
                raise ValueError("archive_preset_managed")
            conn.execute(
                "UPDATE collections SET name = ?, archive_preset = '', archive_key = '' WHERE id = ?",
                (new_name, collection_id),
            )

    def add_book_to_collection(self, book_id: int, collection_id: int) -> None:
        """Add a book to a collection (idempotent, kind-checked)."""
        self._init_collections_tables()
        kind = self.get_collection_kind(collection_id)
        if kind in {None, COLLECTION_KIND_COMIC}:
            return
        with self._connection() as conn:
            row = conn.execute(
                "SELECT resource_type FROM books WHERE id = ?",
                (int(book_id),),
            ).fetchone()
            if not row:
                return
            if book_collection_kind(row["resource_type"]) != kind:
                return
            conn.execute(
                "INSERT INTO collection_books (collection_id, book_id, added_at, manual_source, rule_source)"
                " VALUES (?, ?, ?, 1, 0)"
                " ON CONFLICT(collection_id, book_id) DO UPDATE SET manual_source = 1",
                (collection_id, book_id, now_utc_iso()),
            )
            conn.execute(
                "DELETE FROM collection_rule_book_exclusions WHERE collection_id = ? AND book_id = ?",
                (int(collection_id), int(book_id)),
            )

    def remove_book_from_collection(self, book_id: int, collection_id: int) -> None:
        """Remove a book from a collection."""
        self._init_collections_tables()
        with self._connection() as conn:
            link = conn.execute(
                "SELECT rule_source FROM collection_books WHERE collection_id = ? AND book_id = ?",
                (int(collection_id), int(book_id)),
            ).fetchone()
            conn.execute(
                "DELETE FROM collection_books WHERE collection_id = ? AND book_id = ?",
                (collection_id, book_id),
            )
            enabled = conn.execute(
                "SELECT rule_enabled FROM collections WHERE id = ?",
                (int(collection_id),),
            ).fetchone()
            if link and int(link["rule_source"] or 0) and enabled and int(enabled["rule_enabled"] or 0):
                conn.execute(
                    "INSERT OR REPLACE INTO collection_rule_book_exclusions(collection_id, book_id, excluded_at) VALUES (?, ?, ?)",
                    (int(collection_id), int(book_id), now_utc_iso()),
                )

    def get_books_in_collection(self, collection_id: int, order_by: str | None = None) -> list[dict]:
        """Return book/novel rows for a collection, filtered by collection kind."""
        self._init_collections_tables()
        kind = self.get_collection_kind(collection_id)
        if kind in {None, COLLECTION_KIND_COMIC}:
            return []
        type_clause = (
            "AND COALESCE(b.resource_type, '') = ?"
            if kind == COLLECTION_KIND_TEXT_NOVEL
            else "AND COALESCE(b.resource_type, '') != ?"
        )
        if kind == COLLECTION_KIND_TEXT_NOVEL and order_by:
            order_clause = self._text_novel_order_clause(order_by, table_alias="b")
        elif kind == COLLECTION_KIND_BOOK and order_by:
            normalized = self._normalize_library_collection_sort_order(order_by)
            if normalized in {"added_asc", "added_desc"}:
                direction = "ASC" if normalized == "added_asc" else "DESC"
                stable_tail = self._library_order_clause("title_asc", table_alias="b")
                order_clause = f"cb.added_at {direction}, {stable_tail}"
            else:
                order_clause = self._library_order_clause(normalized, table_alias="b")
        else:
            stable_tail = self._library_order_clause("title_asc", table_alias="b")
            order_clause = f"cb.added_at DESC, {stable_tail}"
        with self._connection() as conn:
            try:
                rows = conn.execute(
                    f"""SELECT b.*
                       FROM books b
                       INNER JOIN collection_books cb ON b.id = cb.book_id
                       WHERE cb.collection_id = ?
                       {type_clause}
                       ORDER BY {order_clause}""",  # noqa: S608
                    (collection_id, COLLECTION_KIND_TEXT_NOVEL),
                ).fetchall()
                return [dict(r) for r in rows]
            except sqlite3.Error as exc:
                append_scan_log(f"collection_query_failed | collection_id={collection_id} | error={exc}")
                return []

    def get_collection_book_count(self, collection_id: int) -> int:
        """Return number of members in a collection."""
        return self.get_collection_item_count(collection_id)

    def get_collection_item_count(self, collection_id: int) -> int:
        self._init_collections_tables()
        kind = self.get_collection_kind(collection_id)
        if kind is None:
            return 0
        with self._connection() as conn:
            if kind == COLLECTION_KIND_COMIC:
                row = conn.execute(
                    "SELECT COUNT(*) FROM collection_comics WHERE collection_id = ?",
                    (collection_id,),
                ).fetchone()
            elif kind == COLLECTION_KIND_TEXT_NOVEL:
                row = conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM collection_books cb
                    INNER JOIN books b ON b.id = cb.book_id
                    WHERE cb.collection_id = ? AND COALESCE(b.resource_type, '') = ?
                    """,
                    (collection_id, COLLECTION_KIND_TEXT_NOVEL),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM collection_books cb
                    INNER JOIN books b ON b.id = cb.book_id
                    WHERE cb.collection_id = ? AND COALESCE(b.resource_type, '') != ?
                    """,
                    (collection_id, COLLECTION_KIND_TEXT_NOVEL),
                ).fetchone()
            return int(row[0]) if row else 0

    def is_book_in_collection(self, book_id: int, collection_id: int) -> bool:
        """Return True if book is in the collection."""
        self._init_collections_tables()
        with self._connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM collection_books WHERE collection_id = ? AND book_id = ?",
                (collection_id, book_id),
            ).fetchone()
            return row is not None

    def add_comic_to_collection(self, comic_id: int, collection_id: int) -> None:
        self._init_collections_tables()
        if self.get_collection_kind(collection_id) != COLLECTION_KIND_COMIC:
            return
        with self._connection() as conn:
            exists = conn.execute(
                "SELECT 1 FROM comics WHERE id = ?",
                (int(comic_id),),
            ).fetchone()
            if not exists:
                return
            conn.execute(
                "INSERT INTO collection_comics (collection_id, comic_id, added_at, manual_source, rule_source)"
                " VALUES (?, ?, ?, 1, 0)"
                " ON CONFLICT(collection_id, comic_id) DO UPDATE SET manual_source = 1",
                (int(collection_id), int(comic_id), now_utc_iso()),
            )
            conn.execute(
                "DELETE FROM collection_rule_comic_exclusions WHERE collection_id = ? AND comic_id = ?",
                (int(collection_id), int(comic_id)),
            )

    def remove_comic_from_collection(self, comic_id: int, collection_id: int) -> None:
        self._init_collections_tables()
        with self._connection() as conn:
            link = conn.execute(
                "SELECT rule_source FROM collection_comics WHERE collection_id = ? AND comic_id = ?",
                (int(collection_id), int(comic_id)),
            ).fetchone()
            conn.execute(
                "DELETE FROM collection_comics WHERE collection_id = ? AND comic_id = ?",
                (int(collection_id), int(comic_id)),
            )
            enabled = conn.execute(
                "SELECT rule_enabled FROM collections WHERE id = ?",
                (int(collection_id),),
            ).fetchone()
            if link and int(link["rule_source"] or 0) and enabled and int(enabled["rule_enabled"] or 0):
                conn.execute(
                    "INSERT OR REPLACE INTO collection_rule_comic_exclusions(collection_id, comic_id, excluded_at) VALUES (?, ?, ?)",
                    (int(collection_id), int(comic_id), now_utc_iso()),
                )

    def get_comics_in_collection(self, collection_id: int) -> list[dict]:
        self._init_collections_tables()
        if self.get_collection_kind(collection_id) != COLLECTION_KIND_COMIC:
            return []
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT c.*
                FROM comics c
                INNER JOIN collection_comics cc ON c.id = cc.comic_id
                WHERE cc.collection_id = ?
                ORDER BY cc.added_at DESC
                """,
                (int(collection_id),),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_collections_for_comic(self, comic_id: int) -> list[dict]:
        self._init_collections_tables()
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.name, c.description, c.kind, c.created_at, cc.added_at
                FROM collections c
                INNER JOIN collection_comics cc ON cc.collection_id = c.id
                WHERE cc.comic_id = ? AND c.kind = ?
                ORDER BY lower(c.name)
                """,
                (int(comic_id), COLLECTION_KIND_COMIC),
            ).fetchall()
            return [dict(r) for r in rows]

    # -- Favorites ----------------------------------------------------

    def add_to_favorites(self, book_id: int) -> None:
        """Add a book to favorites (idempotent)."""
        import datetime
        self._init_collections_tables()
        with self._connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO favorite_books (book_id, added_at) VALUES (?, ?)",
                (book_id, datetime.datetime.now().isoformat()),
            )

    def remove_from_favorites(self, book_id: int) -> None:
        """Remove a book from favorites."""
        self._init_collections_tables()
        with self._connection() as conn:
            conn.execute(
                "DELETE FROM favorite_books WHERE book_id = ?",
                (book_id,),
            )

    def get_collections_for_book(self, book_id: int) -> list[dict]:
        """Return same-kind collections that contain the given book."""
        self._init_collections_tables()
        with self._connection() as conn:
            row = conn.execute(
                "SELECT resource_type FROM books WHERE id = ?",
                (int(book_id),),
            ).fetchone()
            if not row:
                return []
            kind = book_collection_kind(row["resource_type"])
            try:
                rows = conn.execute(
                    """
                    SELECT c.id, c.name, c.description, c.kind, c.created_at, cb.added_at
                    FROM collections c
                    INNER JOIN collection_books cb ON cb.collection_id = c.id
                    WHERE cb.book_id = ? AND c.kind = ?
                    ORDER BY lower(c.name)
                    """,
                    (int(book_id), kind),
                ).fetchall()
                return [dict(r) for r in rows]
            except sqlite3.Error as exc:
                append_scan_log(f"book_collections_query_failed | book_id={book_id} | error={exc}")
                return []

    def is_favorite(self, book_id: int) -> bool:
        """Return True if book is in favorites."""
        self._init_collections_tables()
        with self._connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM favorite_books WHERE book_id = ?",
                (book_id,),
            ).fetchone()
            return row is not None

    # -- Tags ---------------------------------------------------------

    @staticmethod
    def _normalized_tag_values(raw_tags: Any) -> list[str]:
        if isinstance(raw_tags, str):
            try:
                raw_tags = json.loads(raw_tags or "[]")
            except json.JSONDecodeError:
                raw_tags = []
        if not isinstance(raw_tags, list):
            return []
        values: list[str] = []
        seen: set[str] = set()
        for raw in raw_tags:
            if not isinstance(raw, str):
                continue
            tag = raw.strip()
            if tag and tag not in seen:
                seen.add(tag)
                values.append(tag)
        return values

    @classmethod
    def _effective_text_tags(cls, imported: Any, manual: Any, hidden: Any) -> list[str]:
        hidden_set = set(cls._normalized_tag_values(hidden))
        return [
            tag for tag in cls._normalized_tag_values(
                cls._normalized_tag_values(imported) + cls._normalized_tag_values(manual)
            ) if tag not in hidden_set
        ]

    @staticmethod
    def _is_legacy_field_tag(tag: str) -> bool:
        return bool(_LEGACY_FIELD_TAG_RE.match(str(tag or "").strip()))

    @classmethod
    def _visible_tag_values(cls, raw_tags: Any) -> list[str]:
        return [tag for tag in cls._normalized_tag_values(raw_tags) if not cls._is_legacy_field_tag(tag)]

    @staticmethod
    def _tag_sort_key(tag: str) -> str:
        parts = lazy_pinyin(str(tag), style=Style.NORMAL, errors=lambda chars: list(chars))
        return "".join(parts).casefold()

    @classmethod
    def _tag_group_letter(cls, tag: str) -> str:
        key = cls._tag_sort_key(tag)
        return key[0].upper() if key and "a" <= key[0] <= "z" else "#"

    def _active_tag_records(self, scopes: dict[str, bool] | None = None) -> list[dict[str, Any]]:
        selected = scopes or self.get_tag_manager_scopes()
        records: list[dict[str, Any]] = []
        if selected.get("library"):
            records.extend(
                {**row, "source_page": "library"}
                for row in self.list_books(include_missing=False, exclude_resource_type=COLLECTION_KIND_TEXT_NOVEL)
            )
        if selected.get("text_novel"):
            records.extend(
                {**row, "source_page": "text_novel"}
                for row in self.list_books(
                    include_missing=False,
                    resource_type=COLLECTION_KIND_TEXT_NOVEL,
                    order_by=self.get_text_novel_sort_order_main(),
                )
            )
        if selected.get("comic"):
            records.extend(
                {**row, "source_page": "comic"}
                for row in self.list_comics(
                    include_missing=False,
                    order_by=self.get_comic_sort_order_main(),
                )
            )
        return records

    def get_tag_catalog(self, order: str = "asc") -> dict[str, Any]:
        ignored = set(self.get_ignored_tags())
        counts: dict[str, int] = {}
        for record in self._active_tag_records():
            for tag in self._visible_tag_values(record.get("tags", record.get("tags_json"))):
                if tag in ignored:
                    continue
                counts[tag] = counts.get(tag, 0) + 1

        grouped: dict[str, list[str]] = {}
        for tag in counts:
            grouped.setdefault(self._tag_group_letter(tag), []).append(tag)

        descending = str(order or "").strip().lower() == "desc"
        letters = sorted((letter for letter in grouped if letter != "#"), reverse=descending)
        if "#" in grouped:
            letters.append("#")
        groups = []
        for letter in letters:
            names = sorted(
                grouped[letter],
                key=lambda value: (self._tag_sort_key(value), value.casefold(), value),
                reverse=descending,
            )
            groups.append(
                {
                    "letter": letter,
                    "tagCount": len(names),
                    "items": [{"name": name, "resourceCount": counts[name]} for name in names],
                }
            )
        return {
            "mode": "tag_index",
            "order": "desc" if descending else "asc",
            "tagCount": len(counts),
            "groups": groups,
        }

    def get_resources_by_tag(self, tag: str) -> list[dict[str, Any]]:
        target = str(tag or "").strip()
        if not target:
            return []
        return [
            record
            for record in self._active_tag_records()
            if target in self._normalized_tag_values(record.get("tags", record.get("tags_json")))
        ]

    @staticmethod
    def _resource_tag_target(page: str) -> tuple[str, str] | None:
        if page in {"library", "collections"}:
            return "books", "COALESCE(resource_type, '') != 'text_novel'"
        if page in {"text_novel", "novel_collections"}:
            return "books", "COALESCE(resource_type, '') = 'text_novel'"
        if page in {"comic", "comic_collections"}:
            return "comics", "1 = 1"
        return None

    def _set_resource_tag(self, page: str, resource_id: str, tag: str, present: bool) -> bool:
        target = self._resource_tag_target(str(page or ""))
        normalized_tag = str(tag or "").strip()
        if target is None or not normalized_tag:
            return False
        table, kind_clause = target
        kind = (
            COLLECTION_KIND_TEXT_NOVEL if page in {"text_novel", "novel_collections"}
            else COLLECTION_KIND_COMIC if page in {"comic", "comic_collections"}
            else COLLECTION_KIND_BOOK
        )
        with self._connection() as conn:
            row = conn.execute(
                f"SELECT id, tags_json, import_tags_json, manual_tags_json, hidden_tags_json "  # noqa: S608
                f"FROM {table} WHERE resource_id = ? AND {kind_clause}" if kind == COLLECTION_KIND_TEXT_NOVEL
                else f"SELECT id, tags_json FROM {table} WHERE resource_id = ? AND {kind_clause}",  # noqa: S608
                (str(resource_id),),
            ).fetchone()
            if not row:
                return False
            tags = self._normalized_tag_values(row["tags_json"])
            before = list(tags)
            if (present and normalized_tag in tags) or (not present and normalized_tag not in tags):
                return False
            if kind == COLLECTION_KIND_TEXT_NOVEL:
                manual = self._normalized_tag_values(row["manual_tags_json"])
                hidden = self._normalized_tag_values(row["hidden_tags_json"])
                if present:
                    manual.append(normalized_tag)
                    hidden = [value for value in hidden if value != normalized_tag]
                else:
                    manual = [value for value in manual if value != normalized_tag]
                    hidden.append(normalized_tag)
                tags = self._effective_text_tags(row["import_tags_json"], manual, hidden)
                conn.execute(
                    "UPDATE books SET tags_json = ?, manual_tags_json = ?, hidden_tags_json = ?, updated_at = ? "
                    "WHERE id = ?",
                    (
                        json.dumps(tags, ensure_ascii=False), json.dumps(manual, ensure_ascii=False),
                        json.dumps(hidden, ensure_ascii=False), now_utc_iso(), int(row["id"]),
                    ),
                )
            else:
                tags = before + [normalized_tag] if present else [value for value in before if value != normalized_tag]
                conn.execute(
                    f"UPDATE {table} SET tags_json = ?, updated_at = ? WHERE id = ?",  # noqa: S608
                    (json.dumps(tags, ensure_ascii=False), now_utc_iso(), int(row["id"])),
                )
            self._reconcile_resource_collection_rules(conn, kind, int(row["id"]))
        return True

    def add_resource_tag(self, page: str, resource_id: str, tag: str) -> bool:
        return self._set_resource_tag(page, resource_id, tag, True)

    def remove_resource_tag(self, page: str, resource_id: str, tag: str) -> bool:
        return self._set_resource_tag(page, resource_id, tag, False)

    def get_all_tags(self) -> list[str]:
        """Return all unique active-resource tags across every source."""
        all_scopes = {key: True for key in TAG_MANAGER_SCOPE_KEYS}
        tags_set = {
            tag
            for record in self._active_tag_records(all_scopes)
            for tag in self._visible_tag_values(record.get("tags", record.get("tags_json")))
        }
        return sorted(tags_set, key=lambda value: (self._tag_sort_key(value), value.casefold(), value))

    def add_tag_to_book(self, book_id: int, tag: str) -> None:
        """Add a tag to a book's tag list (idempotent)."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT resource_id, resource_type FROM books WHERE id = ?", (book_id,)
            ).fetchone()
        if row:
            self.add_resource_tag(
                "text_novel" if book_collection_kind(row["resource_type"]) == COLLECTION_KIND_TEXT_NOVEL else "library",
                row["resource_id"], tag,
            )

    def remove_tag_from_book(self, book_id: int, tag: str) -> None:
        """Remove a specific tag from a book."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT resource_id, resource_type FROM books WHERE id = ?", (book_id,)
            ).fetchone()
        if row:
            self.remove_resource_tag(
                "text_novel" if book_collection_kind(row["resource_type"]) == COLLECTION_KIND_TEXT_NOVEL else "library",
                row["resource_id"], tag,
            )

    def get_book_tags(self, book_id: int) -> list[str]:
        """Return the tags for a specific book."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT tags_json FROM books WHERE id = ?", (book_id,)
            ).fetchone()
        if not row:
            return []
        try:
            tags = json.loads(row[0] or "[]")
            return [str(t) for t in tags if t] if isinstance(tags, list) else []
        except Exception:
            return []
