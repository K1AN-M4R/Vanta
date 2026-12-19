
from pathlib import Path
import shutil


class TextBuffer:
    def __init__(self, text=""):
        self.lines = self._normalize(text).split("\n")

        self._undo_stack = []
        self._redo_stack = []

        # آخرین محتوای ذخیره‌شده
        self._saved_text = self.get_text()
        self.modified = False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _normalize(text):
        if not isinstance(text, str):
            raise TypeError("text must be a string")

        return text.replace("\r\n", "\n").replace("\r", "\n")

    def _validate_position(self, row, col):
        if not isinstance(row, int):
            raise TypeError("row must be an integer")

        if not isinstance(col, int):
            raise TypeError("col must be an integer")

        if not 0 <= row < len(self.lines):
            raise IndexError("Invalid row")

    def _clamp_col(self, row, col):
        return max(0, min(col, len(self.lines[row])))

    def _snapshot(self):
        return list(self.lines)

    def _push_undo(self):
        self._undo_stack.append(self._snapshot())
        self._redo_stack.clear()

    def _update_modified(self):
        """Compare current content with the last saved content."""
        self.modified = self.get_text() != self._saved_text

    # ------------------------------------------------------------------
    # Read-only properties
    # ------------------------------------------------------------------

    @property
    def line_count(self):
        return len(self.lines)

    @property
    def char_count(self):
        """Count characters, excluding newline separators."""
        return sum(len(line) for line in self.lines)

    @property
    def can_undo(self):
        return bool(self._undo_stack)

    @property
    def can_redo(self):
        return bool(self._redo_stack)

    def get_line(self, row):
        if not isinstance(row, int):
            raise TypeError("row must be an integer")

        if not 0 <= row < len(self.lines):
            raise IndexError("Invalid row")

        return self.lines[row]

    def get_text(self):
        return "\n".join(self.lines)

    # ------------------------------------------------------------------
    # Editing operations
    # ------------------------------------------------------------------

    def insert(self, row, col, char):
        """Insert exactly one character."""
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

    def insert_text(self, row, col, text):
        """Insert text, including multiple lines.

        Returns:
            (new_row, new_col)
        """
        self._validate_position(row, col)

        if not isinstance(text, str):
            raise TypeError("text must be a string")

        col = self._clamp_col(row, col)

        # Empty text must not create an undo entry.
        if not text:
            return row, col

        self._push_undo()

        parts = self._normalize(text).split("\n")
        line = self.lines[row]

        if len(parts) == 1:
            self.lines[row] = line[:col] + parts[0] + line[col:]
            new_col = col + len(parts[0])

        else:
            first = line[:col] + parts[0]
            last = parts[-1] + line[col:]

            self.lines[row:row + 1] = (
                [first] + parts[1:-1] + [last]
            )

            new_col = len(parts[-1])

        self._update_modified()

        return row + len(parts) - 1, new_col

    def newline(self, row, col):
        self._validate_position(row, col)

        col = self._clamp_col(row, col)

        self._push_undo()

        line = self.lines[row]

        self.lines[row] = line[:col]
        self.lines.insert(row + 1, line[col:])

        self._update_modified()

    def backspace(self, row, col):
        """Delete the character before the cursor.

        Returns:
            (new_row, new_col)
        """
        self._validate_position(row, col)

        col = self._clamp_col(row, col)

        # Nothing to delete at the beginning of the document.
        if col == 0 and row == 0:
            return row, col

        self._push_undo()

        if col > 0:
            line = self.lines[row]

            self.lines[row] = (
                line[:col - 1] + line[col:]
            )

            self._update_modified()

            return row, col - 1

        # Merge the current line with the previous line.
        previous_length = len(self.lines[row - 1])

        self.lines[row - 1] += self.lines[row]
        del self.lines[row]

        self._update_modified()

        return row - 1, previous_length

    def delete(self, row, col):
        """Delete the character at the cursor.

        Returns:
            True if something was deleted, otherwise False.
        """
        self._validate_position(row, col)

        col = self._clamp_col(row, col)
        line = self.lines[row]

        if col < len(line):
            self._push_undo()

            self.lines[row] = (
                line[:col] + line[col + 1:]
            )

            self._update_modified()

            return True

        if row < len(self.lines) - 1:
            self._push_undo()

            self.lines[row] += self.lines[row + 1]
            del self.lines[row + 1]

            self._update_modified()

            return True

        return False

    def set_text(self, text):
        """Replace the entire buffer and reset its history."""
        self.lines = self._normalize(text).split("\n")

        self._undo_stack.clear()
        self._redo_stack.clear()

        self._saved_text = self.get_text()
        self.modified = False

    # ------------------------------------------------------------------
    # Undo / Redo
    # ------------------------------------------------------------------

    def undo(self):
        if not self._undo_stack:
            return False

        self._redo_stack.append(self._snapshot())
        self.lines = self._undo_stack.pop()

        self._update_modified()

        return True

    def redo(self):
        if not self._redo_stack:
            return False

        self._undo_stack.append(self._snapshot())
        self.lines = self._redo_stack.pop()

        self._update_modified()

        return True

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def find(self, query, start_row=0, start_col=0):
        """Find the first match.

        Returns:
            (row, col), or None if no match exists.
        """
        if not isinstance(query, str):
            raise TypeError("query must be a string")

        if not query:
            return None

        start_row = max(0, start_row)
        start_col = max(0, start_col)

        if start_row >= len(self.lines):
            return None

        for row in range(start_row, len(self.lines)):
            col_start = start_col if row == start_row else 0

            idx = self.lines[row].find(query, col_start)

            if idx != -1:
                return row, idx

        return None

    def find_all(self, query):
        """Return all match positions, including overlapping matches."""
        if not isinstance(query, str):
            raise TypeError("query must be a string")

        results = []

        if not query:
            return results

        for row, line in enumerate(self.lines):
            start = 0

            while True:
                idx = line.find(query, start)

                if idx == -1:
                    break

                results.append((row, idx))
                start = idx + 1

        return results

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, path, backup=False):
        """Save the buffer to disk.

        If backup=True, preserve the previous file as filename.bak.
        """
        p = Path(path)

        if backup and p.exists():
            if not p.is_file():
                raise IsADirectoryError(str(p))

            backup_path = p.with_name(p.name + ".bak")

            # Copy the original file without changing its bytes.
            shutil.copy2(p, backup_path)

        text = self.get_text()

        p.write_text(text, encoding="utf-8")

        # Update the saved checkpoint only after a successful write.
        self._saved_text = text
        self.modified = False

    @classmethod
    def load(cls, path):
        """Load a UTF-8 text file into a new buffer."""
        text = Path(path).read_text(encoding="utf-8")

        return cls(text)
