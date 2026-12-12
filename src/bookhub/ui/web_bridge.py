from __future__ import annotations

import json
import os
import random
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote
from uuid import uuid4

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from bookhub.i18n import tr
from bookhub.version import APP_VERSION
from bookhub.library.collection_rules import normalize_collection_rule
from bookhub.library.models import (
    COMIC_MEDIA_KIND_IMAGE_FOLDER,
    COMIC_MEDIA_KIND_VIDEO,
    IMAGE_FOLDER_BOOK_EXTENSION,
    format_media_duration,
)
from bookhub.library.repository import (
    ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR,
    AUTHOR_ARCHIVE_ENABLED_SETTING,
    COLLECTION_KIND_BOOK,
    COLLECTION_KIND_COMIC,
    COLLECTION_KIND_TEXT_NOVEL,
    COMIC_VIDEO_SORT_ORDERS,
    DEFAULT_COMIC_VIDEO_SORT_ORDER,
    normalize_collection_kind,
    now_utc_iso,
)
from bookhub.library.thumbnail_tasks import resolve_comic_open_path
from bookhub.ui.viewmodels.library_viewmodel import LibraryViewModel
from bookhub.ui.web_scheme import to_local_path

PAGE_LIBRARY = "library"
PAGE_TEXT = "text_novel"
PAGE_COLLECTIONS = "collections"
PAGE_NOVEL_COLLECTIONS = "novel_collections"
PAGE_COMIC = "comic"
PAGE_COMIC_COLLECTIONS = "comic_collections"
PAGE_RANDOM_RECOMMENDATIONS = "random_recommendations"
PAGE_TAG_MANAGER = "tag_manager"

COLLECTION_PAGE_KINDS = {
    PAGE_COLLECTIONS: COLLECTION_KIND_BOOK,
    PAGE_NOVEL_COLLECTIONS: COLLECTION_KIND_TEXT_NOVEL,
    PAGE_COMIC_COLLECTIONS: COLLECTION_KIND_COMIC,
}
COLLECTION_KIND_PAGES = {kind: page for page, kind in COLLECTION_PAGE_KINDS.items()}

NAV_ITEMS = [
    (PAGE_LIBRARY, "sidebar.library", "Library"),
    (PAGE_COLLECTIONS, "sidebar.book_collections", "Book Collections"),
    (PAGE_TEXT, "sidebar.text_novel", "Text Novel"),
    (PAGE_NOVEL_COLLECTIONS, "sidebar.novel_collections", "Novel Collections"),
    (PAGE_COMIC, "sidebar.comic", "Comic"),
    (PAGE_COMIC_COLLECTIONS, "sidebar.comic_collections", "Comic Collections"),
    (PAGE_RANDOM_RECOMMENDATIONS, "sidebar.random_recommendations", "Random Recommendations"),
    (PAGE_TAG_MANAGER, "sidebar.tag_manager", "Tag Manager"),
]

COMIC_PAGES = {PAGE_COMIC, PAGE_COMIC_COLLECTIONS}

RESOURCE_PAGE_FAMILIES = (
    (PAGE_LIBRARY, PAGE_COLLECTIONS),
    (PAGE_TEXT, PAGE_NOVEL_COLLECTIONS),
    (PAGE_COMIC, PAGE_COMIC_COLLECTIONS),
)


BOOK_TABLE_PAGES = RESOURCE_PAGE_FAMILIES[0] + RESOURCE_PAGE_FAMILIES[1]


def _video_duration_key(item: Any, *, descending: bool) -> tuple[int, int, str]:
    """Sort key for the video segment's duration orders.

    Videos without a runtime yet (the first-frame job has not finished) always sink to
    the end regardless of direction, so an empty-duration row never leads the grid.
    """
    try:
        duration = int(getattr(item, "duration_ms", 0) or 0)
    except (TypeError, ValueError):
        duration = 0
    missing = 0 if duration > 0 else 1
    return (missing, -duration if descending else duration, str(getattr(item, "title", "") or "").lower())


def _family_pages(page: str) -> tuple[str, ...] | None:
    """Main page plus its collection page; a resource change can only show up inside one family.
    ``None`` for pages outside any family, meaning callers fall back to a full push."""
    for family in RESOURCE_PAGE_FAMILIES:
        if page in family:
            return family
    return None


def _kind_for_page(page: str) -> str:
    if page in COLLECTION_PAGE_KINDS:
        return COLLECTION_PAGE_KINDS[page]
    if page == PAGE_TEXT:
        return COLLECTION_KIND_TEXT_NOVEL
    if page in COMIC_PAGES:
        return COLLECTION_KIND_COMIC
    return COLLECTION_KIND_BOOK


def _web_strings() -> dict[str, str]:
    keys = [
        ("sidebar.title", "Bookshelf"),
        ("sidebar.rename_title", "Rename Bookshelf"),
        ("sidebar.subtitle", "Local Database"),
        ("sidebar.catalog_count", "Collected {books} books, {novels} plain-text novels, {comics} comics"),
        ("sidebar.settings", "Settings"),
        ("sidebar.import_books", "Import Books"),
        ("sidebar.library", "Library"),
        ("sidebar.text_novel", "Text Novel"),
        ("sidebar.book_collections", "Book Collections"),
        ("sidebar.novel_collections", "Novel Collections"),
        ("sidebar.comic", "Comic"),
        ("sidebar.comic_collections", "Comic Collections"),
        ("sidebar.random_recommendations", "Random Recommendations"),
        ("sidebar.tag_manager", "Tag Manager"),
        ("view.grid", "Grid"),
        ("view.list", "List"),
        ("topbar.scan", "Scan"),
        ("topbar.search_placeholder", "Search library..."),
        ("topbar.search_text_placeholder", "Search text novels by title, author, tag, or path..."),
        ("topbar.search_comic_placeholder", "Search comics by title, path, or notes..."),
        ("topbar.search_recommendations_placeholder", "Search is unavailable on recommendations."),
        ("topbar.search_tags_placeholder", "Search is unavailable in tag manager."),
        ("tags.sort.label", "Tag order"),
        ("tags.sort.asc", "A-Z"),
        ("tags.sort.desc", "Z-A"),
        ("tags.loading", "Loading tags..."),
        ("tags.empty", "No tags in the selected resource types."),
        ("tags.highlight.action", "Highlight"),
        ("tags.highlight.active", "Highlighted"),
        ("tags.highlight.presets", "Preset colors"),
        ("tags.highlight.custom", "Custom colors"),
        ("tags.highlight.create", "Create a color…"),
        ("tags.highlight.remove", "Remove highlight"),
        ("tags.highlight.delete_color", "Delete custom color"),
        ("tags.highlight.preview", "Color being created"),
        ("tags.highlight.save_failed", "Could not save the highlight. Please try again."),
        ("tags.ignore.action", "Ignore this tag"),
        ("tags.ignore.save_failed", "Could not update ignored tags. Please try again."),
        ("tags.highlight.color_yellow", "Yellow"),
        ("tags.highlight.color_green", "Green"),
        ("tags.highlight.color_pink", "Pink"),
        ("tags.highlight.color_blue", "Blue"),
        ("tags.highlight.color_purple", "Purple"),
        ("tags.count", "{count} tags"),
        ("tags.scope.title", "Tag Manager Sources"),
        ("tags.scope.library", "Books"),
        ("tags.scope.text_novel", "Text Novels"),
        ("tags.scope.comic", "Comics"),
        ("tags.scope.required", "Keep at least one resource type selected."),
        ("tags.source.library", "Book"),
        ("tags.source.text_novel", "Novel"),
        ("tags.source.comic", "Comic"),
        ("tags.save_failed_title", "Tag update failed"),
        ("tags.save_failed_message", "The tag and collection changes were rolled back."),
        ("recommendations.refresh", "Recommend Again"),
        ("recommendations.books", "Books"),
        ("recommendations.novels", "Novels"),
        ("recommendations.comics", "Comics"),
        ("recommendations.empty_column", "No items available."),
        ("recommendations.loading", "Loading recommendations..."),
        ("detail.empty", "Select an item to see its details."),
        ("detail.author", "Author"),
        ("detail.series", "Series"),
        ("detail.publisher", "Publisher"),
        ("detail.tags", "Tags"),
        ("detail.collections", "Collections"),
        ("detail.file", "File"),
        ("detail.images", "Images"),
        ("detail.preview", "Text Preview"),
        ("detail.open", "Open"),
        ("detail.quick_add", "Quick Add"),
        ("detail.edit_cover", "Edit Cover"),
        ("detail.favorite_add", "Add to Favorites"),
        ("detail.favorite_remove", "Remove from Favorites"),
        ("menu.open_external", "Open External"),
        ("menu.open_cover", "Open Cover"),
        ("menu.quick_add", "Quick Add Tag / Collection"),
        ("menu.edit_cover", "Edit Cover..."),
        ("menu.remove_library", "Remove from Library"),
        ("library.remove.confirm_title", "Remove from Library"),
        ("library.remove.confirm_text", "Remove “{title}” from the library database?\nFiles on disk will not be deleted."),
        ("library.remove.done_title", "Removed"),
        ("library.remove.done_msg", "Item removed from the library database."),
        ("library.remove.failed_title", "Remove failed"),
        ("library.remove.failed_msg", "Record not found."),
        ("menu.favorite_add", "Add to Favorites"),
        ("menu.favorite_remove", "Remove from Favorites"),
        ("menu.comic_fav_add", "Add to Comic Fav"),
        ("menu.comic_fav_remove", "Remove from Comic Fav"),
        ("menu.collection_remove", "Remove from Collection"),
        ("menu.collection_open", "Open"),
        ("menu.collection_rule_edit", "Edit collection rule…"),
        ("menu.collection_rename", "Rename"),
        ("menu.collection_delete", "Delete"),
        ("menu.open_folder", "Open Folder"),
        ("common.cancel", "Cancel"),
        ("common.confirm", "Confirm"),
        ("common.save", "Save"),
        ("common.close", "Close"),
        ("common.new_list", "New List"),
        ("common.back", "Back"),
        ("collections.count", "{count} books"),
        ("collections.novel_count", "{count} novels"),
        ("collections.comic_count", "{count} comics"),
        ("collections.empty", "No collections yet."),
        ("collections.novel_empty", "No novel collections yet."),
        ("collections.comic_empty", "No comic collections yet."),
        ("collections.rename_title", "Rename Collection"),
        ("collections.rename_placeholder", "New name..."),
        ("collections.delete_title", "Delete Collection"),
        ("collections.delete_msg", "Delete this collection? Items will not be removed from the library."),
        ("comic.sort.folder_mtime_desc", "Folder Date: Newest First"),
        ("comic.sort.folder_mtime_asc", "Folder Date: Oldest First"),
        ("comic.sort.folder_name_asc", "Folder Name: A-Z"),
        ("comic.sort.folder_name_desc", "Folder Name: Z-A"),
        ("comic.sort.duration_asc", "Duration: Shortest First"),
        ("comic.sort.duration_desc", "Duration: Longest First"),
        ("comic.sort.label", "Sort"),
        ("text_novel.sort.label", "Sort"),
        ("text_novel.sort.file_mtime_desc", "File Date: Newest First"),
        ("text_novel.sort.file_mtime_asc", "File Date: Oldest First"),
        ("text_novel.sort.title_asc", "Title: A-Z"),
        ("text_novel.sort.title_desc", "Title: Z-A"),
        ("text_novel.sort.author_asc", "Author: A-Z"),
        ("text_novel.sort.author_desc", "Author: Z-A"),
        ("text_novel.sort.tags_asc", "Tags: A-Z"),
        ("text_novel.sort.tags_desc", "Tags: Z-A"),
        ("text_novel.sort.path_asc", "Path: A-Z"),
        ("text_novel.sort.path_desc", "Path: Z-A"),
        ("text_novel.sort.series_asc", "Series: A-Z"),
        ("text_novel.sort.series_desc", "Series: Z-A"),
        ("favorites.sort.label", "Sort"),
        ("favorites.sort.added_desc", "Added Time: Newest First"),
        ("favorites.sort.added_asc", "Added Time: Oldest First"),
        ("comic.pagination.prev", "Prev"),
        ("comic.pagination.next", "Next"),
        ("comic.pagination.status", "Page {current}/{total}"),
        ("page.count", "{count} items"),
        ("topbar.scanning", "Scanning..."),
        ("detail.cover", "Cover"),
        ("detail.title", "Title"),
        ("detail.path", "Path"),
        ("quick_add.tag_placeholder", "Type tag..."),
        ("quick_add.collection_placeholder", "Search collections..."),
        ("quick_add.new_collection_placeholder", "New collection name..."),
        ("quick_add.recent_tags", "Recent tags"),
        ("quick_add.add", "Add"),
        ("quick_add.added", "Added"),
        ("quick_add.confirm", "Confirm add"),
        ("quick_add.create_and_add", "Create and add “{name}”"),
        ("quick_add.save_failed_title", "Collection update failed"),
        ("quick_add.save_failed", "Could not save collection changes. Please try again."),
        ("batch.title", "Batch Quick Add"),
        ("batch.selection_count", "{count} items selected"),
        ("batch.books", "Books"),
        ("batch.novels", "Text Novels"),
        ("batch.comics", "Comics"),
        ("batch.quick_add", "Batch Quick Add"),
        ("batch.clear_selection", "Clear selection"),
        ("batch.tags", "Tags to add"),
        ("batch.tag_placeholder", "Type a tag and press Enter..."),
        ("batch.confirm", "Add to selected items"),
        ("batch.no_targets_title", "Nothing to add"),
        ("batch.no_targets", "Choose at least one collection or tag."),
        ("batch.save_failed_title", "Batch update failed"),
        ("batch.save_failed", "No changes were saved. Please try again."),
        ("batch.saved_title", "Batch update complete"),
        ("batch.saved", "Updated {count} items."),
        ("settings.title", "Settings"),
        ("settings.nav.general", "General"),
        ("settings.nav.paths", "Paths & Scan"),
        ("settings.nav.appearance", "Appearance & Theme"),
        ("settings.nav.shortcuts", "Shortcuts"),
        ("settings.nav.tasks", "Scan & Tasks"),
        ("settings.nav.errors", "Error logs"),
        ("settings.nav.collection_rules", "Collection Rules"),
        ("settings.nav.auto_archive", "Auto Archive"),
        ("settings.nav.ignored_tags", "Ignored Tags"),
        ("settings.nav.experimental", "Experimental"),
        ("settings.experimental.title", "Experimental Extensions"),
        ("settings.experimental.description", "These features are still under evaluation and may change between versions. Everything here is off by default, and turning an extension off never deletes data that was already indexed."),
        ("settings.experimental.video_scan", "Recognize videos in comic folders"),
        ("settings.experimental.video_scan_hint", "Treat mp4 / mkv / webm / mov / avi / m4v / wmv / flv files anywhere inside a comic root as comic entries with their own first-frame cover. A comic scan is required before new videos appear."),
        ("settings.experimental.scan_now", "Scan comics now"),
        ("settings.experimental.freeze_note", "Turned off. Indexed videos stay in the database but are hidden, and comic scans skip video files. Turn it on and scan again to bring them back."),
        ("settings.experimental.coming_soon", "Coming soon"),
        ("settings.experimental.coming_soon_hint", "Planned experimental features. Only listed here to validate the layout."),
        ("settings.experimental.coming.cbz_video", "Videos inside CBZ archives"),
        ("settings.experimental.coming.cbz_video_hint", "Extract video members from CBZ files and play them from a temporary folder. Needs a size and cleanup policy first."),
        ("settings.experimental.coming.subtitles", "Subtitle track extraction"),
        ("settings.experimental.coming.subtitles_hint", "Index embedded subtitle tracks as searchable text so videos can be found by more than their title."),
        ("comic.segment.comic", "Comics"),
        ("comic.segment.video", "Videos"),
        ("comic.segment.comic_count", "Comics {count}"),
        ("comic.segment.video_count", "Videos {count}"),
        ("comic.video.meta", "Video · {duration}"),
        ("comic.video.badge", "VIDEO"),
        ("comic.video.duration", "Duration"),
        ("comic.video.resolution", "Resolution"),
        ("comic.video.play", "Play"),
        ("comic.video.empty", "No videos in this library yet. Enable the experimental video extension and scan a comic root."),
        ("comic.video.thumbnail_pending", "Generating cover…"),
        ("comic.video.frame_failed", "First frame unavailable"),
        ("comic.video.frame_failed_hint", "The bundled decoder could not read a frame from this file. The entry still plays; the card keeps a placeholder cover."),
        ("menu.play_video", "Play Video"),
        ("page.count.with_videos", "{count} items · {videos} videos"),
        ("sidebar.catalog_count_with_videos", "Collected {books} books, {novels} plain-text novels, {comics} comics, {videos} videos"),
        ("settings.ignored_tags.title", "Ignored Tags"),
        ("settings.ignored_tags.description", "These tags stay on each book, but they are hidden from the tag directory. Lists, details, search, and Quick Add still show them."),
        ("settings.ignored_tags.empty", "No ignored tags yet. Right-click a tag in the directory to ignore it."),
        ("settings.ignored_tags.restore", "Stop ignoring"),
        ("archive.open", "Auto Archive"),
        ("archive.manage", "Manage Auto Archive"),
        ("archive.back", "Back to Novel Collections"),
        ("archive.author_badge", "By Author"),
        ("archive.author_title", "Archive by Author"),
        ("archive.help", "Create one novel collection per nonempty author, across all paths. Multiple names in the author field stay together. Existing manual members remain."),
        ("archive.boundary", "Custom-rule or duplicate-name conflicts are skipped. Empty collections and exclusions remain when the preset is turned off."),
        ("archive.managed_hint", "This collection is managed by Auto Archive."),
        ("archive.enable", "Enable this preset"),
        ("archive.disable_mode", "When turning off"),
        ("archive.remove", "Remove automatic members"),
        ("archive.convert", "Convert automatic members to manual"),
        ("archive.preview", "Preview changes"),
        ("archive.preview_title", "Preview"),
        ("archive.summary", "{authors} authors · {create} new · {reuse} reused · {conflict} conflicts · {missing} without author"),
        ("archive.disable_summary", "Keep {collections} collections; {count} automatic members affected. Exclusions remain."),
        ("archive.row_count", "{count} novels"),
        ("archive.no_changes", "No collections to change."),
        ("archive.page", "Page {page} of {pages}"),
        ("archive.confirm_enable", "Enable and archive"),
        ("archive.confirm_disable", "Confirm turn off"),
        ("archive.action.create", "Create"),
        ("archive.action.reuse", "Reuse"),
        ("archive.action.existing", "Update"),
        ("archive.action.remove", "Remove auto"),
        ("archive.action.convert", "Convert"),
        ("archive.conflict.duplicate_name", "Duplicate name; skipped"),
        ("archive.conflict.custom_rule", "Custom rule; skipped"),
        ("archive.saved_title", "Auto Archive updated"),
        ("archive.enabled_message", "Novel authors are now archived automatically."),
        ("archive.disabled_message", "Auto Archive is off."),
        ("archive.error_title", "Auto Archive"),
        ("archive.error.stale_preview", "Library changed. Preview again."),
        ("archive.error.preview_required", "Preview before confirming."),
        ("archive.error.storage_error", "Could not save. No archive changes were applied."),
        ("collection_rules.error.archive_preset_managed", "This collection is managed by Auto Archive. Open the Auto Archive settings."),
        ("collection_rules.edit_title", "Edit collection rule"),
        ("collection_rules.enabled", "Enable rule"),
        ("collection_rules.on", "On"),
        ("collection_rules.off", "Off"),
        ("collection_rules.kind.book", "Books"),
        ("collection_rules.kind.text_novel", "Text Novel"),
        ("collection_rules.kind.comic", "Comic"),
        ("collection_rules.card_badge", "Auto {count}"),
        ("collection_rules.search", "Search collections…"),
        ("collection_rules.search_empty", "No matching collections."),
        ("collection_rules.list_meta", "Auto {auto} · Excluded {excluded}"),
        ("collection_rules.match_mode", "Match"),
        ("collection_rules.match_all", "All conditions"),
        ("collection_rules.match_any", "Any condition"),
        ("collection_rules.conditions", "Conditions"),
        ("collection_rules.add_condition", "Add condition"),
        ("collection_rules.remove_condition", "Remove condition"),
        ("collection_rules.no_conditions", "Add at least one condition to enable this rule."),
        ("collection_rules.operator_label", "Operator"),
        ("collection_rules.field_label", "Match field"),
        ("collection_rules.field.source_name", "Source name"),
        ("collection_rules.field.title", "Title"),
        ("collection_rules.field.author", "Author"),
        ("collection_rules.field.publisher", "Publisher"),
        ("collection_rules.field.language", "Language"),
        ("collection_rules.field.tags", "Tags"),
        ("collection_rules.field.series", "Series"),
        ("collection_rules.field.source_path", "Source path"),
        ("collection_rules.operator.contains", "Contains"),
        ("collection_rules.operator.not_contains", "Does not contain"),
        ("collection_rules.operator.starts_with", "Starts with"),
        ("collection_rules.operator.ends_with", "Ends with"),
        ("collection_rules.operator.equals", "Exactly equals"),
        ("collection_rules.keyword", "Keyword"),
        ("collection_rules.case_sensitive", "Case sensitive"),
        ("collection_rules.exclusions", "Manual exclusions ({count})"),
        ("collection_rules.no_exclusions", "No manual exclusions."),
        ("collection_rules.clear_exclusion", "Restore"),
        ("collection_rules.preview", "Impact preview"),
        ("collection_rules.run_preview", "Preview"),
        ("collection_rules.preview_empty", "Run a preview to review changes before saving."),
        ("collection_rules.comic_preview_empty", "Consider previewing the current configuration before saving."),
        ("collection_rules.comic_preview_stale", "Changes made. Consider previewing before saving."),
        ("collection_rules.preview_stale", "Changes made. Preview again before saving."),
        ("collection_rules.preview_ready", "Preview is ready. You can save this configuration."),
        ("collection_rules.preview.matched", "Matched"),
        ("collection_rules.preview.add", "Add"),
        ("collection_rules.preview.remove", "Remove"),
        ("collection_rules.preview.manual_kept", "Manual kept"),
        ("collection_rules.preview.excluded", "Excluded"),
        ("collection_rules.disable_title", "Turn off collection rule"),
        ("collection_rules.disable_help", "Choose how to handle members previously added by this rule."),
        ("collection_rules.disable_remove", "Remove automatic members"),
        ("collection_rules.disable_convert", "Keep and convert to manual"),
        ("collection_rules.saved", "Collection rule saved."),
        ("collection_rules.error.conditions_required", "At least one non-empty condition is required."),
        ("collection_rules.error.invalid_payload", "The rule request is invalid."),
        ("collection_rules.error.preview_required", "Preview this configuration before saving."),
        ("collection_rules.error.stale_preview", "The preview is outdated. Preview again."),
        ("collection_rules.error.disable_mode_required", "Choose how to handle automatic members."),
        ("collection_rules.error.storage_error", "The rule could not be saved. Try again."),
        ("collection_rules.error.invalid_field", "This field is not available for this collection type."),
        ("settings.collection_rules.scan_summary", "\nCollection Rules - status:{status} collections:{collections} matched:{matched} added:{added} removed:{removed} excluded:{excluded}"),
        ("shortcut.section.search", "Search"),
        ("shortcut.section.navigation", "Navigation"),
        ("shortcut.section.resource", "Current selected resource"),
        ("shortcut.action.focus_search", "Focus current-page search"),
        ("shortcut.action.clear_search", "Clear current-page search"),
        ("shortcut.action.go_library", "Go to Library"),
        ("shortcut.action.go_text_novel", "Go to Text Novel"),
        ("shortcut.action.go_comic", "Go to Comic"),
        ("shortcut.action.exit_collection", "Exit current series or tag"),
        ("shortcut.action.reopen_recent_collection", "Reopen recent series or tag"),
        ("shortcut.action.open_resource", "Open resource"),
        ("shortcut.action.open_folder", "Open containing folder"),
        ("shortcut.action.quick_add", "Quick add tag / collection"),
        ("shortcut.action.edit_cover", "Edit cover"),
        ("shortcut.action.remove_from_collection", "Remove from collection"),
        ("shortcut.action.remove_from_library", "Remove from library"),
        ("shortcut.unassigned", "Not assigned"),
        ("shortcut.capture", "Press a key or mouse side button…"),
        ("shortcut.capture_aria", "Set shortcut for {action}"),
        ("shortcut.clear", "Clear"),
        ("shortcut.scope_hint", "Shortcuts work only while this app is focused. Reserved system, zoom, and accessibility keys cannot be assigned."),
        ("shortcut.capture_hint", "Choose a binding field, then press a key combination or a mouse side button. Press Escape to cancel."),
        ("shortcut.input.mouse_back", "Mouse Back"),
        ("shortcut.input.mouse_forward", "Mouse Forward"),
        ("shortcut.notice.title", "Shortcut"),
        ("shortcut.no_selection", "Select a resource first."),
        ("shortcut.selection_stale", "The selected resource is no longer available."),
        ("shortcut.unavailable", "This action is not available for the current resource."),
        ("shortcut.no_recent_collection", "No series has been opened on this collection page in this session."),
        ("shortcut.not_collection_page", "Open a book, novel, or comic collection page first."),
        ("shortcut.no_collection_to_exit", "You are not inside a series."),
        ("shortcut.already_in_collection", "Already inside a series. Exit first to reopen the recent one."),
        ("shortcut.no_recent_tag", "No tag has been opened in this session."),
        ("shortcut.no_tag_to_exit", "You are not inside a tag."),
        ("shortcut.already_in_tag", "Already inside a tag. Exit first to reopen the recent one."),
        ("shortcut.recent_missing", "The recent series no longer exists."),
        ("shortcut.binding_duplicate", "This input is already assigned to “{action}”."),
        ("shortcut.binding_invalid", "This key cannot be assigned. Try another key or mouse side button."),
        ("settings.language", "Display language"),
        ("settings.font_source", "Font source"),
        ("settings.font_family", "Font family"),
        ("settings.search_font", "Search font size"),
        ("settings.scan_depth", "Scan depth"),
        ("settings.hash", "Fingerprint matching"),
        ("settings.hash.fast", "Fast"),
        ("settings.hash.strict", "Strict"),
        ("settings.hash.quick", "Quick"),
        ("settings.hash.hint", "Fast may miss content changes; use Quick or Strict for important libraries."),
        ("settings.comic_scan_strategy", "Comic scan strategy"),
        ("settings.comic_scan_strategy.snapshot", "Directory snapshot (fast)"),
        ("settings.comic_scan_strategy.full", "Full rescan each time (strict)"),
        ("settings.comic_title_conflict", "Comic title conflict"),
        ("settings.comic_title_conflict.skip_incoming", "Skip incoming"),
        ("settings.comic_title_conflict.keep_both", "Keep both"),
        ("settings.comic_title_conflict.prefer_newer", "Prefer newer"),
        ("settings.text_encoding_preference", "Text encoding preference"),
        ("settings.text_encoding.simplified", "Simplified first"),
        ("settings.text_encoding.traditional", "Traditional first"),
        ("settings.text_encoding.auto", "Auto"),
        ("settings.card_spacing", "Card spacing"),
        ("settings.cover_border_width", "Cover selected border width"),
        ("settings.cover_border_color", "Cover selected border color"),
        ("settings.scan_startup", "Scan on startup"),
        ("settings.auto_scan", "Auto scan on path change"),
        ("settings.text_preview_chars", "Text preview length"),
        ("settings.comic_view_mode", "Comic view mode"),
        ("settings.comic_view_waterfall", "Waterfall"),
        ("settings.comic_view_pagination", "Pagination"),
        ("settings.comic_page_size", "Comic page size"),
        ("settings.viewport_buffer_screens", "Viewport buffer screens"),
        ("settings.grid_columns", "Covers per row"),
        ("settings.grid_columns.auto", "Auto"),
        ("settings.cover_border_color.hint", "Leave empty to follow the skin color"),
        ("settings.zoom", "Page zoom"),
        ("settings.zoom.reset", "Reset to 100%"),
        ("zoom.reset", "Reset"),
        ("settings.recommendation_items_per_category", "Recommendations per category"),
        ("settings.recommendation_columns_per_category", "Columns per category"),
        ("settings.comic.placeholder_copy", "Comic scan: copy first image as placeholder"),
        ("settings.comic.auto_thumb_after_scan", "Auto-complete comic thumbnails after scan"),
        ("settings.comic.thumbnail_workers", "Comic thumbnail workers"),
        ("settings.comic.workers.auto", "Auto"),
        ("settings.font_source.system", "System"),
        ("settings.font_source.project", "Project fonts"),
        ("settings.font_family.default", "(default)"),
        ("settings.night.title", "Night mode"),
        ("settings.night.desc", "Read local time periodically and transition between day and night UI."),
        ("settings.night.auto", "Auto by local time"),
        ("settings.night.mode", "Theme mode"),
        ("settings.night.start", "Night starts"),
        ("settings.night.resume", "Day resumes"),
        ("settings.night.frequency", "Check frequency (minutes)"),
        ("settings.night.transition", "Auto transition duration (minutes)"),
        ("theme.auto", "Auto"),
        ("theme.day", "Day"),
        ("theme.night", "Night"),
        ("settings.ui_skin.title", "UI Style"),
        ("settings.ui_skin.glass", "Glass"),
        ("settings.ui_skin.vaporwave", "Vaporwave"),
        ("settings.ui_skin.instant_hint", "Changes apply immediately without reloading the page."),
        ("settings.ui_skin.load_failed", "The selected UI style could not be loaded."),
        ("toast.ui_skin_load_failed", "UI style unchanged"),
        ("settings.roots.library", "Library roots"),
        ("settings.roots.comic", "Comic roots"),
        ("settings.roots.text", "Text novel roots"),
        ("settings.roots.add", "Add folder"),
        ("settings.roots.rules", "Rules"),
        ("settings.roots.rules_hint", "Open Text Rules editor for this folder"),
        ("settings.roots.delete", "Delete"),
        ("settings.per_root_strategy", "Assign scan strategy per path"),
        ("settings.per_root_strategy.hint", "When enabled, set a scan strategy for each root; when disabled, global strategies apply (saved overrides are kept)."),
        ("settings.roots.scan_strategy", "Scan strategy"),
        ("settings.roots.scan_strategy_hint", "Choose a scan strategy for this directory"),
        ("settings.roots.scan_strategy.title", "Directory scan strategy"),
        ("settings.scan_strategy.inherit", "Inherit global"),
        ("settings.cache.title", "Thumbnail cache folder"),
        ("settings.cache.hint", "Covers are stored here. Default is the project img_preview folder. Changing location can migrate files or only update the index."),
        ("settings.cache.effective", "Current folder"),
        ("settings.cache.default_note", "(using default)"),
        ("settings.cache.change", "Change…"),
        ("settings.cache.reset", "Use default"),
        ("settings.cache.browse_title", "Select thumbnail cache folder"),
        ("settings.cache.confirm_title", "Change cache folder"),
        ("settings.cache.confirm_from", "From:\n{old}"),
        ("settings.cache.confirm_to", "To:\n{new}"),
        ("settings.cache.confirm_structure", "If you move files yourself, keep subfolders: book|comic|text_novel / original|compressed."),
        ("settings.cache.mode.migrate", "Migrate automatically (copy + update index)"),
        ("settings.cache.mode.rewire", "I already moved files (update index only)"),
        ("settings.cache.mode.switch", "Switch only (rebuild thumbnails later)"),
        ("settings.cache.busy", "A cache directory change is already running."),
        ("settings.cache.working_title", "Updating cache folder"),
        ("settings.cache.working_msg", "Please wait…"),
        ("settings.cache.done_title", "Cache folder updated"),
        ("settings.cache.done_migrate", "Copied {copied} files and updated {rewritten} index paths. Old cache folder was kept."),
        ("settings.cache.done_rewire", "Index updated ({rewritten} paths). Keep the same folder structure under the new path."),
        ("settings.cache.done_switch", "Cache folder updated. Rebuild thumbnails if covers are missing."),
        ("settings.cache.failed_title", "Cache folder update failed"),
        ("settings.cache.failed_msg", "Could not change cache folder."),
        ("settings.cache.same_path", "That folder is already in use."),
        ("text.rules.title", "Text Rules"),
        ("text.rules.root", "Path: {path}"),
        ("text.rules.fields", "Fields"),
        ("text.rules.chain", "Rule Chain"),
        ("text.rules.add_rule", "Add Rule"),
        ("text.rules.delete_rule", "Delete Rule"),
        ("text.rules.move_up", "Move up"),
        ("text.rules.move_down", "Move down"),
        ("text.rules.source", "Source"),
        ("text.rules.steps", "Steps"),
        ("text.rules.step.loop_inline", "Loop matches in line"),
        ("text.rules.help.step.loop_inline", "- loop_inline: all regex matches inside each line; use for #tag1#tag2"),
        ("text.rules.add_step", "Add Step"),
        ("text.rules.templates", "Templates"),
        ("text.rules.presets", "My Presets"),
        ("text.rules.preset.save", "Save as preset"),
        ("text.rules.preset.delete", "Delete preset"),
        ("text.rules.preset.name_prompt", "Preset name"),
        ("text.rules.preview", "Preview"),
        ("text.rules.sample", "Sample TXT"),
        ("text.rules.sample.empty", "(no TXT found)"),
        ("text.rules.multi", "Multi-sample"),
        ("text.rules.multi.run", "Run 20"),
        ("text.rules.preview.running", "Running…"),
        ("text.rules.save", "Save"),
        ("text.rules.cancel", "Cancel"),
        ("text.rules.save_failed", "Save failed"),
        ("text.rules.saved_title", "Text Rules saved"),
        ("text.rules.saved_msg", "Rules updated for this folder."),
        ("text.rules.open_failed", "Cannot open Text Rules"),
        ("text.rules.regex.button", "Common Regex"),
        ("text.rules.regex.title", "Common Regex"),
        ("text.rules.regex.copy", "Copy"),
        ("text.rules.help.button", "Usage Guide"),
        ("text.rules.help.title", "Text Rules Guide"),
        ("text.rules.field.title", "Title"),
        ("text.rules.field.author", "Author"),
        ("text.rules.field.series", "Series"),
        ("text.rules.field.tag", "Tag"),
        ("settings.delete_confirm_title", "Confirm Delete"),
        ("settings.delete_confirm_text", "Remove this folder from the library?\n{path}\nBooks under it will be removed from the database (files on disk are not deleted)."),
        ("settings.scan_summary_title", "Last scan summary"),
        ("settings.scan_summary_template", "Last scan: {updated_at}\nScope: {scope} | Added: {added} | Ignored unsupported: {ignored} | Name conflicts: {conflicts}\nRemoved missing: {removed_total} (library/text: {removed_books}, comic: {removed_comics})"),
        ("settings.scan_summary_skipped", "\nLibrary unchanged skipped: {skipped}"),
        ("settings.text.scan_summary", "\nText Novel - scanned:{scanned} added:{added} updated:{updated}"),
        ("settings.comic.scan_perf_summary", "\nComic - added:{added} updated:{updated} placeholders:{copied} thumbs queued:{queued} workers:{workers} downscaled:{downscaled}"),
        ("scan.done_msg_with_skipped", "Imported {count} new items ({skipped} unchanged skipped)."),
        ("scan.busy_title", "Busy"),
        ("scan.busy_scan_msg", "A scan is already running. Please wait."),
        ("scan.busy_thumb_msg", "A thumbnail task is running. Please wait."),
        ("topbar.thumb_busy", "Working..."),
        ("settings.thumb.auto.title", "Comic thumbnails queued"),
        ("settings.thumb.auto.msg", "Comic scan finished. Queued {count} thumbnails for background generation ({workers} workers)."),
        ("settings.tasks.scan_library", "Scan Library"),
        ("settings.tasks.scan_comic", "Scan Comic"),
        ("settings.tasks.scan_text", "Scan Text Novel"),
        ("settings.tasks.cleanup_library", "Cleanup Library Thumbnails"),
        ("settings.tasks.regen_library", "Regenerate Library Thumbnails"),
        ("settings.tasks.cleanup_text", "Clear Text Novel Thumbnails"),
        ("settings.tasks.regen_text", "Regenerate Text Novel Thumbnails"),
        ("settings.tasks.cleanup_comic", "Cleanup Comic Thumbnails"),
        ("settings.tasks.regen_comic", "Regenerate Comic Thumbnails"),
        ("settings.tasks.reload_fonts", "Reload Fonts"),
        ("settings.errors.refresh", "Refresh"),
        ("settings.about.title", "About"),
        ("settings.about.version", "Current version: {version}"),
        ("settings.about.check_update", "Check for updates"),
        ("settings.about.checking", "Checking…"),
        ("settings.about.up_to_date", "Up to date"),
        ("settings.about.up_to_date_msg", "You are running the latest release."),
        ("settings.about.update_available", "Update available"),
        ("settings.about.update_msg", "A new version {latestVersion} is available.\nYou are on {currentVersion}."),
        ("settings.about.go_github", "Go to GitHub"),
        ("settings.about.later", "Later"),
        ("settings.about.error", "Update check failed"),
        ("settings.about.busy_title", "Busy"),
        ("settings.about.busy_msg", "An update check is already running."),
        ("add_tag.title", "Add Tag"),
        ("empty.default", "Nothing here yet."),
    ]
    return {key: tr(key, fallback) for key, fallback in keys}


class UiBridge(QObject):
    resourcesChanged = Signal(str)
    toast = Signal(str)
    scanProgress = Signal(str)
    scanState = Signal(str)
    settingsChanged = Signal(str)
    errorLogsChanged = Signal(str)
    languageChanged = Signal(str)
    textRulesOpen = Signal(str)
    updateCheckResult = Signal(str)
    nativeShortcutInput = Signal(str)
    interactionEvent = Signal(str)

    def __init__(self, repository, allowed_images: set[str], parent=None) -> None:
        super().__init__(parent)
        self._repo = repository
        self._allowed_images = allowed_images
        self._host = None
        self._library_vm = LibraryViewModel()
        self._text_vm = LibraryViewModel()
        self._comic_vm = LibraryViewModel()
        self._comic_collection_vm = LibraryViewModel()
        self._open_collection_by_page: dict[str, int | None] = {
            PAGE_COLLECTIONS: None,
            PAGE_NOVEL_COLLECTIONS: None,
            PAGE_COMIC_COLLECTIONS: None,
        }
        self._collection_rule_previews: dict[int, dict[str, str]] = {}
        self._archive_preview: dict[str, str] | None = None
        self.reload_data()

    def set_host(self, host) -> None:
        self._host = host

    # ---- data loading --------------------------------------------------
    def reload_data(self) -> None:
        self._reload_library_vm()
        self._reload_text_vm()
        self._reload_comic_vms()

    def _reload_library_vm(self) -> None:
        library_order = self._repo.get_library_sort_order_main()
        library = self._repo.list_books(
            include_missing=None,
            exclude_resource_type="text_novel",
            order_by=library_order,
        )
        self._library_records = library
        self._library_vm.set_resources([self._record_to_item(r) for r in library])

    def _reload_text_vm(self) -> None:
        text_order = self._repo.get_text_novel_sort_order_main()
        text = self._repo.list_books(
            include_missing=None,
            resource_type="text_novel",
            order_by=text_order,
        )
        self._text_records = text
        self._text_vm.set_resources([self._record_to_item(r) for r in text])

    def _reload_comic_vms(self) -> None:
        comic_order = self._repo.get_comic_sort_order_main()
        comic_rows = self._repo.list_comics(include_missing=False, order_by=comic_order)
        self._comic_vm.set_resources([self._comic_record_to_item(r) for r in comic_rows])
        self._refresh_comic_collection_vm()

    def _refresh_comic_collection_vm(self) -> None:
        cid = self._open_collection_by_page.get(PAGE_COMIC_COLLECTIONS)
        if not cid:
            self._comic_collection_vm.set_resources([])
            return
        rows = self._repo.get_comics_in_collection(int(cid))
        self._comic_collection_vm.set_resources([self._comic_record_to_item(r) for r in rows])

    def _record_to_item(self, record: dict[str, Any]):
        from bookhub.ui.models.resource import ResourceItem
        return ResourceItem(
            resource_id=record.get("resource_id", ""),
            title=record.get("title") or record.get("file_name") or "",
            author=record.get("author") or "",
            series=record.get("series") or "",
            tags=list(record.get("tags") or []),
            resource_type=record.get("resource_type") or "book",
            path=record.get("path") or "",
            thumbnail_path=record.get("thumbnail_path"),
            publisher=record.get("publisher"),
            language=record.get("language"),
            is_missing=bool(record.get("is_missing")),
            info_text=str(record.get("info_text") or "") or None,
            file_name=record.get("file_name") or "",
            extension=record.get("extension") or "",
            cover_image_path=str(record.get("cover_image_path") or "") or None,
        )

    def _comic_record_to_item(self, record: dict[str, Any]):
        from bookhub.ui.models.resource import ResourceItem

        return ResourceItem(
            resource_id=record.get("resource_id", ""),
            title=record.get("title") or Path(str(record.get("path") or "")).name or "Comic",
            author="",
            tags=self._row_tags(record),
            resource_type="comic_folder",
            path=record.get("path") or "",
            thumbnail_path=record.get("thumbnail_path"),
            is_missing=bool(record.get("is_missing")),
            info_text=str(record.get("info_text") or "") or None,
            cover_image_path=str(record.get("cover_image_path") or "") or None,
            image_count=int(record.get("image_count") or 0),
            media_kind=str(record.get("media_kind") or ""),
            duration_ms=int(record.get("duration_ms") or 0),
            media_width=int(record.get("media_width") or 0),
            media_height=int(record.get("media_height") or 0),
            media_mtime=max(int(record.get("folder_modified_at") or 0), int(record.get("folder_mtime") or 0)),
        )

    def _comic_video_sort_order(self) -> str:
        """Video segment order; falls back when the repository predates the setting."""
        getter = getattr(self._repo, "get_comic_video_sort_order", None)
        if not callable(getter):
            return DEFAULT_COMIC_VIDEO_SORT_ORDER
        try:
            value = str(getter() or "").strip().lower()
        except Exception:  # noqa: BLE001
            return DEFAULT_COMIC_VIDEO_SORT_ORDER
        return value if value in COMIC_VIDEO_SORT_ORDERS else DEFAULT_COMIC_VIDEO_SORT_ORDER

    def _search_vm_for_context(self, context: str) -> tuple[LibraryViewModel, str]:
        if context == PAGE_TEXT:
            return self._text_vm, PAGE_TEXT
        if context == PAGE_COMIC:
            return self._comic_vm, PAGE_COMIC
        if context == PAGE_COMIC_COLLECTIONS:
            return self._comic_collection_vm, PAGE_COMIC_COLLECTIONS
        return self._library_vm, PAGE_LIBRARY

    @staticmethod
    def _sort_video_items(items: list[Any], order: str) -> list[Any]:
        """Video segment ordering; mirrors ``repository._comic_order_clause``."""
        normalized = str(order or "").strip().lower()
        if normalized == "duration_asc":
            return sorted(items, key=lambda i: _video_duration_key(i, descending=False))
        if normalized == "duration_desc":
            return sorted(items, key=lambda i: _video_duration_key(i, descending=True))
        if normalized == "folder_mtime_asc":
            return sorted(items, key=lambda i: (int(getattr(i, "media_mtime", 0) or 0), str(i.title or "").lower()))
        if normalized == "folder_mtime_desc":
            return sorted(
                items,
                key=lambda i: (-int(getattr(i, "media_mtime", 0) or 0), str(i.title or "").lower()),
            )
        if normalized == "folder_name_desc":
            return sorted(items, key=lambda i: str(i.title or "").lower(), reverse=True)
        return sorted(items, key=lambda i: str(i.title or "").lower())

    # ---- cover url -----------------------------------------------------
    def _cover_url(self, *candidates: str | None, require_existing: bool = False) -> str | None:
        """First candidate with an image suffix. Per-item payloads skip the existence check
        (no stat per item on the UI thread); a missing file 404s in the scheme and the
        frontend falls back to ``coverFallback`` / the placeholder."""
        for candidate in candidates:
            local = to_local_path(candidate)
            if not local:
                continue
            path = Path(local)
            if path.suffix.lower() not in {".webp", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff"}:
                continue
            if require_existing and not path.is_file():
                continue
            self._allowed_images.add(os.path.normcase(os.path.normpath(local)))
            return "app://img/x?p=" + quote(local, safe="")
        return None

    def _comic_cover_urls(self, thumbnail_path: str | None, cover_image_path: str | None) -> dict[str, Any]:
        cover = self._cover_url(thumbnail_path, cover_image_path)
        fallback = self._cover_url(cover_image_path)
        return {"cover": cover, "coverFallback": fallback if fallback and fallback != cover else None}

    @staticmethod
    def _row_tags(row: dict[str, Any]) -> list[str]:
        if "tags" in row and isinstance(row["tags"], list):
            return [str(t) for t in row["tags"]]
        raw = row.get("tags_json") or "[]"
        try:
            tags = json.loads(raw)
        except (TypeError, ValueError):
            tags = []
        return [str(t) for t in tags] if isinstance(tags, list) else []

    def _book_payload(self, row: dict[str, Any], *, include_info: bool = False) -> dict[str, Any]:
        tags = self._row_tags(row)
        author = str(row.get("author") or "")
        publisher = str(row.get("publisher") or "")
        meta_parts = [p for p in [author, publisher] if p and p.lower() != "unknown"]
        payload = {
            "id": row.get("resource_id", ""),
            "title": row.get("title") or row.get("file_name") or "",
            "author": author,
            "series": row.get("series") or "",
            "publisher": publisher,
            "language": row.get("language") or "",
            "tags": tags,
            "path": row.get("path") or "",
            "type": row.get("resource_type") or "book",
            "cover": self._cover_url(row.get("thumbnail_path")),
            "coverImage": str(row.get("cover_image_path") or "") or None,
            "meta": " · ".join(meta_parts),
            "fileName": row.get("file_name") or "",
            "extension": row.get("extension") or "",
        }
        if include_info:
            payload["info"] = str(row.get("info_text") or "")
        return payload

    def _comic_payload(self, row: dict[str, Any], *, include_info: bool = False) -> dict[str, Any]:
        count = int(row.get("image_count") or 0)
        media_kind = str(row.get("media_kind") or COMIC_MEDIA_KIND_IMAGE_FOLDER)
        duration_ms = int(row.get("duration_ms") or 0)
        media_width = int(row.get("media_width") or 0)
        media_height = int(row.get("media_height") or 0)
        payload = {
            "id": row.get("resource_id", ""),
            "title": row.get("title") or Path(str(row.get("path") or "")).name or "Comic",
            "author": "",
            "tags": self._row_tags(row),
            "path": row.get("path") or "",
            # TECH-DEBT (bugissue 低-6): `type` doubles as file format (books) and
            # resource class (comics). Keep `mediaKind` authoritative; the frontend
            # guards against this synthetic value leaking into a format badge.
            "type": "comic_folder" if media_kind != COMIC_MEDIA_KIND_VIDEO else "comic_video",
            "mediaKind": media_kind,
            **self._comic_cover_urls(row.get("thumbnail_path"), row.get("cover_image_path")),
            "coverImage": str(row.get("cover_image_path") or ""),
            "meta": self._comic_meta_text(media_kind, count, duration_ms),
            "imageCount": count,
            "durationMs": duration_ms,
            "mediaWidth": media_width,
            "mediaHeight": media_height,
        }
        if include_info:
            payload["info"] = str(row.get("info_text") or "")
        return payload

    def _comic_item_payload(self, item) -> dict[str, Any]:
        count = int(item.image_count or 0)
        media_kind = str(getattr(item, "media_kind", "") or COMIC_MEDIA_KIND_IMAGE_FOLDER)
        duration_ms = int(getattr(item, "duration_ms", 0) or 0)
        media_width = int(getattr(item, "media_width", 0) or 0)
        media_height = int(getattr(item, "media_height", 0) or 0)
        return {
            "id": item.resource_id,
            "title": item.title,
            "author": "",
            "tags": list(item.tags or []),
            "path": item.path or "",
            # TECH-DEBT (bugissue 低-6): see the row-based payload above; `mediaKind`
            # is authoritative and `type` must not be read as a file format here.
            "type": "comic_folder" if media_kind != COMIC_MEDIA_KIND_VIDEO else "comic_video",
            "mediaKind": media_kind,
            **self._comic_cover_urls(item.thumbnail_path, item.cover_image_path),
            "coverImage": str(item.cover_image_path or ""),
            "meta": self._comic_meta_text(media_kind, count, duration_ms),
            "imageCount": count,
            "durationMs": duration_ms,
            "mediaWidth": media_width,
            "mediaHeight": media_height,
        }

    @staticmethod
    def _comic_meta_text(media_kind: str, image_count: int, duration_ms: int) -> str:
        """Video rows show their runtime; folders/CBZ keep the image count."""
        if media_kind == COMIC_MEDIA_KIND_VIDEO:
            return tr("comic.video.meta", "Video · {duration}").format(
                duration=format_media_duration(duration_ms),
            )
        return tr("comic.meta.images", "{count} images").format(count=image_count)

    def _item_payload(self, item) -> dict[str, Any]:
        author = str(item.author or "")
        meta_parts = [p for p in [author] if p and p.lower() != "unknown"]
        return {
            "id": item.resource_id,
            "title": item.title,
            "author": author,
            "series": item.series or "",
            "publisher": item.publisher or "",
            "language": item.language or "",
            "tags": list(item.tags or []),
            "path": item.path or "",
            "type": item.resource_type or "book",
            "cover": self._cover_url(item.thumbnail_path),
            "coverImage": str(item.cover_image_path or "") or None,
            "meta": " · ".join(meta_parts),
            "fileName": item.file_name or "",
            "extension": item.extension or "",
        }

    # ---- page payloads -------------------------------------------------
    def _page_resources(self, page: str) -> dict[str, Any]:
        if page == PAGE_LIBRARY:
            items = self._library_vm.filtered_resources(include_missing=False)
            return {
                "mode": "grid_or_list",
                "sort": self._repo.get_library_sort_order_main(),
                "items": [self._item_payload(i) for i in items],
            }
        if page == PAGE_TEXT:
            items = self._text_vm.filtered_resources(include_missing=False)
            return {
                "mode": "grid_or_list",
                "sort": self._repo.get_text_novel_sort_order_main(),
                "items": [self._item_payload(i) for i in items],
            }
        if page == PAGE_COMIC:
            items = self._comic_vm.filtered_resources(include_missing=False)
            return self._comic_page_payload_from_items(items, favorite=False)
        if page == PAGE_RANDOM_RECOMMENDATIONS:
            return {"mode": "recommendations", "columns": []}
        if page == PAGE_TAG_MANAGER:
            return {"mode": "tag_index", "order": "asc", "tagCount": 0, "groups": []}
        if page in COLLECTION_PAGE_KINDS:
            return self._collections_payload(page)
        return {"mode": "grid_or_list", "items": []}

    def _comic_page_payload(self, rows: list[dict[str, Any]], *, favorite: bool) -> dict[str, Any]:
        return self._comic_page_payload_from_items(
            [self._comic_record_to_item(row) for row in rows],
            favorite=favorite,
        )

    def _comic_page_payload_from_items(self, items, *, favorite: bool, split_videos: bool = True) -> dict[str, Any]:
        """Comic page payload split into manga items and experimental video items.

        Videos share the ``comics`` table (``media_kind='video'``) and the same sort
        preference, so search/sort stay single-sourced; only the rendered segment differs.
        Collection details pass ``split_videos=False`` to keep the historical mixed grid.
        """
        comic_items = [item for item in items if str(getattr(item, "media_kind", "") or "") != COMIC_MEDIA_KIND_VIDEO]
        video_items = [item for item in items if str(getattr(item, "media_kind", "") or "") == COMIC_MEDIA_KIND_VIDEO]
        video_sort = self._comic_video_sort_order()
        video_items = self._sort_video_items(video_items, video_sort)
        payload = {
            "mode": "comic",
            "viewMode": self._repo.get_comic_view_mode(),
            "pageSize": self._repo.get_comic_page_size(),
            "sort": self._repo.get_comic_sort_order_fav() if favorite else self._repo.get_comic_sort_order_main(),
            "videoSort": video_sort,
            "videoCount": len(video_items),
            "comicCount": len(comic_items),
        }
        if split_videos:
            payload["items"] = [self._comic_item_payload(i) for i in comic_items]
            payload["videoItems"] = [self._comic_item_payload(i) for i in video_items]
        else:
            payload["items"] = [self._comic_item_payload(i) for i in items]
            payload["videoItems"] = []
        return payload

    def _collections_payload(self, page: str) -> dict[str, Any]:
        kind = _kind_for_page(page)
        rule_summaries = {
            int(item["id"]): item
            for item in self._repo.get_collection_rule_summaries()
            if str(item.get("kind")) == kind
        }
        cid = self._open_collection_by_page.get(page)
        if cid is not None:
            collection = self._repo.get_collection(int(cid))
            if collection is None or normalize_collection_kind(collection.get("kind")) != kind:
                self._open_collection_by_page[page] = None
            else:
                name = collection.get("name") or ""
                if kind == COLLECTION_KIND_COMIC:
                    self._refresh_comic_collection_vm()
                    items = self._comic_collection_vm.filtered_resources(include_missing=False)
                    # Collection details keep the historical mixed grid (video cards included).
                    payload = self._comic_page_payload_from_items(items, favorite=True, split_videos=False)
                    payload["collectionId"] = int(cid)
                    payload["collectionName"] = name
                    return payload
                if kind == COLLECTION_KIND_TEXT_NOVEL:
                    collection_order = self._repo.get_text_novel_sort_order_fav()
                else:
                    collection_order = self._repo.get_library_sort_order_fav()
                rows = self._repo.get_books_in_collection(int(cid), order_by=collection_order)
                payload: dict[str, Any] = {
                    "mode": "collection_detail",
                    "collectionId": int(cid),
                    "collectionName": name,
                    "items": [self._book_payload(r) for r in rows],
                }
                if kind == COLLECTION_KIND_TEXT_NOVEL:
                    payload["sort"] = self._repo.get_text_novel_sort_order_fav()
                else:
                    payload["sort"] = self._repo.get_library_sort_order_fav()
                return payload
        collections = self._repo.get_all_collections(kind)
        card_stats = self._repo.get_collection_card_stats(kind)
        count_key, count_fb = {
            COLLECTION_KIND_TEXT_NOVEL: ("collections.novel_count", "{count} novels"),
            COLLECTION_KIND_COMIC: ("collections.comic_count", "{count} comics"),
        }.get(kind, ("collections.count", "{count} books"))
        items = []
        for collection in collections:
            item_cid = int(collection.get("id"))
            rule_summary = rule_summaries.get(item_cid, {})
            cover = None
            stats = card_stats.get(item_cid, {"count": 0, "covers": []})
            member_count = int(stats["count"])
            for candidate in stats["covers"]:
                cover = self._cover_url(*candidate, require_existing=True)
                if cover:
                    break
            items.append({
                "id": str(item_cid),
                "collectionId": item_cid,
                "title": collection.get("name") or "",
                "meta": tr(count_key, count_fb).format(count=member_count),
                "cover": cover,
                "type": "collection",
                "kind": kind,
                "ruleEnabled": bool(rule_summary.get("enabled", False)),
                "ruleAutoMemberCount": int(rule_summary.get("autoMemberCount", 0)),
                "ruleExcludedCount": int(rule_summary.get("excludedCount", 0)),
                "archivePreset": str(rule_summary.get("archivePreset") or ""),
                "archiveManaged": bool(rule_summary.get("archiveManaged", False)),
                "tags": [],
                "path": "",
            })
        return {"mode": "collections", "kind": kind, "items": items}

    def _pages_payload(self) -> dict[str, Any]:
        return {page: self._page_resources(page) for page, _, _ in NAV_ITEMS}

    # ---- bootstrap / settings -----------------------------------------
    def _settings_payload(self) -> dict[str, Any]:
        from bookhub.app_paths import default_preview_dir

        repo = self._repo
        return {
            "language": repo.get_language_code(),
            "sidebarTitle": repo.get_sidebar_title(),
            "fontSource": repo.get_font_source(),
            "fontFamily": repo.get_font_family(),
            "projectFonts": getattr(self._host, "project_fonts", lambda: [])() if self._host else [],
            "searchFontSize": repo.get_topbar_search_font_size(),
            "scanDepth": repo.get_scan_depth(),
            "hashStrategy": repo.get_hash_strategy(),
            "perRootScanStrategyEnabled": repo.get_per_root_scan_strategy_enabled(),
            "comicScanStrategy": repo.get_comic_scan_strategy(),
            "comicTitleConflictPolicy": repo.get_comic_title_conflict_policy(),
            "textEncodingPreference": repo.get_text_encoding_preference(),
            "cardSpacing": repo.get_card_spacing(),
            "coverBorderWidth": repo.get_cover_selected_border_width(),
            "coverBorderColor": repo.get_cover_selected_border_color(),
            "scanOnStartup": repo.get_scan_on_startup(),
            "autoScanOnPathChange": repo.get_auto_scan_on_path_change(),
            "textPreviewChars": repo.get_text_preview_chars(),
            "comicViewMode": repo.get_comic_view_mode(),
            "comicPageSize": repo.get_comic_page_size(),
            "viewportBufferScreens": repo.get_viewport_buffer_screens(),
            "gridColumns": repo.get_grid_columns(),
            "textNovelViewMode": repo.get_text_novel_view_mode(),
            "recommendationItemsPerCategory": repo.get_recommendation_items_per_category(),
            "recommendationColumnsPerCategory": repo.get_recommendation_columns_per_category(),
            "tagManagerScopes": repo.get_tag_manager_scopes(),
            "tagHighlights": repo.get_tag_highlights(),
            "ignoredTags": repo.get_ignored_tags(),
            "shortcutBindings": repo.get_shortcut_bindings(),
            "comicPlaceholderCopy": repo.get_comic_placeholder_copy_enabled(),
            "autoGenerateComicThumbs": repo.get_auto_generate_comic_thumbnails_after_scan(),
            "comicThumbnailWorkers": repo.get_comic_thumbnail_workers_raw(),
            # Experimental extensions (default off).
            "comicVideoScanEnabled": repo.get_comic_video_scan_enabled(),
            "libraryRoots": repo.list_roots_with_strategy(),
            "comicRoots": repo.list_comic_roots_with_strategy(),
            "textRoots": repo.list_text_roots_with_rules(),
            "previewCacheDir": repo.get_preview_cache_dir_setting(),
            "previewCacheDirEffective": str(repo.get_preview_dir_effective()),
            "previewCacheDirDefault": str(default_preview_dir()),
            "previewCacheDirIsDefault": not bool(repo.get_preview_cache_dir_setting()),
            "theme": self._theme_payload(),
            "uiSkin": self._ui_skin(),
            "scanReport": repo.read_scan_report(),
            "appVersion": APP_VERSION,
        }

    _VALID_UI_SKINS = frozenset({"glass", "vaporwave"})

    def _ui_skin(self) -> str:
        skin = str(self._repo.get_setting("ui_skin", "glass") or "glass")
        return skin if skin in self._VALID_UI_SKINS else "glass"

    def _theme_payload(self) -> dict[str, Any]:
        repo = self._repo
        return {
            "mode": repo.get_setting("theme_mode", "auto"),
            "autoEnabled": bool(int(repo.get_setting("theme_auto_enabled", 1) or 0)),
            "nightStart": repo.get_setting("theme_night_start", "22:00"),
            "dayResume": repo.get_setting("theme_day_resume", "07:00"),
            "checkFrequency": int(repo.get_setting("theme_check_frequency", 5) or 5),
            "transitionMinutes": int(repo.get_setting("theme_transition_minutes", 3) or 3),
        }

    @Slot(result=str)
    def getBootstrap(self) -> str:
        from bookhub.library.error_logs import read_latest_log_text
        payload = {
            "strings": _web_strings(),
            "language": self._repo.get_language_code(),
            "nav": [{"page": page, "labelKey": key, "label": tr(key, fb)} for page, key, fb in NAV_ITEMS],
            "settings": self._settings_payload(),
            "pages": self._pages_payload(),
            "catalogCounts": self._repo.count_catalog(),
            "errorLogs": read_latest_log_text(),
        }
        return json.dumps(payload, ensure_ascii=False)

    @Slot(result=str)
    def getRandomRecommendations(self) -> str:
        books = [row for row in self._library_records if not bool(row.get("is_missing"))]
        novels = [row for row in self._text_records if not bool(row.get("is_missing"))]
        comics = self._repo.list_comics(include_missing=False)
        item_count = self._repo.get_recommendation_items_per_category()

        def sampled(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return random.sample(rows, k=min(item_count, len(rows)))

        payload = {
            "mode": "recommendations",
            "columns": [
                {
                    "key": "books",
                    "sourcePage": PAGE_LIBRARY,
                    "items": [self._book_payload(row) for row in sampled(books)],
                },
                {
                    "key": "novels",
                    "sourcePage": PAGE_TEXT,
                    "items": [self._book_payload(row) for row in sampled(novels)],
                },
                {
                    "key": "comics",
                    "sourcePage": PAGE_COMIC,
                    "items": [self._comic_payload(row) for row in sampled(comics)],
                },
            ],
        }
        return json.dumps(payload, ensure_ascii=False)

    @Slot(str)
    def setPageBackgroundTheme(self, theme: str) -> None:
        self.setPageBackground(self._ui_skin(), theme)

    @Slot(str, str)
    def setPageBackground(self, skin: str, theme: str) -> None:
        host = getattr(self, "_host", None)
        if host is not None and hasattr(host, "set_web_page_background"):
            host.set_web_page_background(skin, theme)

    @Slot(str, result=str)
    def setSidebarTitle(self, title: str) -> str:
        ok, value = self._repo.set_sidebar_title(title)
        if not ok:
            return json.dumps({"ok": False, "error": value}, ensure_ascii=False)
        self.push_settings()
        return json.dumps({"ok": True, "title": value}, ensure_ascii=False)

    @Slot(str)
    def setUiSkin(self, skin: str) -> None:
        if skin not in self._VALID_UI_SKINS:
            return
        self._repo.set_setting("ui_skin", skin)

    def push_resources(
        self,
        recommendations_invalidated: bool = False,
        tag_catalog_invalidated: bool = False,
        pages: Iterable[str] | None = None,
    ) -> None:
        """Broadcast page payloads. With ``pages`` only those pages are sent and the
        frontend merges them (``partial``); without it every NAV page is replaced."""
        payload: dict[str, Any] = {
            "recommendationsInvalidated": bool(recommendations_invalidated),
            "tagCatalogInvalidated": bool(tag_catalog_invalidated),
            "catalogCounts": self._repo.count_catalog(),
        }
        if pages is None:
            payload["pages"] = self._pages_payload()
        else:
            payload["pages"] = {page: self._page_resources(page) for page in dict.fromkeys(pages)}
            payload["partial"] = True
        self.resourcesChanged.emit(json.dumps(payload, ensure_ascii=False))

    def push_settings(self) -> None:
        self.settingsChanged.emit(json.dumps(self._settings_payload(), ensure_ascii=False))

    def emit_toast(self, title: str, message: str = "", kind: str = "info") -> None:
        self.toast.emit(json.dumps({"title": title, "message": message, "kind": kind}, ensure_ascii=False))

    # ---- navigation / search ------------------------------------------
    @Slot(str, str, result=str)
    def search(self, context: str, query: str) -> str:
        vm, page = self._search_vm_for_context(context)
        vm.set_query(query)
        return json.dumps(self._page_resources(page), ensure_ascii=False)

    @Slot(str, str, result=str)
    def getSuggestions(self, context: str, query: str) -> str:
        vm, _page = self._search_vm_for_context(context)
        return json.dumps(vm.search_suggestions_for_query(query), ensure_ascii=False)

    @Slot(str, int, result=str)
    def openCollection(self, page: str, collection_id: int) -> str:
        target = page if page in COLLECTION_PAGE_KINDS else PAGE_COLLECTIONS
        self._open_collection_by_page[target] = int(collection_id) if collection_id else None
        if target == PAGE_COMIC_COLLECTIONS:
            self._refresh_comic_collection_vm()
        return json.dumps(self._page_resources(target), ensure_ascii=False)

    @Slot(str, result=str)
    def closeCollection(self, page: str) -> str:
        target = page if page in COLLECTION_PAGE_KINDS else PAGE_COLLECTIONS
        self._open_collection_by_page[target] = None
        if target == PAGE_COMIC_COLLECTIONS:
            self._comic_collection_vm.set_query("")
            self._refresh_comic_collection_vm()
        return json.dumps(self._page_resources(target), ensure_ascii=False)

    @Slot(str, str, result=str)
    def setPageSort(self, page: str, order: str) -> str:
        value = str(order or "").strip().lower()
        emit_sort_event = False
        if page == PAGE_LIBRARY:
            self._repo.set_library_sort_order_main(value)
            self._reload_library_vm()
            emit_sort_event = True
        elif page == PAGE_COLLECTIONS:
            self._repo.set_library_sort_order_fav(value)
            emit_sort_event = True
        elif page == PAGE_COMIC:
            self._repo.set_comic_sort_order_main(value)
            self._reload_comic_vms()
        elif page == PAGE_COMIC_COLLECTIONS:
            self._repo.set_comic_sort_order_fav(value)
            self._reload_comic_vms()
        elif page == PAGE_TEXT:
            self._repo.set_text_novel_sort_order_main(value)
            self._reload_text_vm()
            emit_sort_event = True
        elif page == PAGE_NOVEL_COLLECTIONS:
            self._repo.set_text_novel_sort_order_fav(value)
            emit_sort_event = True
        else:
            return json.dumps(self._page_resources(page), ensure_ascii=False)
        if emit_sort_event:
            self._emit_sort_event()
        return json.dumps(self._page_resources(page), ensure_ascii=False)

    @Slot(str, result=str)
    def setComicVideoSort(self, order: str) -> str:
        """Experimental video segment order (independent from the manga segment)."""
        self._repo.set_comic_video_sort_order(order)
        return json.dumps(self._page_resources(PAGE_COMIC), ensure_ascii=False)

    # ---- detail --------------------------------------------------------
    @Slot(str, str, result=str)
    def getDetail(self, page: str, resource_id: str) -> str:
        detail = self._detail_for(page, resource_id)
        return json.dumps(detail or {}, ensure_ascii=False)

    def _detail_for(self, page: str, resource_id: str) -> dict[str, Any] | None:
        if page in COMIC_PAGES:
            row = self._find_comic_row(resource_id)
            if not row:
                return None
            payload = self._comic_payload(row, include_info=True)
            comic_id = self._repo.get_comic_int_id(resource_id)
            payload["comicCollections"] = (
                [{"id": int(c.get("id")), "name": c.get("name")} for c in self._repo.get_collections_for_comic(comic_id)]
                if comic_id is not None
                else []
            )
            return payload
        # books-like
        row = self._find_book_row(resource_id)
        if not row:
            return None
        payload = self._book_payload(row, include_info=True)
        book_id = self._repo.get_book_int_id(resource_id)
        payload["bookCollections"] = (
            [{"id": int(c.get("id")), "name": c.get("name")} for c in self._repo.get_collections_for_book(book_id)]
            if book_id is not None
            else []
        )
        return payload

    def _find_book_row(self, resource_id: str) -> dict[str, Any] | None:
        return self._repo.get_book_row_by_resource_id(resource_id)

    def _find_comic_row(self, resource_id: str) -> dict[str, Any] | None:
        return self._repo.get_comic_row_by_resource_id(resource_id)

    # ---- actions -------------------------------------------------------
    @Slot(str, str)
    def openResource(self, page: str, resource_id: str) -> None:
        detail = self._detail_for(page, resource_id)
        if not detail:
            return
        is_image_folder_book = str(detail.get("extension") or "").lower() == IMAGE_FOLDER_BOOK_EXTENSION
        if page in COMIC_PAGES:
            record = {
                "path": detail.get("path") or "",
                "cover_image_path": detail.get("coverImage") or "",
                "media_kind": detail.get("mediaKind") or "",
            }
            resolved = resolve_comic_open_path(self._repo.preview_dir, record)
            target = str(resolved) if resolved else str(detail.get("path") or "")
        elif is_image_folder_book:
            target = str(detail.get("coverImage") or "")
        else:
            target = str(detail.get("path") or "")
        if is_image_folder_book and (not target.strip() or not Path(target).expanduser().is_file()):
            self.emit_toast(
                tr("open.failed_title", "Cannot open"),
                tr("open.failed_msg", "File or folder not found."),
                "warning",
            )
            return
        if self._external_target_exists(target):
            self._emit_open_external_event(resource_id)
        self._open_external(target)

    def _external_target_exists(self, path: str) -> bool:
        raw_path = str(path or "").strip()
        if not raw_path:
            return False
        return Path(raw_path).expanduser().exists()

    def _emit_open_external_event(self, resource_id: str) -> None:
        self.interactionEvent.emit(json.dumps({
            "event": "open_external",
            "resource_id": str(resource_id),
            "timestamp": now_utc_iso(),
        }, ensure_ascii=False))

    def _emit_open_tag_event(self, tag: str) -> None:
        self.interactionEvent.emit(json.dumps({
            "event": "open_tag",
            "resource_id": str(tag),
            "timestamp": now_utc_iso(),
        }, ensure_ascii=False))

    def _emit_sort_event(self) -> None:
        self.interactionEvent.emit(json.dumps({
            "event": "sort",
            "resource_id": None,
            "timestamp": now_utc_iso(),
        }, ensure_ascii=False))

    def _open_external(self, path: str) -> None:
        file_path = Path(path).expanduser()
        if not str(file_path).strip() or not file_path.exists():
            self.emit_toast(tr("open.failed_title", "Cannot open"), tr("open.failed_msg", "File or folder not found."), "warning")
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(file_path))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(file_path)])
            else:
                subprocess.Popen(["xdg-open", str(file_path)])
        except Exception:
            self.emit_toast(tr("open.failed_title", "Cannot open"), str(file_path), "warning")

    @Slot(str, str, result=bool)
    def toggleFavorite(self, page: str, resource_id: str) -> bool:
        if page in COMIC_PAGES:
            comic_id = self._repo.get_comic_int_id(resource_id)
            if comic_id is None:
                return False
            if self._repo.is_favorite_comic(comic_id):
                self._repo.remove_comic_from_favorites(comic_id)
                now_fav = False
            else:
                self._repo.add_comic_to_favorites(comic_id)
                now_fav = True
            self.push_resources(pages=_family_pages(page))
            return now_fav
        book_id = self._repo.get_book_int_id(resource_id)
        if book_id is None:
            return False
        if self._repo.is_favorite(book_id):
            self._repo.remove_from_favorites(book_id)
            now_fav = False
        else:
            self._repo.add_to_favorites(book_id)
            now_fav = True
        self.push_resources(pages=_family_pages(page))
        return now_fav

    @Slot(result=str)
    def getTags(self) -> str:
        return json.dumps(self._repo.get_all_tags(), ensure_ascii=False)

    @Slot(str, result=str)
    def getTagCatalog(self, order: str) -> str:
        return json.dumps(self._repo.get_tag_catalog(order), ensure_ascii=False)

    @Slot(str, result=str)
    def updateTagHighlight(self, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            payload = None
        try:
            result = self._repo.update_tag_highlight(payload)
        except sqlite3.Error:
            result = {"ok": False, "error": "save_failed"}
        if result.get("ok"):
            self.push_settings()
        return json.dumps(result, ensure_ascii=False)

    @Slot(str, result=str)
    def updateIgnoredTags(self, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            payload = None
        try:
            result = self._repo.update_ignored_tags(payload)
        except sqlite3.Error:
            result = {"ok": False, "error": "save_failed"}
        if result.get("ok"):
            self.push_settings()
        return json.dumps(result, ensure_ascii=False)

    @Slot(str, result=str)
    def getTagResources(self, tag: str) -> str:
        normalized_tag = str(tag or "").strip()
        items: list[dict[str, Any]] = []
        for row in self._repo.get_resources_by_tag(normalized_tag):
            source_page = str(row.get("source_page") or PAGE_LIBRARY)
            payload = self._comic_payload(row) if source_page == PAGE_COMIC else self._book_payload(row)
            payload["sourcePage"] = source_page
            items.append(payload)
        return json.dumps(
            {"mode": "tag_detail", "tag": normalized_tag, "items": items},
            ensure_ascii=False,
        )

    @Slot(str)
    def openTag(self, tag: str) -> None:
        normalized = str(tag or "").strip()
        if not normalized:
            return
        self._emit_open_tag_event(normalized)

    @Slot(str, result=str)
    def setTagManagerScopes(self, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            payload = None
        result = self._repo.set_tag_manager_scopes(payload)
        if result.get("ok"):
            self.push_settings()
        return json.dumps(result, ensure_ascii=False)

    @Slot(str, str, str, result=bool)
    def addResourceTag(self, page: str, resource_id: str, tag: str) -> bool:
        try:
            changed = self._repo.add_resource_tag(page, resource_id, tag)
        except (sqlite3.Error, ValueError):
            self.emit_toast(tr("tags.save_failed_title", "Tag update failed"),
                            tr("tags.save_failed_message", "The tag and collection changes were rolled back."), "warning")
            return False
        if changed:
            self.reload_data()
            self.push_resources(tag_catalog_invalidated=True, pages=_family_pages(page))
        return changed

    @Slot(str, str, str, result=bool)
    def removeResourceTag(self, page: str, resource_id: str, tag: str) -> bool:
        try:
            changed = self._repo.remove_resource_tag(page, resource_id, tag)
        except (sqlite3.Error, ValueError):
            self.emit_toast(tr("tags.save_failed_title", "Tag update failed"),
                            tr("tags.save_failed_message", "The tag and collection changes were rolled back."), "warning")
            return False
        if changed:
            self.reload_data()
            self.push_resources(tag_catalog_invalidated=True, pages=_family_pages(page))
        return changed

    @Slot(str, result=str)
    def getCollections(self, page: str) -> str:
        kind = _kind_for_page(page)
        collections = self._repo.get_all_collections(kind)
        return json.dumps(
            [
                {
                    "id": int(c.get("id")),
                    "name": c.get("name"),
                    "nameKey": str(c.get("name") or "").strip().casefold(),
                }
                for c in collections
            ],
            ensure_ascii=False,
        )

    @staticmethod
    def _collection_rule_request(payload: dict[str, Any]) -> tuple[bool, dict[str, Any], str, int, int]:
        allowed = {"enabled", "rule", "disableMode", "page", "pageSize", "previewToken"}
        if any(key not in allowed for key in payload):
            raise ValueError("invalid_payload")
        enabled = payload.get("enabled")
        rule = payload.get("rule")
        if not isinstance(enabled, bool) or not isinstance(rule, dict):
            raise ValueError("invalid_payload")
        disable_mode = payload.get("disableMode", "")
        if not isinstance(disable_mode, str):
            raise ValueError("invalid_payload")
        try:
            page = int(payload.get("page", 1))
            page_size = int(payload.get("pageSize", 50))
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid_payload") from exc
        if isinstance(payload.get("page"), bool) or isinstance(payload.get("pageSize"), bool):
            raise ValueError("invalid_payload")
        if page < 1 or page_size < 1 or page_size > 100:
            raise ValueError("invalid_payload")
        return enabled, rule, disable_mode.strip().lower(), page, page_size

    @staticmethod
    def _collection_rule_canonical(enabled: bool, rule: dict[str, Any], disable_mode: str) -> str:
        return json.dumps(
            {"enabled": enabled, "rule": normalize_collection_rule(rule), "disableMode": disable_mode},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    @staticmethod
    def _paginate_collection_rule_preview(preview: dict[str, Any], page: int, page_size: int) -> dict[str, Any]:
        result = dict(preview)
        for key in ("matched", "add", "remove", "manualKept", "excluded"):
            items = list(preview.get(key, []))
            start = (page - 1) * page_size
            result[key] = {
                "total": len(items),
                "page": page,
                "pageSize": page_size,
                "items": items[start : start + page_size],
            }
        return result

    @Slot(result=str)
    def getCollectionRules(self) -> str:
        return json.dumps(self._repo.get_collection_rule_summaries(), ensure_ascii=False)

    @Slot(result=str)
    def getArchivePresets(self) -> str:
        return json.dumps({"presets": [{"id": ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR,
            "enabled": bool(self._repo.get_setting(AUTHOR_ARCHIVE_ENABLED_SETTING, False)),
            "kind": COLLECTION_KIND_TEXT_NOVEL}]}, ensure_ascii=False)

    @Slot(str, result=str)
    def previewArchivePreset(self, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json or "{}")
            if not isinstance(payload, dict) or payload.get("id") != ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR or not isinstance(payload.get("enabled"), bool):
                raise ValueError("invalid_payload")
            mode = str(payload.get("disableMode") or "")
            preview = self._repo.preview_archive_preset(
                enabled=payload["enabled"], disable_mode=mode,
                page=max(1, int(payload.get("page", 1))), page_size=max(1, min(100, int(payload.get("pageSize", 20)))))
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return json.dumps({"ok": False, "error": str(exc) if isinstance(exc, ValueError) else "invalid_payload"}, ensure_ascii=False)
        except sqlite3.Error:
            return json.dumps({"ok": False, "error": "storage_error"}, ensure_ascii=False)
        token = uuid4().hex
        self._archive_preview = {"token": token, "fingerprint": preview["fingerprint"],
                                 "enabled": str(payload["enabled"]), "disableMode": mode}
        preview.pop("fingerprint", None)
        return json.dumps({"ok": True, "previewToken": token, "preview": preview}, ensure_ascii=False)

    @Slot(str, result=str)
    def saveArchivePreset(self, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json or "{}")
            state = self._archive_preview
            if not isinstance(payload, dict) or payload.get("id") != ARCHIVE_PRESET_TEXT_NOVEL_AUTHOR or not isinstance(payload.get("enabled"), bool):
                raise ValueError("invalid_payload")
            if not state or not payload.get("previewToken"):
                raise ValueError("preview_required")
            mode = str(payload.get("disableMode") or "")
            if (payload["previewToken"] != state["token"] or str(payload["enabled"]) != state["enabled"]
                    or mode != state["disableMode"]):
                raise ValueError("stale_preview")
            result = self._repo.save_archive_preset(enabled=payload["enabled"], disable_mode=mode,
                                                    fingerprint=state["fingerprint"])
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return json.dumps({"ok": False, "error": str(exc) if isinstance(exc, ValueError) else "invalid_payload"}, ensure_ascii=False)
        except sqlite3.Error:
            return json.dumps({"ok": False, "error": "storage_error"}, ensure_ascii=False)
        self._archive_preview = None
        return json.dumps({"ok": True, "preset": result, "collectionPage": PAGE_NOVEL_COLLECTIONS,
                           "collectionPageData": self._page_resources(PAGE_NOVEL_COLLECTIONS)}, ensure_ascii=False)

    @Slot(int, result=str)
    def getCollectionRule(self, collection_id: int) -> str:
        try:
            detail = self._repo.get_collection_rule(int(collection_id))
        except ValueError as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
        return json.dumps(detail, ensure_ascii=False)

    @Slot(int, str, result=str)
    def previewCollectionRule(self, collection_id: int, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json or "{}")
            if not isinstance(payload, dict):
                raise ValueError("invalid_payload")
            enabled, rule, disable_mode, page, page_size = self._collection_rule_request(payload)
            preview = self._repo.preview_collection_rule(
                int(collection_id),
                enabled=enabled,
                rule=rule,
                disable_mode=disable_mode,
            )
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        except ValueError as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
        token = uuid4().hex
        canonical = self._collection_rule_canonical(enabled, preview["rule"], disable_mode)
        self._collection_rule_previews[int(collection_id)] = {"token": token, "canonical": canonical}
        return json.dumps(
            {
                "ok": True,
                "error": "",
                "previewToken": token,
                "preview": self._paginate_collection_rule_preview(preview, page, page_size),
            },
            ensure_ascii=False,
        )

    @Slot(int, str, result=str)
    def saveCollectionRule(self, collection_id: int, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json or "{}")
            if not isinstance(payload, dict):
                raise ValueError("invalid_payload")
            enabled, rule, disable_mode, page, page_size = self._collection_rule_request(payload)
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        except ValueError as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
        try:
            detail = self._repo.get_collection_rule(int(collection_id))
            if detail["kind"] != COLLECTION_KIND_COMIC:
                token = payload.get("previewToken")
                preview_state = self._collection_rule_previews.get(int(collection_id))
                if not isinstance(token, str) or not token or preview_state is None:
                    return json.dumps({"ok": False, "error": "preview_required"}, ensure_ascii=False)
                canonical = self._collection_rule_canonical(enabled, rule, disable_mode)
                if token != preview_state["token"] or canonical != preview_state["canonical"]:
                    return json.dumps({"ok": False, "error": "stale_preview"}, ensure_ascii=False)
            preview = self._repo.save_collection_rule(
                int(collection_id),
                enabled=enabled,
                rule=rule,
                disable_mode=disable_mode,
            )
        except ValueError as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
        except sqlite3.Error:
            return json.dumps({"ok": False, "error": "storage_error"}, ensure_ascii=False)
        self._collection_rule_previews.pop(int(collection_id), None)
        kind = str(preview["collection"]["kind"])
        collection_page = COLLECTION_KIND_PAGES[kind]
        if kind == COLLECTION_KIND_COMIC:
            self._refresh_comic_collection_vm()
        return json.dumps(
            {
                "ok": True,
                "error": "",
                "preview": self._paginate_collection_rule_preview(preview, page, page_size),
                "rule": self._repo.get_collection_rule(int(collection_id)),
                "collectionPage": collection_page,
                "collectionPageData": self._page_resources(collection_page),
            },
            ensure_ascii=False,
        )

    @Slot(int, str, result=str)
    def clearCollectionRuleExclusion(self, collection_id: int, resource_id: str) -> str:
        try:
            detail = self._repo.get_collection_rule(int(collection_id))
            kind = str(detail["kind"])
            if kind == COLLECTION_KIND_COMIC:
                resource_db_id = self._repo.get_comic_int_id(str(resource_id))
            else:
                resource_db_id = self._repo.get_book_int_id(str(resource_id))
            if resource_db_id is None:
                raise ValueError("resource_not_found")
            result = self._repo.clear_collection_rule_exclusion(int(collection_id), int(resource_db_id))
        except ValueError as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
        except sqlite3.Error:
            return json.dumps({"ok": False, "error": "storage_error"}, ensure_ascii=False)
        self._collection_rule_previews.pop(int(collection_id), None)
        collection_page = COLLECTION_KIND_PAGES[kind]
        if kind == COLLECTION_KIND_COMIC:
            self._refresh_comic_collection_vm()
        return json.dumps(
            {
                "ok": True,
                "error": "",
                **result,
                "rule": self._repo.get_collection_rule(int(collection_id)),
                "collectionPage": collection_page,
                "collectionPageData": self._page_resources(collection_page),
            },
            ensure_ascii=False,
        )

    @Slot(str, result=str)
    def getCollectionNameKey(self, name: str) -> str:
        return str(name or "").strip().casefold()

    @Slot(str, str)
    def addTag(self, resource_id: str, tag: str) -> None:
        book_id = self._repo.get_book_int_id(resource_id)
        if book_id is None or not tag.strip():
            return
        self._repo.add_tag_to_book(book_id, tag.strip())
        self.reload_data()
        self.push_resources(tag_catalog_invalidated=True, pages=BOOK_TABLE_PAGES)

    @Slot(str, str)
    def removeTag(self, resource_id: str, tag: str) -> None:
        book_id = self._repo.get_book_int_id(resource_id)
        if book_id is None:
            return
        self._repo.remove_tag_from_book(book_id, tag)
        self.reload_data()
        self.push_resources(tag_catalog_invalidated=True, pages=BOOK_TABLE_PAGES)

    @Slot(str, str, result=int)
    def createCollection(self, page: str, name: str) -> int:
        if not name.strip():
            return -1
        kind = _kind_for_page(page)
        cid = self._repo.create_collection(name.strip(), kind=kind)
        self.push_resources(pages=[COLLECTION_KIND_PAGES[kind]])
        return int(cid)

    @Slot(str, str, str, result=str)
    def applyCollectionQuickAdd(self, page: str, resource_id: str, payload_json: str) -> str:
        allowed_pages = {PAGE_LIBRARY, PAGE_TEXT, PAGE_COMIC, *COLLECTION_PAGE_KINDS}
        if page not in allowed_pages:
            return json.dumps({"ok": False, "error": "invalid_page"}, ensure_ascii=False)
        try:
            payload = json.loads(payload_json or "{}")
        except (TypeError, json.JSONDecodeError):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        if not isinstance(payload, dict):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        def collection_ids(key: str) -> list[int]:
            values = payload.get(key, [])
            if not isinstance(values, list) or any(
                isinstance(value, bool) or not isinstance(value, int) or value <= 0
                for value in values
            ):
                raise ValueError("invalid_payload")
            return values

        create_name = payload.get("createName", "")
        if not isinstance(create_name, str):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        try:
            add_ids = collection_ids("addIds")
            remove_ids = collection_ids("removeIds")
        except ValueError as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)

        kind = _kind_for_page(page)
        if kind == COLLECTION_KIND_COMIC:
            resource_db_id = self._repo.get_comic_int_id(resource_id)
        else:
            resource_db_id = self._repo.get_book_int_id(resource_id)
        if resource_db_id is None:
            return json.dumps({"ok": False, "error": "resource_not_found"}, ensure_ascii=False)

        try:
            result = self._repo.apply_collection_membership_changes(
                resource_db_id=resource_db_id,
                kind=kind,
                add_collection_ids=add_ids,
                remove_collection_ids=remove_ids,
                create_name=create_name,
            )
        except ValueError as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
        except sqlite3.Error:
            return json.dumps({"ok": False, "error": "storage_error"}, ensure_ascii=False)

        if kind == COLLECTION_KIND_COMIC:
            self._refresh_comic_collection_vm()
        collection_page = COLLECTION_KIND_PAGES[kind]
        response = {
            "ok": True,
            "error": "",
            "createdCollection": result.get("created_collection"),
            "memberIds": result.get("member_ids", []),
            "collectionPage": collection_page,
            "collectionPageData": self._page_resources(collection_page),
            "detail": self._detail_for(page, resource_id) or {},
        }
        return json.dumps(response, ensure_ascii=False)

    @Slot(str, result=str)
    def applyBatchQuickAdd(self, payload_json: str) -> str:
        try:
            payload = json.loads(payload_json or "{}")
        except (TypeError, json.JSONDecodeError):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        if not isinstance(payload, dict):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        if any(key not in {"resources", "collections", "tags"} for key in payload):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)

        raw_resources = payload.get("resources")
        raw_collections = payload.get("collections", {})
        raw_tags = payload.get("tags", [])
        if not isinstance(raw_resources, list) or not isinstance(raw_collections, dict) or not isinstance(raw_tags, list):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)

        resources: list[dict[str, str]] = []
        allowed_source_pages = {PAGE_LIBRARY, PAGE_TEXT, PAGE_COMIC}
        for item in raw_resources:
            if not isinstance(item, dict) or set(item) != {"sourcePage", "resourceId"}:
                return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
            source_page = item.get("sourcePage")
            resource_id = item.get("resourceId")
            if (
                not isinstance(source_page, str)
                or source_page not in allowed_source_pages
                or not isinstance(resource_id, str)
                or not resource_id.strip()
            ):
                return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
            resources.append({"source_page": source_page, "resource_id": resource_id.strip()})

        collections: dict[str, dict[str, Any]] = {}
        valid_kinds = {COLLECTION_KIND_BOOK, COLLECTION_KIND_TEXT_NOVEL, COLLECTION_KIND_COMIC}
        if any(kind not in valid_kinds for kind in raw_collections):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
        for kind, config in raw_collections.items():
            if not isinstance(config, dict) or any(key not in {"addIds", "createNames"} for key in config):
                return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
            add_ids = config.get("addIds", [])
            create_names = config.get("createNames", [])
            if (
                not isinstance(add_ids, list)
                or any(isinstance(value, bool) or not isinstance(value, int) or value <= 0 for value in add_ids)
                or not isinstance(create_names, list)
                or any(not isinstance(value, str) for value in create_names)
            ):
                return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)
            collections[kind] = {"add_ids": add_ids, "create_names": create_names}
        if any(not isinstance(tag, str) for tag in raw_tags):
            return json.dumps({"ok": False, "error": "invalid_payload"}, ensure_ascii=False)

        try:
            result = self._repo.apply_batch_quick_add(
                resources=resources,
                collections=collections,
                tags=raw_tags,
            )
        except ValueError as exc:
            error = str(exc)
            if error not in {
                "invalid_payload",
                "resource_not_found",
                "resource_kind_mismatch",
                "invalid_collection",
            }:
                error = "invalid_payload"
            return json.dumps({"ok": False, "error": error}, ensure_ascii=False)
        except sqlite3.Error:
            return json.dumps({"ok": False, "error": "storage_error"}, ensure_ascii=False)

        self.reload_data()
        affected_source_pages = {item["source_page"] for item in resources}
        affected_kinds = {
            kind
            for kind, config in collections.items()
            if config.get("add_ids") or any(str(name or "").strip() for name in config.get("create_names", []))
        }
        summary = result.get("summary", {})
        response = {
            "ok": True,
            "error": "",
            "summary": {
                "resourceCount": int(summary.get("resource_count", 0)),
                "collectionLinksAdded": int(summary.get("collection_links_added", 0)),
                "tagsAdded": int(summary.get("tags_added", 0)),
            },
            "createdCollections": result.get("created_collections", {}),
            "resourceTags": [
                {
                    "sourcePage": item.get("source_page"),
                    "resourceId": item.get("resource_id"),
                    "tags": item.get("tags", []),
                }
                for item in result.get("resource_tags", [])
            ],
            "sourcePages": {
                page: self._page_resources(page)
                for page in sorted(affected_source_pages)
            },
            "collectionPages": {
                COLLECTION_KIND_PAGES[kind]: self._page_resources(COLLECTION_KIND_PAGES[kind])
                for kind in sorted(affected_kinds)
            },
            "tagCatalogInvalidated": int(summary.get("tags_added", 0)) > 0,
        }
        return json.dumps(response, ensure_ascii=False)

    @Slot(int, str, result=bool)
    def renameCollection(self, collection_id: int, name: str) -> bool:
        if not name.strip():
            return False
        kind = self._repo.get_collection_kind(int(collection_id))
        try:
            self._repo.rename_collection(int(collection_id), name.strip())
        except ValueError:
            return False
        self.push_resources(pages=self._collection_push_pages(kind))
        return True

    @Slot(int, result=bool)
    def deleteCollection(self, collection_id: int) -> bool:
        kind = self._repo.get_collection_kind(int(collection_id))
        try:
            self._repo.delete_collection(int(collection_id))
        except ValueError:
            return False
        for page, open_id in list(self._open_collection_by_page.items()):
            if open_id == int(collection_id):
                self._open_collection_by_page[page] = None
        self._refresh_comic_collection_vm()
        self.push_resources(pages=self._collection_push_pages(kind))
        return True

    @Slot(str)
    def openFolder(self, resource_id: str) -> None:
        row = self._find_book_row(resource_id) or self._find_comic_row(resource_id)
        path = str((row or {}).get("path") or "")
        if not path:
            self.emit_toast(tr("open.failed_title", "Cannot open"), tr("open.failed_msg", "File or folder not found."), "warning")
            return
        folder = Path(path).expanduser()
        if folder.is_file():
            folder = folder.parent
        self._open_external(str(folder))

    @Slot(str)
    def editCover(self, resource_id: str) -> None:
        if self._host is not None and hasattr(self._host, "edit_cover"):
            self._host.edit_cover(resource_id)

    @Slot(str, str, result=bool)
    def removeFromLibrary(self, page: str, resource_id: str) -> bool:
        if self._host is not None and hasattr(self._host, "remove_from_library"):
            return bool(self._host.remove_from_library(page, resource_id))
        return False

    @Slot(str, int, bool)
    def setCollectionMembership(self, resource_id: str, collection_id: int, member: bool) -> None:
        kind = self._repo.get_collection_kind(int(collection_id))
        if kind is None:
            return
        if kind == COLLECTION_KIND_COMIC:
            resource_db_id = self._repo.get_comic_int_id(resource_id)
            if resource_db_id is None:
                return
        else:
            resource_db_id = self._repo.get_book_int_id(resource_id)
            if resource_db_id is None:
                return
        try:
            self._repo.apply_collection_membership_changes(
                resource_db_id=resource_db_id,
                kind=kind,
                add_collection_ids=[int(collection_id)] if member else [],
                remove_collection_ids=[] if member else [int(collection_id)],
            )
        except ValueError:
            return
        self._refresh_comic_collection_vm()

    @Slot(str, int)
    def removeFromCollection(self, resource_id: str, collection_id: int) -> None:
        kind = self._repo.get_collection_kind(int(collection_id))
        if kind == COLLECTION_KIND_COMIC:
            comic_id = self._repo.get_comic_int_id(resource_id)
            if comic_id is None:
                return
            self._repo.remove_comic_from_collection(comic_id, int(collection_id))
        else:
            book_id = self._repo.get_book_int_id(resource_id)
            if book_id is None:
                return
            self._repo.remove_book_from_collection(book_id, int(collection_id))
        self._refresh_comic_collection_vm()
        self.push_resources(pages=self._collection_push_pages(kind))

    @staticmethod
    def _collection_push_pages(kind: str | None) -> list[str] | None:
        """Collection page for a known kind; unknown kind falls back to a full push."""
        page = COLLECTION_KIND_PAGES.get(normalize_collection_kind(kind)) if kind else None
        return [page] if page else None

    # ---- settings ------------------------------------------------------
    @Slot(result=float)
    def getZoomFactor(self) -> float:
        if self._host is not None and hasattr(self._host, "web_zoom_factor"):
            return float(self._host.web_zoom_factor())
        return 1.0

    @Slot()
    def resetZoom(self) -> None:
        if self._host is not None and hasattr(self._host, "reset_web_zoom"):
            self._host.reset_web_zoom()

    @Slot(str, str)
    def setSetting(self, key: str, value: str) -> None:
        if self._host is not None and hasattr(self._host, "apply_setting"):
            self._host.apply_setting(key, value)
        self.push_settings()

    @Slot(str, str, result=str)
    def setShortcutBinding(self, action_id: str, input_token: str) -> str:
        result = self._repo.set_shortcut_binding(action_id, input_token)
        if result.get("ok"):
            self.push_settings()
        return json.dumps(result, ensure_ascii=False)

    @Slot(str)
    def setThemeSettings(self, payload_json: str) -> None:
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            return
        repo = self._repo
        if "mode" in payload:
            repo.set_setting("theme_mode", str(payload["mode"]))
        if "autoEnabled" in payload:
            repo.set_setting("theme_auto_enabled", 1 if payload["autoEnabled"] else 0)
        if "nightStart" in payload:
            repo.set_setting("theme_night_start", str(payload["nightStart"]))
        if "dayResume" in payload:
            repo.set_setting("theme_day_resume", str(payload["dayResume"]))
        if "checkFrequency" in payload:
            repo.set_setting("theme_check_frequency", int(payload["checkFrequency"]))
        if "transitionMinutes" in payload:
            repo.set_setting("theme_transition_minutes", int(payload["transitionMinutes"]))

    # ---- host-delegated (native dialogs / workers) --------------------
    @Slot(str)
    def addRoot(self, kind: str) -> None:
        if self._host is not None:
            self._host.add_root(kind)

    @Slot(str, str)
    def removeRoot(self, kind: str, path: str) -> None:
        if self._host is not None:
            self._host.remove_root(kind, path)

    @Slot(str, str, str)
    def setRootScanStrategy(self, kind: str, path: str, strategy: str) -> None:
        try:
            self._repo.set_root_scan_strategy(kind, path, strategy or None)
        except ValueError as exc:
            self.emit_toast(tr("common.error", "Error"), str(exc), "warning")
            return
        self.push_settings()

    @Slot(result=str)
    def browsePreviewCacheDir(self) -> str:
        if self._host is not None and hasattr(self._host, "browse_preview_cache_dir"):
            return str(self._host.browse_preview_cache_dir() or "")
        return ""

    @Slot(str, str)
    def setPreviewCacheDir(self, path: str, mode: str) -> None:
        if self._host is not None and hasattr(self._host, "apply_preview_cache_dir"):
            self._host.apply_preview_cache_dir(str(path or ""), str(mode or "migrate"))

    @Slot(str)
    def openTextRules(self, root_path: str) -> None:
        payload = self.getTextRules(root_path)
        data = json.loads(payload)
        if data.get("ok"):
            self.textRulesOpen.emit(payload)
        else:
            self.emit_toast(
                tr("text.rules.open_failed", "Cannot open Text Rules"),
                str(data.get("error") or ""),
                "warning",
            )

    @Slot(str, result=str)
    def getTextRules(self, root_path: str) -> str:
        from bookhub.library.text_rules.rule_catalog import describe_step_catalog
        from bookhub.library.text_rules.rule_models import load_rules_from_json, dump_rules_to_json

        root = self._resolve_text_root(root_path)
        if root is None:
            return json.dumps({"ok": False, "error": "Unknown text root"}, ensure_ascii=False)
        raw = self._repo.get_text_root_rules_json(root)
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else raw
            rule_map = load_rules_from_json(parsed)
            rules = dump_rules_to_json(rule_map)
        except Exception as exc:  # noqa: BLE001
            return json.dumps({"ok": False, "error": f"Invalid rules JSON: {exc}"}, ensure_ascii=False)
        catalog = describe_step_catalog()
        samples = self._list_txt_samples(root, limit=40)
        sample_path = samples[0]["path"] if samples else None
        return json.dumps(
            {
                "ok": True,
                "path": root,
                "rules": rules,
                "catalog": catalog,
                "samples": samples,
                "samplePath": sample_path,
                "presets": self._repo.get_text_rule_presets(),
                "previewChars": self._repo.get_text_preview_chars(),
            },
            ensure_ascii=False,
        )

    @Slot(str, str, str, result=str)
    def previewTextRule(self, root_path: str, field_rules_json: str, sample_path: str = "") -> str:
        from bookhub.library.text_rules.rule_models import ImportRule, load_rules_from_json
        from bookhub.library.text_rules.rule_preview import (
            build_preview_context,
            find_first_txt_file,
            preview_rule_chain,
            read_txt_preview_sample,
        )

        root = self._resolve_text_root(root_path)
        if root is None:
            return json.dumps({"ok": False, "error": "Unknown text root"}, ensure_ascii=False)
        try:
            parsed = json.loads(field_rules_json or "[]")
        except (TypeError, ValueError) as exc:
            return json.dumps({"ok": False, "error": f"Invalid rule JSON: {exc}"}, ensure_ascii=False)
        if isinstance(parsed, dict):
            # Accept either a single rule or {field:[rules]} for one field.
            if "source" in parsed:
                rules = [ImportRule.from_dict(parsed)]
            else:
                nested = load_rules_from_json(parsed)
                rules = next(iter(nested.values()), []) if nested else []
        elif isinstance(parsed, list):
            rules = [ImportRule.from_dict(item) for item in parsed]
        else:
            return json.dumps({"ok": False, "error": "Rules must be a list or object"}, ensure_ascii=False)

        chosen = str(sample_path or "").strip()
        if chosen:
            safe = self._safe_sample_under_root(root, chosen)
            if safe is None:
                return json.dumps({"ok": False, "error": "Sample path outside text root"}, ensure_ascii=False)
            file_path = safe
        else:
            file_path = find_first_txt_file(root)
        if not file_path:
            return json.dumps(
                {"ok": True, "success": False, "value": "", "error": "No TXT sample found", "warning": None, "samplePath": None},
                ensure_ascii=False,
            )
        sample = read_txt_preview_sample(
            file_path,
            self._repo.get_text_preview_chars(),
            preference=self._repo.get_text_encoding_preference(),
        )
        if sample is None:
            return json.dumps(
                {"ok": True, "success": False, "value": "", "error": "Cannot read sample", "warning": None, "samplePath": file_path},
                ensure_ascii=False,
            )
        context = build_preview_context(sample.file_path, sample.txt_first_line, sample.txt_head_text)
        result = preview_rule_chain(rules, context)
        return json.dumps(
            {
                "ok": True,
                "success": bool(result.success),
                "value": result.value or "",
                "error": result.error_message,
                "warning": result.warning_message,
                "failedStep": result.failed_step,
                "samplePath": sample.file_path,
                "txtFirstLine": sample.txt_first_line,
                "txtHeadText": sample.txt_head_text,
                "detectedEncoding": sample.detected_encoding,
                "encodingConfidence": round(float(sample.encoding_confidence or 0.0), 3),
                "encodingFallback": bool(sample.encoding_fallback),
            },
            ensure_ascii=False,
        )

    @Slot(str, str, result=str)
    def previewTextRulesMulti(self, root_path: str, field_rules_json: str) -> str:
        samples = []
        root = self._resolve_text_root(root_path)
        if root is None:
            return json.dumps({"ok": False, "error": "Unknown text root", "items": []}, ensure_ascii=False)
        for row in self._list_txt_samples(root, limit=20):
            one = json.loads(self.previewTextRule(root_path, field_rules_json, row["path"]))
            samples.append(
                {
                    "path": row["path"],
                    "name": row["name"],
                    "success": bool(one.get("success")),
                    "value": one.get("value") or "",
                    "error": one.get("error"),
                }
            )
        return json.dumps({"ok": True, "items": samples}, ensure_ascii=False)

    @Slot(str, str, result=str)
    def saveTextRules(self, root_path: str, rules_json: str) -> str:
        from bookhub.library.text_rules.rule_models import dump_rules_to_json, load_rules_from_json

        root = self._resolve_text_root(root_path)
        if root is None:
            return json.dumps({"ok": False, "error": "Unknown text root"}, ensure_ascii=False)
        try:
            parsed = json.loads(rules_json or "{}")
            rule_map = load_rules_from_json(parsed)
            normalized = json.dumps(dump_rules_to_json(rule_map), ensure_ascii=False)
        except Exception as exc:  # noqa: BLE001
            return json.dumps({"ok": False, "error": f"Invalid rules: {exc}"}, ensure_ascii=False)
        self._repo.set_text_root_rules_json(root, normalized)
        self.push_settings()
        scanned = False
        if self._repo.get_auto_scan_on_path_change() and self._host is not None:
            scanned = bool(self._host.start_scan("text"))
        self.emit_toast(
            tr("text.rules.saved_title", "Text Rules saved"),
            tr("text.rules.saved_msg", "Rules updated for this folder."),
            "info",
        )
        return json.dumps({"ok": True, "scanned": scanned, "rules": json.loads(normalized)}, ensure_ascii=False)

    @Slot(result=str)
    def getTextRulePresets(self) -> str:
        return json.dumps({"ok": True, "presets": self._repo.get_text_rule_presets()}, ensure_ascii=False)

    @Slot(str, result=str)
    def setTextRulePresets(self, presets_json: str) -> str:
        try:
            presets = json.loads(presets_json or "[]")
        except (TypeError, ValueError) as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
        if not isinstance(presets, list):
            return json.dumps({"ok": False, "error": "presets must be a list"}, ensure_ascii=False)
        self._repo.set_text_rule_presets(presets)
        return json.dumps({"ok": True, "presets": self._repo.get_text_rule_presets()}, ensure_ascii=False)

    def _resolve_text_root(self, root_path: str) -> str | None:
        target = os.path.normcase(os.path.normpath(str(root_path or "").strip()))
        if not target:
            return None
        for path in self._repo.list_text_roots():
            if os.path.normcase(os.path.normpath(path)) == target:
                return os.path.normpath(path)
        return None

    def _safe_sample_under_root(self, root: str, sample_path: str) -> str | None:
        try:
            root_r = Path(root).resolve()
            cand = Path(sample_path).resolve()
            cand.relative_to(root_r)
        except (OSError, ValueError):
            return None
        if not cand.is_file():
            return None
        return str(cand)

    def _list_txt_samples(self, root: str, limit: int = 40) -> list[dict[str, str]]:
        from bookhub.library.models import TEXT_FILE_EXTENSION

        root_path = Path(root)
        out: list[dict[str, str]] = []
        if not root_path.is_dir():
            return out
        for current_dir, dir_names, file_names in os.walk(root_path):
            dir_names[:] = sorted(dir_names)
            for name in sorted(file_names):
                if Path(name).suffix.lower() != TEXT_FILE_EXTENSION:
                    continue
                full = Path(current_dir) / name
                try:
                    rel = str(full.relative_to(root_path))
                except ValueError:
                    rel = name
                out.append({"path": str(full.resolve(strict=False)), "name": name, "rel": rel})
                if len(out) >= max(1, int(limit)):
                    return out
        return out

    @Slot(str)
    def startScan(self, scope: str) -> None:
        if self._host is not None:
            self._host.start_scan(scope)

    @Slot(str, str)
    def startThumbnailTask(self, kind: str, scope: str) -> None:
        if self._host is not None:
            self._host.start_thumbnail_task(kind, scope)

    @Slot()
    def reloadFonts(self) -> None:
        if self._host is not None:
            self._host.reload_fonts()

    @Slot(result=str)
    def getErrorLogs(self) -> str:
        from bookhub.library.error_logs import read_latest_log_text
        return read_latest_log_text()

    @Slot()
    def checkForUpdates(self) -> None:
        if self._host is not None and hasattr(self._host, "check_for_updates"):
            self._host.check_for_updates()

    @Slot(str)
    def openExternalUrl(self, url: str) -> None:
        target = str(url or "").strip()
        if not target.startswith("https://github.com/"):
            self.emit_toast(tr("settings.about.error", "Update check failed"), tr("open.failed_msg", "File or folder not found."), "warning")
            return
        if not QDesktopServices.openUrl(QUrl(target)):
            self.emit_toast(tr("settings.about.error", "Update check failed"), target, "warning")
