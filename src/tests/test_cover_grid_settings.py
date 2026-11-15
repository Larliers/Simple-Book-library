from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from bookhub.library.repository import LibraryRepository
from bookhub.ui.resources.layout_config import (
    DEFAULT_COVER_SELECTED_BORDER_COLOR,
    DEFAULT_COVER_SELECTED_BORDER_WIDTH,
    normalize_cover_selected_border_color,
    normalize_cover_selected_border_width,
)


class CoverGridSettingsTests(unittest.TestCase):
    def test_book_cover_source_rejects_values_outside_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(root / "library.db", root / "scan_report.json")
            with self.assertRaises(ValueError):
                repo.upsert_book(
                    {
                        "path": str(root / "novel.txt"),
                        "file_name": "novel.txt",
                        "extension": ".txt",
                        "title": "Novel",
                        "resource_type": "text_novel",
                        "tags_json": "[]",
                        "cover_source": "unknown",
                    }
                )

    def test_text_novel_view_mode_defaults_to_grid_and_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )

            self.assertEqual(repo.get_text_novel_view_mode(), "grid")
            repo.set_text_novel_view_mode("list")

            repo_reload = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo_reload.get_text_novel_view_mode(), "list")
            repo_reload.set_text_novel_view_mode("invalid")
            self.assertEqual(repo_reload.get_text_novel_view_mode(), "grid")

    def test_repository_shortcut_binding_defaults_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(
                repo.get_shortcut_bindings(),
                {
                    "exit_collection": "",
                    "reopen_recent_collection": "",
                    "open_resource": "",
                    "open_folder": "",
                    "quick_add": "",
                    "edit_cover": "",
                    "remove_from_collection": "",
                    "remove_from_library": "",
                    "focus_search": "Ctrl+KeyF",
                    "clear_search": "Ctrl+Shift+KeyF",
                    "go_library": "Alt+Digit1",
                    "go_text_novel": "Alt+Digit2",
                    "go_comic": "Alt+Digit3",
                },
            )

            result = repo.set_shortcut_binding("open_resource", "Ctrl+Shift+KeyO")
            self.assertTrue(result["ok"])
            self.assertEqual(result["bindings"]["open_resource"], "Ctrl+Shift+KeyO")

            repo_reload = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo_reload.get_shortcut_bindings()["open_resource"], "Ctrl+Shift+KeyO")

    def test_new_shortcut_defaults_keep_existing_bindings_and_explicit_clears(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(root / "library.db", root / "scan_report.json")
            repo.set_setting("shortcut_bindings", {"open_resource": "Ctrl+KeyF"})
            bindings = repo.get_shortcut_bindings()
            self.assertEqual(bindings["open_resource"], "Ctrl+KeyF")
            self.assertEqual(bindings["focus_search"], "")
            self.assertEqual(bindings["clear_search"], "Ctrl+Shift+KeyF")
            self.assertEqual(
                repo.set_shortcut_binding("focus_search", "Ctrl+KeyF")["conflictAction"],
                "open_resource",
            )

            self.assertTrue(repo.set_shortcut_binding("go_comic", "")["ok"])
            reopened = LibraryRepository(root / "library.db", root / "scan_report.json")
            self.assertEqual(reopened.get_shortcut_bindings()["go_comic"], "")
            self.assertEqual(reopened.get_shortcut_bindings()["go_library"], "Alt+Digit1")

    def test_repository_shortcut_binding_rejects_invalid_and_duplicate_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )

            invalid_action = repo.set_shortcut_binding("delete_collection", "KeyD")
            invalid_binding = repo.set_shortcut_binding("open_resource", "Ctrl+KeyR")
            self.assertEqual(invalid_action["error"], "invalid_action")
            self.assertEqual(invalid_binding["error"], "invalid_binding")
            for token in ("MouseLeft", "MouseRight", "MouseMiddle", "ControlLeft", "Ctrl", "Ctrl+Numpad0"):
                self.assertEqual(
                    repo.set_shortcut_binding("open_resource", token)["error"],
                    "invalid_binding",
                )

            self.assertTrue(repo.set_shortcut_binding("open_resource", "MouseBack")["ok"])
            duplicate = repo.set_shortcut_binding("quick_add", "MouseBack")
            self.assertFalse(duplicate["ok"])
            self.assertEqual(duplicate["error"], "duplicate")
            self.assertEqual(duplicate["conflictAction"], "open_resource")
            self.assertEqual(duplicate["bindings"]["quick_add"], "")

            cleared = repo.set_shortcut_binding("open_resource", "")
            self.assertTrue(cleared["ok"])
            self.assertEqual(cleared["bindings"]["open_resource"], "")

    def test_repository_recommendation_density_defaults_persist_and_normalize(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo.get_recommendation_items_per_category(), 6)
            self.assertEqual(repo.get_recommendation_columns_per_category(), 2)

            for value in (3, 6, 9, 12):
                repo.set_recommendation_items_per_category(value)
                self.assertEqual(repo.get_recommendation_items_per_category(), value)
            for value in (1, 2, 3):
                repo.set_recommendation_columns_per_category(value)
                self.assertEqual(repo.get_recommendation_columns_per_category(), value)

            repo.set_recommendation_items_per_category("invalid")
            repo.set_recommendation_columns_per_category(99)
            self.assertEqual(repo.get_recommendation_items_per_category(), 6)
            self.assertEqual(repo.get_recommendation_columns_per_category(), 2)

            repo.set_recommendation_items_per_category(12)
            repo.set_recommendation_columns_per_category(3)
            repo_reload = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo_reload.get_recommendation_items_per_category(), 12)
            self.assertEqual(repo_reload.get_recommendation_columns_per_category(), 3)

    def test_cover_border_normalizers(self) -> None:
        self.assertEqual(normalize_cover_selected_border_width(None), DEFAULT_COVER_SELECTED_BORDER_WIDTH)
        self.assertEqual(normalize_cover_selected_border_width(-1), 1)
        self.assertEqual(normalize_cover_selected_border_width(100), 6)
        self.assertEqual(normalize_cover_selected_border_width("3"), 3)

        self.assertEqual(
            normalize_cover_selected_border_color(None),
            DEFAULT_COVER_SELECTED_BORDER_COLOR,
        )
        self.assertEqual(
            normalize_cover_selected_border_color("#zzzzzz"),
            DEFAULT_COVER_SELECTED_BORDER_COLOR,
        )
        self.assertEqual(normalize_cover_selected_border_color("00ff7a"), "#00FF7A")
        self.assertEqual(DEFAULT_COVER_SELECTED_BORDER_COLOR, "")
        self.assertEqual(normalize_cover_selected_border_color("  "), "")

    def test_ui_defaults_migration_rewrites_only_old_defaults_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {"db_path": root / "library.db", "scan_report_path": root / "scan_report.json"}
            repo = LibraryRepository(**paths)
            self.assertEqual(repo.get_grid_columns(), 0)
            self.assertEqual(repo.get_viewport_buffer_screens(), 2)
            self.assertEqual(repo.get_card_spacing(), 18)
            self.assertEqual(repo.get_cover_selected_border_color(), "")

            # Simulate a pre-migration database: old defaults plus one user choice.
            repo.set_setting("ui_defaults_migration_v1", None)
            repo.set_setting("grid_columns", 6)
            repo.set_setting("viewport_buffer_screens", 3)
            repo.set_setting("card_spacing", 22)
            repo.set_setting("cover_selected_border_color_hex", "#8ea7c6")

            migrated = LibraryRepository(**paths)
            self.assertEqual(migrated.get_grid_columns(), 0)
            self.assertEqual(migrated.get_viewport_buffer_screens(), 2)
            self.assertEqual(migrated.get_card_spacing(), 22)
            self.assertEqual(migrated.get_cover_selected_border_color(), "")

            migrated.set_grid_columns(6)
            migrated.set_card_spacing(14)
            reopened = LibraryRepository(**paths)
            self.assertEqual(reopened.get_grid_columns(), 6)
            self.assertEqual(reopened.get_card_spacing(), 14)

    def test_repository_cover_border_settings_persist_and_normalize(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo.get_cover_selected_border_width(), DEFAULT_COVER_SELECTED_BORDER_WIDTH)
            self.assertEqual(repo.get_cover_selected_border_color(), DEFAULT_COVER_SELECTED_BORDER_COLOR)

            repo.set_cover_selected_border_width(999)
            repo.set_cover_selected_border_color("invalid")
            self.assertEqual(repo.get_cover_selected_border_width(), 6)
            self.assertEqual(repo.get_cover_selected_border_color(), DEFAULT_COVER_SELECTED_BORDER_COLOR)

            repo.set_cover_selected_border_width(4)
            repo.set_cover_selected_border_color("#11aaee")

            repo_reload = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo_reload.get_cover_selected_border_width(), 4)
            self.assertEqual(repo_reload.get_cover_selected_border_color(), "#11AAEE")

    def test_repository_text_rule_preview_result_height_persists_and_clamps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo.get_text_rule_preview_result_height(), 180)

            repo.set_text_rule_preview_result_height(999)
            self.assertEqual(repo.get_text_rule_preview_result_height(), 420)
            repo.set_text_rule_preview_result_height(12)
            self.assertEqual(repo.get_text_rule_preview_result_height(), 96)
            repo.set_text_rule_preview_result_height(260)

            repo_reload = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo_reload.get_text_rule_preview_result_height(), 260)

    def test_repository_text_rule_dialog_size_persists_and_clamps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo.get_text_rule_dialog_size(), (1320, 820))

            repo.set_text_rule_dialog_size(5000, 100)
            self.assertEqual(repo.get_text_rule_dialog_size(), (1920, 700))
            repo.set_text_rule_dialog_size(1440, 900)

            repo_reload = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo_reload.get_text_rule_dialog_size(), (1440, 900))

    def test_repository_text_rule_presets_persist_and_normalize(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            self.assertEqual(repo.get_text_rule_presets(), [])

            repo.set_text_rule_presets(
                [
                    {
                        "id": "preset-1",
                        "kind": "rule",
                        "name": "Title rule",
                        "source": "txt_head_text",
                        "steps": [{"type": "take_line", "index": 2}, {"bad": "ignored"}],
                    },
                    {"id": "preset-2", "kind": "steps", "name": "", "steps": [{"type": "trim"}]},
                    {"id": "", "kind": "rule", "name": "bad", "steps": []},
                    {"id": "bad-kind", "kind": "unknown", "name": "bad", "steps": []},
                ]
            )

            repo_reload = LibraryRepository(
                db_path=root / "library.db",
                scan_report_path=root / "scan_report.json",
            )
            presets = repo_reload.get_text_rule_presets()

            self.assertEqual(len(presets), 2)
            self.assertEqual(presets[0]["id"], "preset-1")
            self.assertEqual(presets[0]["kind"], "rule")
            self.assertEqual(presets[0]["source"], "txt_head_text")
            self.assertEqual(presets[0]["steps"], [{"type": "take_line", "index": 2}])
            self.assertEqual(presets[1]["kind"], "steps")
            self.assertEqual(presets[1]["name"], "Preset")
            self.assertNotIn("source", presets[1])


if __name__ == "__main__":
    unittest.main()
