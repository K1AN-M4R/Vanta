"""Smoke tests for the editor's file-management and screen logic."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vanta.core.editor import VantaEditor


class FakeScreen:
    """Minimal curses window substitute for non-interactive unit tests."""

    def __init__(self, height=24, width=80):
        self.height = height
        self.width = width
        self.operations = []

    def getmaxyx(self):
        return self.height, self.width

    def erase(self):
        self.operations.append(("erase",))

    def addnstr(self, *args):
        self.operations.append(("addnstr", args))

    def move(self, *args):
        self.operations.append(("move", args))

    def clrtoeol(self):
        self.operations.append(("clrtoeol",))

    def refresh(self):
        self.operations.append(("refresh",))

    def keypad(self, enabled):
        self.operations.append(("keypad", enabled))


class TestVantaEditor(unittest.TestCase):
    def test_tab_inserts_spaces_to_next_four_column_stop(self):
        editor = VantaEditor(FakeScreen())
        editor.buffer.insert_text(0, 0, "abc")
        editor.col = 3

        editor.insert_tab()

        self.assertEqual(editor.buffer.get_text(), "abc ")
        self.assertEqual(editor.col, 4)

    def test_tab_at_column_four_inserts_four_spaces(self):
        editor = VantaEditor(FakeScreen())
        editor.buffer.insert_text(0, 0, "abcd")
        editor.col = 4

        editor.insert_tab()

        self.assertEqual(editor.buffer.get_text(), "abcd    ")
        self.assertEqual(editor.col, 8)

    def test_save_writes_to_current_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notes.txt"
            editor = VantaEditor(FakeScreen(), path)
            editor.buffer.insert_text(0, 0, "Vanta")

            editor.save()

            self.assertEqual(path.read_text(encoding="utf-8"), "Vanta")
            self.assertFalse(editor.buffer.modified)
            self.assertIn("Saved:", editor.message)

    def test_save_as_creates_new_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new-file.txt"
            editor = VantaEditor(FakeScreen())
            editor.buffer.insert_text(0, 0, "new content")

            with patch.object(editor, "read_prompt", return_value=str(path)):
                editor.save_as()

            self.assertEqual(path.read_text(encoding="utf-8"), "new content")
            self.assertEqual(editor.filename, path.resolve())
            self.assertFalse(editor.buffer.modified)

    def test_save_as_cancels_overwrite_without_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing.txt"
            path.write_text("keep this", encoding="utf-8")
            editor = VantaEditor(FakeScreen())
            editor.buffer.insert_text(0, 0, "replacement")

            with patch.object(editor, "read_prompt", return_value=str(path)), patch.object(
                editor, "confirm", return_value=False
            ):
                editor.save_as()

            self.assertEqual(path.read_text(encoding="utf-8"), "keep this")
            self.assertTrue(editor.buffer.modified)
            self.assertEqual(editor.filename, None)

    def test_failed_open_requires_save_as_instead_of_direct_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binary.dat"
            path.write_bytes(b"\xff\xfe")
            editor = VantaEditor(FakeScreen(), path)

            self.assertTrue(editor._open_failed)
            with patch.object(editor, "save_as") as save_as:
                editor.save()
                save_as.assert_called_once_with()

            self.assertEqual(path.read_bytes(), b"\xff\xfe")

    def test_draw_keeps_status_and_message_on_separate_rows(self):
        screen = FakeScreen(height=12, width=50)
        editor = VantaEditor(screen)
        editor.message = "Ready"

        editor.draw()

        drawn_rows = [
            operation[1][0]
            for operation in screen.operations
            if operation[0] == "addnstr"
        ]
        self.assertIn(10, drawn_rows)  # Status row: height - 2.
        self.assertIn(11, drawn_rows)  # Message row: height - 1.
        self.assertIn(1, drawn_rows)   # First text row.

    def test_small_terminal_displays_warning(self):
        screen = FakeScreen(height=3, width=8)
        editor = VantaEditor(screen)

        editor.draw()

        self.assertTrue(
            any(
                operation[0] == "addnstr"
                and "Terminal too small" in operation[1][2]
                for operation in screen.operations
            )
        )


if __name__ == "__main__":
    unittest.main()
