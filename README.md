# Vanta

**A lightweight, non-modal terminal text editor.**

Vanta is a small keyboard-driven text editor built with Python and the standard
`curses` library. Its goal is to make terminal editing approachable while
keeping the codebase modular and easy to understand.

> **Project status:** Early development. File opening, basic editing, saving,
> Save As, search primitives, and buffer history are under active development.

## Features

- Non-modal text editing
- Open an existing text file or create a new one
- Save with `Ctrl+S` and Save As with `F2`
- Confirm before discarding unsaved changes
- Line-based text buffer with insert, delete, and line-join operations
- Undo and redo support in the buffer API
- Text search helpers in the buffer API
- Horizontal and vertical scrolling
- Basic syntax highlighting for Python, C-like languages, shell, and JSON
- Four-column Tab indentation using spaces
- UTF-8 file input and output
- Atomic file saves to reduce the risk of partially written files

## Requirements

- Python 3.10 or newer
- A terminal that supports `curses`

On most Linux systems, `curses` is included with Python. Some minimal Python
installations may require the platform's curses development package.

## Run from source

```bash
git clone https://github.com/K1AN-M4R/Vanta.git
cd Vanta
python3 -m vanta [path/to/file.txt]
```

To display the current version:

```bash
python3 -m vanta --version
```

## Install locally

```bash
python3 -m pip install .
```

This installs the `vanta` command when the build environment can access the
required build dependency.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+S` | Save the current file |
| `F2` | Save As |
| `Ctrl+Q` | Quit; asks before discarding unsaved changes |
| Arrow keys | Move the cursor |
| `Home` / `End` | Move to the start / end of a line |
| `Page Up` / `Page Down` | Move approximately ten lines |
| `Tab` | Indent to the next four-column stop using spaces |
| `Backspace` / `Delete` | Delete text |

## Run tests

```bash
python3 -m unittest discover -s tests -v
```

## Project layout

```text
Vanta/
├── pyproject.toml
├── README.md
├── tests/
│   ├── test_buffer.py
│   ├── test_editor.py
│   └── test_syntax.py
└── vanta/
    ├── __init__.py
    ├── __main__.py
    ├── features/
    │   └── syntax.py
    └── core/
        ├── buffer.py
        ├── cursor.py
        └── editor.py
```

- `core/buffer.py` stores document text and implements editing, history,
  searching, and file persistence.
- `core/editor.py` coordinates keyboard input, cursor movement, rendering,
  syntax highlighting, and file-management workflows.
- `features/syntax.py` detects basic syntax tokens without external dependencies.
- `__main__.py` provides the command-line entry point.

## Development notes

Vanta is intentionally dependency-light. Keep document logic in `TextBuffer`
and terminal-specific behavior in `VantaEditor`. Add tests for buffer behavior
when changing editing or persistence code.

## License

No license has been selected yet. Until one is added, do not assume that the
project is available for redistribution or reuse.
