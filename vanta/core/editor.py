
import curses
from pathlib import Path

from vanta.core.buffer import TextBuffer


class VantaEditor:
    def __init__(self, stdscr, filename=None):
        self.stdscr = stdscr
        self.filename = Path(filename) if filename else None

        self.buffer = (
            TextBuffer.load(self.filename)
            if self.filename and self.filename.exists()
            else TextBuffer()
        )

        self.row = 0
        self.col = 0

        self.scroll_y = 0
        self.scroll_x = 0

        self.message = "Welcome to Vanta Editor"

    def run(self):
        curses.curs_set(1)
        self.stdscr.keypad(True)

        while True:
            self.draw()

            key = self.stdscr.get_wch()

            if key == "\x11":  # Ctrl + Q
                if self.buffer.modified:
                    self.message = "Unsaved changes! Save with Ctrl+S first."
                    continue
                break

            elif key == "\x13":  # Ctrl + S
                self.save()

            elif key == "\n" or key == "\r":
                self.buffer.newline(self.row, self.col)
                self.row += 1
                self.col = 0

            elif key in ("\b", "\x7f") or key == curses.KEY_BACKSPACE:
                self.row, self.col = self.buffer.backspace(
                    self.row, self.col
                )

            elif key == curses.KEY_DC:
                self.buffer.delete(self.row, self.col)

            elif key == curses.KEY_LEFT:
                self.move_left()

            elif key == curses.KEY_RIGHT:
                self.move_right()

            elif key == curses.KEY_UP:
                self.move_vertical(-1)

            elif key == curses.KEY_DOWN:
                self.move_vertical(1)

            elif key == curses.KEY_HOME:
                self.col = 0

            elif key == curses.KEY_END:
                self.col = len(self.buffer.get_line(self.row))

            elif key == curses.KEY_PPAGE:
                self.move_vertical(-10)

            elif key == curses.KEY_NPAGE:
                self.move_vertical(10)

            elif isinstance(key, str) and key.isprintable():
                self.buffer.insert(self.row, self.col, key)
                self.col += len(key)

    def move_left(self):
        if self.col > 0:
            self.col -= 1
        elif self.row > 0:
            self.row -= 1
            self.col = len(self.buffer.get_line(self.row))

    def move_right(self):
        line = self.buffer.get_line(self.row)

        if self.col < len(line):
            self.col += 1
        elif self.row < len(self.buffer.lines) - 1:
            self.row += 1
            self.col = 0

    def move_vertical(self, amount):
        self.row = max(
            0,
            min(self.row + amount, len(self.buffer.lines) - 1)
        )

        self.col = min(
            self.col,
            len(self.buffer.get_line(self.row))
        )

    def save(self):
        if self.filename is None:
            self.message = "Open Vanta with a filename to save."
            return

        try:
            self.buffer.save(self.filename)
            self.message = f"Saved: {self.filename}"
        except OSError as error:
            self.message = f"Save error: {error}"

    def draw(self):
        self.stdscr.erase()

        height, width = self.stdscr.getmaxyx()

        if height < 3 or width < 10:
            self.stdscr.addstr(0, 0, "Terminal too small")
            self.stdscr.refresh()
            return

        gutter = 6
        content_height = height - 2
        content_width = width - gutter

        # Keep cursor visible
        if self.row < self.scroll_y:
            self.scroll_y = self.row

        if self.row >= self.scroll_y + content_height:
            self.scroll_y = self.row - content_height + 1

        if self.col < self.scroll_x:
            self.scroll_x = self.col

        if self.col >= self.scroll_x + content_width:
            self.scroll_x = self.col - content_width + 1

        # Header
        title = " VANTA "
        self.stdscr.addnstr(0, 0, title, width - 1)

        filename = self.filename.name if self.filename else "[No Name]"
        self.stdscr.addnstr(
            0, min(10, width - 1),
            f" {filename}", width - min(10, width - 1) - 1
        )

        # Text area
        for screen_row in range(content_height):
            file_row = self.scroll_y + screen_row
            y = screen_row + 1

            if file_row >= len(self.buffer.lines):
                continue

            line = self.buffer.get_line(file_row)

            self.stdscr.addnstr(
                y, 0, f"{file_row + 1:4} ", gutter
            )

            visible = line[self.scroll_x:self.scroll_x + content_width]

            if visible:
                self.stdscr.addnstr(
                    y, gutter, visible, content_width
                )

        # Status bar
        status = (
            f" { 'Modified' if self.buffer.modified else 'Saved' } "
            f"| Ln {self.row + 1}, Col {self.col + 1} "
            f"| Ctrl+S Save | Ctrl+Q Quit "
        )

        self.stdscr.addnstr(
            height - 2, 0, " " * (width - 1), width - 1,
            curses.A_REVERSE
        )
        self.stdscr.addnstr(
            height - 2, 0, status, width - 1,
            curses.A_REVERSE
        )

        # Message bar
        self.stdscr.addnstr(height - 1, 0, self.message, width - 1)

        cursor_y = self.row - self.scroll_y + 1
        cursor_x = gutter + self.col - self.scroll_x

        self.stdscr.move(
            min(cursor_y, height - 3),
            min(cursor_x, width - 1)
        )

        self.stdscr.refresh()


def start(stdscr, filename=None):
    editor = VantaEditor(stdscr, filename)
    editor.run()


def launch(filename=None):
    curses.wrapper(start, filename)

