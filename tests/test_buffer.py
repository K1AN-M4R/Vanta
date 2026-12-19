"""Unit tests for Vanta's text buffer."""

import tempfile
import unittest
from pathlib import Path

from vanta.core.buffer import TextBuffer


class TestTextBuffer(unittest.TestCase):
    def test_normalizes_line_endings(self):
        buffer = TextBuffer("one\r\ntwo\rthree")
        self.assertEqual(buffer.lines, ["one", "two", "three"])
        self.assertEqual(buffer.get_text(), "one\ntwo\nthree")

    def test_insert_and_clamp_column(self):
        buffer = TextBuffer("cat")
        buffer.insert(0, 99, "!")
        self.assertEqual(buffer.get_text(), "cat!")
        self.assertTrue(buffer.modified)

    def test_insert_rejects_multiple_or_newline_characters(self):
        buffer = TextBuffer("cat")
        with self.assertRaises(ValueError):
            buffer.insert(0, 0, "ab")
        with self.assertRaises(ValueError):
            buffer.insert(0, 0, "\n")

    def test_insert_text_across_lines_returns_cursor(self):
        buffer = TextBuffer("abcd")
        cursor = buffer.insert_text(0, 2, "X\nYZ")
        self.assertEqual(buffer.get_text(), "abX\nYZcd")
        self.assertEqual(cursor, (1, 2))

    def test_empty_insert_is_noop(self):
        buffer = TextBuffer("abc")
        self.assertEqual(buffer.insert_text(0, 1, ""), (0, 1))
        self.assertFalse(buffer.can_undo)
        self.assertFalse(buffer.modified)

    def test_newline_splits_line(self):
        buffer = TextBuffer("abcd")
        buffer.newline(0, 2)
        self.assertEqual(buffer.lines, ["ab", "cd"])

    def test_backspace_removes_character_and_joins_lines(self):
        buffer = TextBuffer("abc\ndef")
        self.assertEqual(buffer.backspace(0, 2), (0, 1))
        self.assertEqual(buffer.get_text(), "ac\ndef")
        self.assertEqual(buffer.backspace(1, 0), (0, 2))
        self.assertEqual(buffer.get_text(), "acdef")

    def test_backspace_at_document_start_does_not_create_history(self):
        buffer = TextBuffer("abc")
        self.assertEqual(buffer.backspace(0, 0), (0, 0))
        self.assertFalse(buffer.can_undo)
        self.assertFalse(buffer.modified)

    def test_delete_removes_character_and_joins_lines(self):
        buffer = TextBuffer("abc\ndef")
        self.assertTrue(buffer.delete(0, 1))
        self.assertEqual(buffer.get_text(), "ac\ndef")
        self.assertTrue(buffer.delete(0, 2))
        self.assertEqual(buffer.get_text(), "acdef")
        self.assertFalse(buffer.delete(0, 5))

    def test_undo_redo_and_saved_checkpoint(self):
        buffer = TextBuffer("hello")
        buffer.insert_text(0, 5, " world")
        self.assertTrue(buffer.modified)

        self.assertTrue(buffer.undo())
        self.assertEqual(buffer.get_text(), "hello")
        self.assertFalse(buffer.modified)

        self.assertTrue(buffer.redo())
        self.assertEqual(buffer.get_text(), "hello world")
        self.assertTrue(buffer.modified)

    def test_new_edit_clears_redo_history(self):
        buffer = TextBuffer("abc")
        buffer.insert(0, 3, "d")
        buffer.undo()
        self.assertTrue(buffer.can_redo)
        buffer.insert(0, 0, "X")
        self.assertFalse(buffer.can_redo)

    def test_set_text_resets_history_and_modified_state(self):
        buffer = TextBuffer("old")
        buffer.insert(0, 3, "!")
        buffer.set_text("new")
        self.assertEqual(buffer.get_text(), "new")
        self.assertFalse(buffer.modified)
        self.assertFalse(buffer.can_undo)
        self.assertFalse(buffer.can_redo)

    def test_search_and_overlapping_matches(self):
        buffer = TextBuffer("banana\nbanana")
        self.assertEqual(buffer.find("ana"), (0, 1))
        self.assertEqual(buffer.find("ana", 0, 2), (0, 3))
        self.assertEqual(buffer.find_all("ana"), [(0, 1), (0, 3), (1, 1), (1, 3)])
        self.assertIsNone(buffer.find("missing"))

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            buffer = TextBuffer("first\nsecond")
            buffer.save(path)

            self.assertFalse(buffer.modified)
            self.assertEqual(path.read_text(encoding="utf-8"), "first\nsecond")
            self.assertEqual(TextBuffer.load(path).get_text(), "first\nsecond")

    def test_backup_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            path.write_text("old contents", encoding="utf-8")

            TextBuffer("new contents").save(path, backup=True)

            self.assertEqual(path.read_text(encoding="utf-8"), "new contents")
            self.assertEqual(
                path.with_name("sample.txt.bak").read_text(encoding="utf-8"),
                "old contents",
            )

    def test_save_rejects_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(IsADirectoryError):
                TextBuffer("text").save(Path(directory))

    def test_failed_save_keeps_modified_state(self):
        buffer = TextBuffer("before")
        buffer.insert_text(0, 6, " after")

        with tempfile.TemporaryDirectory() as directory:
            missing_parent = Path(directory) / "missing" / "file.txt"
            with self.assertRaises(FileNotFoundError):
                buffer.save(missing_parent)

        self.assertTrue(buffer.modified)


if __name__ == "__main__":
    unittest.main()
