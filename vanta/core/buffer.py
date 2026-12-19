"""Text storage and editing operations for the Vanta editor."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from stat import S_IMODE


class TextBuffer:
    """Store document lines and provide editing, history, search, and file I/O.

    The buffer is independent of the terminal UI. Cursor positions and screen
    rendering belong to the editor, not to this class.
    """

    def __init__(self, text: str = "") -> None:
        self.lines = self._normalize(text).split("\n")
        self._undo_stack: list[list[str]] = []
        self._redo_stack: list[list[str]] = []
        self._saved_text = self.get_text()
        self.modified = False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize Windows and legacy Mac line endings to LF."""
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        return text.replace("\r\n", "\n").replace("\r", "\n")

    def _validate_position(self, row: int, col: int) -> None:
        """Validate the row and column types and ensure the row exists."""
        if not isinstance(row, int) or isinstance(row, bool):
            raise TypeError("row must be an integer")
        if not isinstance(col, int) or isinstance(col, bool):
            raise TypeError("col must be an integer")
        if not 0 <= row < len(self.lines):
            raise IndexError("Invalid row")

    def _clamp_col(self, row: int, col: int) -> int:
        """Keep a column inside the selected line."""
        return max(0, min(col, len(self.lines[row])))

    def _snapshot(self) -> list[str]:
        """Return a copy suitable for the undo and redo history."""
        return self.lines.copy()

    def _push_undo(self) -> None:
        """Save the current document before a real edit."""
        self._undo_stack.append(self._snapshot())
        self._redo_stack.clear()

    def _update_modified(self) -> None:
        """Compare the current document with its last saved contents."""
        self.modified = self.get_text() != self._saved_text

    # ------------------------------------------------------------------
    # Read-only properties and accessors
    # ------------------------------------------------------------------

    @property
    def line_count(self) -> int:
        return len(self.lines)

    @property
    def char_count(self) -> int:
        """Return the number of characters, excluding newline separators."""
        return sum(len(line) for line in self.lines)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    def get_line(self, row: int) -> str:
        if not isinstance(row, int) or isinstance(row, bool):
            raise TypeError("row must be an integer")
        if not 0 <= row < len(self.lines):
            raise IndexError("Invalid row")
        return self.lines[row]

    def get_text(self) -> str:
        return "\n".join(self.lines)

    # ------------------------------------------------------------------
    # Editing operations
    # ------------------------------------------------------------------

    def insert(self, row: int, col: int, char: str) -> None:
        """Insert exactly one non-newline character at the given position."""
        self._validate_position(row, col)
        if not isinstance(char, str):
            raise TypeError("char must be a string")
        if len(char) != 1 or char in ("\n", "\r"):
            raise ValueError("insert() requires exactly one non-newline character")

        col = self._clamp_col(row, col)
        self._push_undo()
        line = self.lines[row]
        self.lines[row] = line[:col] + char + line[col:]
        self._update_modified()

    def insert_text(self, row: int, col: int, text: str) -> tuple[int, int]:
        """Insert text, including multiple lines, and return the new cursor.

        The returned tuple contains ``(row, column)`` immediately after the
        inserted text. Empty text is a no-op and does not create history.
        """
        self._validate_position(row, col)
        if not isinstance(text, str):
            raise TypeError("text must be a string")

        col = self._clamp_col(row, col)
        if not text:
            return row, col

        parts = self._normalize(text).split("\n")
        self._push_undo()
        line = self.lines[row]

        if len(parts) == 1:
            self.lines[row] = line[:col] + parts[0] + line[col:]
            new_col = col + len(parts[0])
        else:
            first = line[:col] + parts[0]
            last = parts[-1] + line[col:]
            self.lines[row:row + 1] = [first, *parts[1:-1], last]
            new_col = len(parts[-1])

        self._update_modified()
        return row + len(parts) - 1, new_col

    def newline(self, row: int, col: int) -> None:
        """Split a line at the cursor position."""
        self._validate_position(row, col)
        col = self._clamp_col(row, col)
        self._push_undo()

        line = self.lines[row]
        self.lines[row] = line[:col]
        self.lines.insert(row + 1, line[col:])
        self._update_modified()

    def backspace(self, row: int, col: int) -> tuple[int, int]:
        """Delete before the cursor and return its updated position."""
        self._validate_position(row, col)
        col = self._clamp_col(row, col)

        # Backspace at the start of the document must not alter history.
        if row == 0 and col == 0:
            return row, col

        self._push_undo()

        if col > 0:
            line = self.lines[row]
            self.lines[row] = line[:col - 1] + line[col:]
            self._update_modified()
            return row, col - 1

        # At column zero, join this line to the end of the previous line.
        previous_length = len(self.lines[row - 1])
        self.lines[row - 1] += self.lines[row]
        del self.lines[row]
        self._update_modified()
        return row - 1, previous_length

    def delete(self, row: int, col: int) -> bool:
        """Delete at the cursor; return False when there is nothing to delete."""
        self._validate_position(row, col)
        col = self._clamp_col(row, col)
        line = self.lines[row]

        if col < len(line):
            self._push_undo()
            self.lines[row] = line[:col] + line[col + 1:]
            self._update_modified()
            return True

        if row < len(self.lines) - 1:
            self._push_undo()
            self.lines[row] += self.lines[row + 1]
            del self.lines[row + 1]
            self._update_modified()
            return True

        return False

    def set_text(self, text: str) -> None:
        """Replace the document and reset history and the saved checkpoint."""
        self.lines = self._normalize(text).split("\n")
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._saved_text = self.get_text()
        self.modified = False

    # ------------------------------------------------------------------
    # Undo and redo
    # ------------------------------------------------------------------

    def undo(self) -> bool:
        if not self._undo_stack:
            return False

        self._redo_stack.append(self._snapshot())
        self.lines = self._undo_stack.pop()
        self._update_modified()
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False

        self._undo_stack.append(self._snapshot())
        self.lines = self._redo_stack.pop()
        self._update_modified()
        return True

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def find(self, query: str, start_row: int = 0, start_col: int = 0):
        """Find the first match at or after a position, or return ``None``."""
        if not isinstance(query, str):
            raise TypeError("query must be a string")
        if not isinstance(start_row, int) or isinstance(start_row, bool):
            raise TypeError("start_row must be an integer")
        if not isinstance(start_col, int) or isinstance(start_col, bool):
            raise TypeError("start_col must be an integer")
        if not query:
            return None

        start_row = max(0, start_row)
        start_col = max(0, start_col)
        if start_row >= len(self.lines):
            return None

        for row in range(start_row, len(self.lines)):
            column = start_col if row == start_row else 0
            index = self.lines[row].find(query, column)
            if index != -1:
                return row, index
        return None

    def find_all(self, query: str) -> list[tuple[int, int]]:
        """Return every match position, including overlapping matches."""
        if not isinstance(query, str):
            raise TypeError("query must be a string")

        matches: list[tuple[int, int]] = []
        if not query:
            return matches

        for row, line in enumerate(self.lines):
            start = 0
            while True:
                index = line.find(query, start)
                if index == -1:
                    break
                matches.append((row, index))
                start = index + 1
        return matches

    # ------------------------------------------------------------------
    # File persistence
    # ------------------------------------------------------------------

    def save(self, path: str | Path, backup: bool = False) -> None:
        """Atomically save UTF-8 text and optionally preserve a ``.bak`` copy.

        Writing to a temporary file before replacing the destination prevents
        a failed write from leaving the original document partially truncated.
        The existing file's permission bits are retained when possible.
        """
        target = Path(path).expanduser().resolve()
        if target.exists() and not target.is_file():
            raise IsADirectoryError(str(target))
        if not target.parent.is_dir():
            raise FileNotFoundError(f"Parent directory does not exist: {target.parent}")

        previous_mode = S_IMODE(target.stat().st_mode) if target.exists() else None
        if backup and target.exists():
            backup_path = target.with_name(target.name + ".bak")
            shutil.copy2(target, backup_path)

        content = self.get_text()
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
        )

        try:
            with os.fdopen(file_descriptor, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())

            if previous_mode is not None:
                os.chmod(temporary_name, previous_mode)

            os.replace(temporary_name, target)
        except Exception:
            # Remove the temporary file while preserving the original exception.
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
            raise

        self._saved_text = content
        self.modified = False

    @classmethod
    def load(cls, path: str | Path) -> TextBuffer:
        """Load a UTF-8 text file into a new buffer."""
        content = Path(path).expanduser().read_text(encoding="utf-8")
        return cls(content)
