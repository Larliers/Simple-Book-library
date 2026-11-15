from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from bookhub.library.repository import LibraryRepository


class RepositorySingleRowLookupTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.db_path = root / "library.db"
        self.repo = LibraryRepository(self.db_path, root / "scan_report.json")
        self.repo.upsert_book(
            {
                "resource_id": "book-1",
                "path": r"C:\library\one.pdf",
                "file_name": "one.pdf",
                "extension": ".pdf",
                "title": "One",
                "resource_type": "book",
                "tags_json": '["A"]',
                "info_text": "preview",
            }
        )
        self.repo.upsert_comic(
            {"resource_id": "comic-1", "path": r"C:\comics\one", "title": "Comic One", "image_count": 2}
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_book_row_matches_list_books_record(self) -> None:
        row = self.repo.get_book_row_by_resource_id("book-1")
        listed = next(r for r in self.repo.list_books(include_missing=None) if r["resource_id"] == "book-1")
        self.assertEqual(row, listed)
        self.assertEqual(row["tags"], ["A"])
        self.assertIsNone(self.repo.get_book_row_by_resource_id("nope"))
        self.assertIsNone(self.repo.get_book_row_by_resource_id(""))

    def test_comic_row_matches_list_comics_record(self) -> None:
        row = self.repo.get_comic_row_by_resource_id("comic-1")
        listed = next(r for r in self.repo.list_comics(include_missing=None) if r["resource_id"] == "comic-1")
        self.assertEqual(row, listed)
        self.assertIsNone(self.repo.get_comic_row_by_resource_id("nope"))

    def test_missing_rows_are_still_returned(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("UPDATE books SET is_missing = 1 WHERE resource_id = 'book-1'")
            conn.execute("UPDATE comics SET is_missing = 1 WHERE resource_id = 'comic-1'")
        self.assertTrue(self.repo.get_book_row_by_resource_id("book-1")["is_missing"])
        self.assertEqual(self.repo.get_comic_row_by_resource_id("comic-1")["is_missing"], 1)

    def test_lookups_use_resource_id_index(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            for table in ("books", "comics"):
                plan = " ".join(
                    str(row[-1])
                    for row in conn.execute(
                        f"EXPLAIN QUERY PLAN SELECT * FROM {table} WHERE resource_id = ?", ("x",)
                    )
                )
                self.assertIn("USING INDEX", plan, table)
                self.assertNotIn("SCAN", plan, table)


if __name__ == "__main__":
    unittest.main()
