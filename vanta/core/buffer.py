
class TextBuffer:
    def __init__(self, text=""):
        self.lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        self.modified = False

    def get_line(self, row):
        return self.lines[row]

    def insert(self, row, col, char):
        if not (0 <= row < len(self.lines)):
            raise IndexError("Invalid row")

        line = self.lines[row]
        col = max(0, min(col, len(line)))

        self.lines[row] = line[:col] + char + line[col:]
        self.modified = True

    def newline(self, row, col):
        line = self.lines[row]

        self.lines[row] = line[:col]
        self.lines.insert(row + 1, line[col:])

        self.modified = True

    def backspace(self, row, col):
        if col > 0:
            line = self.lines[row]
            self.lines[row] = line[:col - 1] + line[col:]
            self.modified = True
            return row, col - 1

        if row > 0:
            previous_length = len(self.lines[row - 1])
            self.lines[row - 1] += self.lines[row]
            del self.lines[row]

            self.modified = True
            return row - 1, previous_length

        return row, col

    def delete(self, row, col):
        line = self.lines[row]

        if col < len(line):
            self.lines[row] = line[:col] + line[col + 1:]
            self.modified = True

        elif row < len(self.lines) - 1:
            self.lines[row] += self.lines[row + 1]
            del self.lines[row + 1]
            self.modified = True

    def get_text(self):
        return "\n".join(self.lines)

    def save(self, path):
        from pathlib import Path

        Path(path).write_text(self.get_text(), encoding="utf-8")
        self.modified = False

    @classmethod
    def load(cls, path):
        from pathlib import Path

        text = Path(path).read_text(encoding="utf-8")
        return cls(text)

