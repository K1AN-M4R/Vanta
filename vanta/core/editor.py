"""Curses-based terminal interface for the Vanta text editor."""

from __future__ import annotations

import curses
from pathlib import Path

from vanta.core.buffer import TextBuffer
from vanta.features.syntax import SyntaxHighlighter


class VantaEditor:
    """Coordinate keyboard input, the text buffer, file operations, and UI."""

    def __init__(self, stdscr, filename: str | Path | None = None) -> None:
        self.stdscr = stdscr
        self.filename = Path(filename).expanduser() if filename else None
        self.row = 0
        self.col = 0
        self.scroll_y = 0
        self.scroll_x = 0
        self.message = "Welcome to Vanta Editor"
        self.buffer = TextBuffer()
        self.tab_width = 4
        self.highlighter = SyntaxHighlighter(self.filename)
        self._syntax_colors = {}

        # Never allow Ctrl+S to overwrite a file that could not be opened.
        self._open_failed = False

        if self.filename is not None:
            try:
                if self.filename.exists():
                    if not self.filename.is_file():
                        raise IsADirectoryError(str(self.filename))
                    self.buffer = TextBuffer.load(self.filename)
                    self.message = f"Opened: {self.filename.name}"
                else:
                    self.message = f"New file: {self.filename.name}"
            except (OSError, UnicodeError, ValueError) as error:
                self._open_failed = True
                self.message = f"Open error: {error}. Use F2 to save elsewhere."

    # ------------------------------------------------------------------
    # Main input loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Run the editor until the user confirms a quit action."""
        try:
            curses.curs_set(1)
        except curses.error:
            # Some terminals do not support changing cursor visibility.
            pass

        self.stdscr.keypad(True)
        self._init_syntax_colors()

        while True:
            self.draw()
            key = self.stdscr.get_wch()

            if key == "\x11":  # Ctrl+Q: quit
                if self.buffer.modified and not self.confirm(
                    "Unsaved changes. Press y to discard, any other key to cancel: "
                ):
                    self.message = "Quit cancelled."
                    continue
                break

            if key == "\x13":  # Ctrl+S: save
                self.save()
            elif key == curses.KEY_F2:  # F2: Save As
                self.save_as()
            elif key in ("\n", "\r", getattr(curses, "KEY_ENTER", -1)):
                self.buffer.newline(self.row, self.col)
                self.row += 1
                self.col = 0
            elif key in ("\b", "\x7f", curses.KEY_BACKSPACE):
                self.row, self.col = self.buffer.backspace(self.row, self.col)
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
            elif key == "\t":
                self.insert_tab()
            elif isinstance(key, str) and key.isprintable():
                self.buffer.insert(self.row, self.col, key)
                self.col += 1

    # ------------------------------------------------------------------
    # Syntax highlighting
    # ------------------------------------------------------------------

    def _init_syntax_colors(self) -> None:
        """Initialize semantic token colors when the terminal supports them."""
        if not curses.has_colors():
            return

        try:
            curses.start_color()
            try:
                curses.use_default_colors()
            except curses.error:
                pass

            # Keep the palette readable on both dark and light terminal themes.
            palette = {
                "keyword": curses.COLOR_MAGENTA,
                "string": curses.COLOR_GREEN,
                "comment": curses.COLOR_CYAN,
                "number": curses.COLOR_YELLOW,
                "builtin": curses.COLOR_BLUE,
                "operator": curses.COLOR_RED,
            }
            for index, (name, foreground) in enumerate(palette.items(), start=1):
                curses.init_pair(index, foreground, -1)
                self._syntax_colors[name] = curses.color_pair(index)
        except curses.error:
            # Monochrome or limited terminals can still run the editor.
            self._syntax_colors.clear()

    def _draw_highlighted_line(self, y: int, x: int, line: str, width: int) -> None:
        """Draw a line in styled segments, clipped to the horizontal viewport."""
        left = self.scroll_x
        right = left + width
        visible = line[left:right]
        if not visible:
            return

        spans = self.highlighter.highlight_line(line)
        position = left

        for start, end, style in spans:
            if end <= left or start >= right:
                continue

            clipped_start = max(start, left)
            clipped_end = min(end, right)

            if clipped_start > position:
                plain = line[position:clipped_start]
                self.stdscr.addnstr(y, x, plain, len(plain))
                x += len(plain)

            token_text = line[clipped_start:clipped_end]
            attribute = self._syntax_colors.get(style, curses.A_NORMAL)
            self.stdscr.addnstr(y, x, token_text, len(token_text), attribute)
            x += len(token_text)
            position = clipped_end

        if position < right:
            tail = line[position:right]
            if tail:
                self.stdscr.addnstr(y, x, tail, len(tail))

    def insert_tab(self) -> None:
        """Indent to the next tab stop using spaces, not a literal tab byte."""
        spaces = self.tab_width - (self.col % self.tab_width)
        self.row, self.col = self.buffer.insert_text(
            self.row, self.col, " " * spaces
        )

    # ------------------------------------------------------------------
    # Cursor movement
    # ------------------------------------------------------------------

    def move_left(self) -> None:
        if self.col > 0:
            self.col -= 1
        elif self.row > 0:
            self.row -= 1
            self.col = len(self.buffer.get_line(self.row))

    def move_right(self) -> None:
        line = self.buffer.get_line(self.row)
        if self.col < len(line):
            self.col += 1
        elif self.row < self.buffer.line_count - 1:
            self.row += 1
            self.col = 0

    def move_vertical(self, amount: int) -> None:
        self.row = max(0, min(self.row + amount, self.buffer.line_count - 1))
        self.col = min(self.col, len(self.buffer.get_line(self.row)))

    # ------------------------------------------------------------------
    # Prompt and confirmation helpers
    # ------------------------------------------------------------------

    def read_prompt(self, prompt: str) -> str:
        """Read a line of input from the message row."""
        height, width = self.stdscr.getmaxyx()
        if height < 1 or width < 3:
            return ""

        y = height - 1
        visible_prompt = prompt[:width - 2]
        x = min(len(visible_prompt), width - 2)

        self.stdscr.move(y, 0)
        self.stdscr.clrtoeol()
        self.stdscr.addnstr(y, 0, visible_prompt, width - 1)
        self.stdscr.refresh()

        curses.echo()
        try:
            raw_value = self.stdscr.getstr(y, x, max(1, width - x - 1))
        finally:
            curses.noecho()

        # Keep intentional spaces in filenames; remove only line terminators.
        return raw_value.decode("utf-8", errors="replace").rstrip("\r\n")

    def confirm(self, prompt: str) -> bool:
        """Return True only when the user presses the Y key."""
        height, width = self.stdscr.getmaxyx()
        if height < 1 or width < 2:
            return False

        self.stdscr.move(height - 1, 0)
        self.stdscr.clrtoeol()
        self.stdscr.addnstr(height - 1, 0, prompt, width - 1)
        self.stdscr.refresh()

        key = self.stdscr.get_wch()
        return isinstance(key, str) and key.lower() == "y"

    # ------------------------------------------------------------------
    # File management
    # ------------------------------------------------------------------

    def save(self) -> None:
        """Save to the current path, or ask for a path when necessary."""
        if self.filename is None or self._open_failed:
            self.save_as()
            return

        try:
            self.buffer.save(self.filename)
            self.message = f"Saved: {self.filename}"
        except (OSError, UnicodeError, ValueError, RuntimeError) as error:
            self.message = f"Save error: {error}"

    def save_as(self) -> None:
        """Prompt for a destination and ask before overwriting another file."""
        try:
            name = self.read_prompt("Save as: ")
            if not name:
                self.message = "Save cancelled."
                return

            target = Path(name).expanduser()
            if not target.is_absolute():
                target = Path.cwd() / target
            target = target.resolve()

            if target.exists() and not target.is_file():
                self.message = "Error: Target is not a regular file."
                return

            # A failed load must not silently bypass the overwrite warning.
            current = None
            if self.filename is not None and not self._open_failed:
                current = self.filename.resolve()

            if target.exists() and target != current:
                if not self.confirm(f"Overwrite {target.name}? Press y to confirm: "):
                    self.message = "Save cancelled."
                    return

            self.buffer.save(target)
            self.filename = target
            self.highlighter = SyntaxHighlighter(target)
            self._open_failed = False
            self.message = f"Saved as: {target.name}"
        except (OSError, UnicodeError, ValueError, RuntimeError) as error:
            self.message = f"Save As error: {error}"

    # ------------------------------------------------------------------
    # Screen rendering
    # ------------------------------------------------------------------

    def draw(self) -> None:
        """Render the header, visible document area, status, and message rows."""
        self.stdscr.erase()
        height, width = self.stdscr.getmaxyx()

        # Reserve one row each for the header, status bar, and message bar.
        if height < 4 or width < 10:
            self.stdscr.addnstr(0, 0, "Terminal too small (minimum: 10x4)", max(1, width - 1))
            self.stdscr.refresh()
            return

        gutter = 6
        content_height = height - 3
        content_width = width - gutter - 1

        # Adjust scrolling so the cursor remains inside the text viewport.
        if self.row < self.scroll_y:
            self.scroll_y = self.row
        elif self.row >= self.scroll_y + content_height:
            self.scroll_y = self.row - content_height + 1

        if self.col < self.scroll_x:
            self.scroll_x = self.col
        elif self.col >= self.scroll_x + content_width:
            self.scroll_x = self.col - content_width + 1

        filename = self.filename.name if self.filename else "[No Name]"
        modified = " *" if self.buffer.modified else ""
        title = f" VANTA | {filename}{modified} "
        self.stdscr.addnstr(0, 0, title, width - 1)

        # Draw only the lines that fit in the current terminal viewport.
        for screen_row in range(content_height):
            file_row = self.scroll_y + screen_row
            y = screen_row + 1
            if file_row >= self.buffer.line_count:
                continue

            self.stdscr.addnstr(y, 0, f"{file_row + 1:4} ", gutter)
            line = self.buffer.get_line(file_row)
            self._draw_highlighted_line(y, gutter, line, content_width)

        status = (
            f" {'Modified' if self.buffer.modified else 'Saved'} "
            f"| Ln {self.row + 1}, Col {self.col + 1} "
            "| Ctrl+S Save | F2 Save As | Ctrl+Q Quit "
        )
        status_y = height - 2
        self.stdscr.addnstr(status_y, 0, " " * (width - 1), width - 1, curses.A_REVERSE)
        self.stdscr.addnstr(status_y, 0, status, width - 1, curses.A_REVERSE)
        self.stdscr.addnstr(height - 1, 0, self.message, width - 1)

        cursor_y = self.row - self.scroll_y + 1
        cursor_x = gutter + self.col - self.scroll_x
        self.stdscr.move(
            max(1, min(cursor_y, height - 3)),
            max(gutter, min(cursor_x, width - 2)),
        )
        self.stdscr.refresh()


def start(stdscr, filename: str | Path | None = None) -> None:
    """Curses entry point used by ``curses.wrapper``."""
    VantaEditor(stdscr, filename).run()


def launch(filename: str | Path | None = None) -> None:
    """Start Vanta and temporarily disable terminal Ctrl+S flow control.

    Many Unix terminals interpret Ctrl+S as XOFF before the application can
    receive it. Disabling IXON makes the editor's Ctrl+S save shortcut work.
    The original terminal setting is restored even if the editor exits with an
    exception. Platforms without termios simply use the normal curses wrapper.
    """
    terminal_state = None
    try:
        import sys
        import termios as termios_module
    except ImportError:
        termios_module = None

    if termios_module is not None:
        try:
            if sys.stdin.isatty():
                fd = sys.stdin.fileno()
                original = termios_module.tcgetattr(fd)
                updated = original.copy()
                updated[0] &= ~termios_module.IXON
                termios_module.tcsetattr(fd, termios_module.TCSANOW, updated)
                terminal_state = (termios_module, fd, original)
        except (OSError, AttributeError, termios_module.error):
            # Ctrl+S may be intercepted on terminals that cannot change IXON.
            terminal_state = None

    try:
        curses.wrapper(start, filename)
    finally:
        if terminal_state is not None:
            module, fd, original = terminal_state
            try:
                module.tcsetattr(fd, module.TCSANOW, original)
            except module.error:
                pass
