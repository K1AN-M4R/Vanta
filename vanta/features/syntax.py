"""Lightweight, dependency-free syntax highlighting for Vanta.

The highlighter returns character ranges and semantic token names. The UI is
responsible for translating those names into terminal colors.
"""

from __future__ import annotations

import builtins
import io
import keyword
import re
import tokenize
from pathlib import Path


# File extensions are intentionally mapped to a small set of lexer families.
_EXTENSION_LANGUAGES = {
    ".py": "python",
    ".pyw": "python",
    ".js": "c-like",
    ".jsx": "c-like",
    ".ts": "c-like",
    ".tsx": "c-like",
    ".c": "c-like",
    ".h": "c-like",
    ".cc": "c-like",
    ".cpp": "c-like",
    ".hpp": "c-like",
    ".java": "c-like",
    ".rs": "c-like",
    ".go": "c-like",
    ".sh": "shell",
    ".bash": "shell",
    ".json": "json",
}

_C_LIKE_KEYWORDS = set("""
  break case catch class const continue default do else enum export extends
  false finally for from function if import in instanceof let new null return
  static super switch this throw true try typeof var void while yield async await
  auto bool char double extern float int long register short signed sizeof struct
  typedef union unsigned volatile public private protected package interface
  implements abstract final native synchronized throws
  fn impl mod pub use crate self mut match loop move where trait
  func defer go map chan select range type
""".split())

_SHELL_KEYWORDS = set("""
  if then else elif fi for while do done case esac in function select until
  time coproc
""".split())

_JSON_KEYWORDS = {"true", "false", "null"}

_TOKEN_PATTERN = re.compile(
    r"(?P<comment>//.*|#.*)"
    r"|(?P<string>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)"
    r"|(?P<number>\b(?:0[xX][\da-fA-F]+|0[bB][01]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\b)"
    r"|(?P<identifier>[A-Za-z_$][\w$]*)"
    r"|(?P<operator>[-+*/%=<>!&|^~?:.,;()\[\]{}]+)"
)


class SyntaxHighlighter:
    """Detect basic syntax tokens without changing the underlying text."""

    def __init__(self, filename: str | Path | None = None) -> None:
        self.language = self.language_for(filename)

    @staticmethod
    def language_for(filename: str | Path | None) -> str:
        """Return the lexer family inferred from a file extension."""
        if filename is None:
            return "plain"
        return _EXTENSION_LANGUAGES.get(Path(filename).suffix.lower(), "plain")

    def highlight_line(self, line: str) -> list[tuple[int, int, str]]:
        """Return ``(start, end, style)`` ranges for one line of source text."""
        if not line or self.language == "plain":
            return []

        if self.language == "python":
            return self._highlight_python(line)

        return self._highlight_pattern(line)

    def _highlight_python(self, line: str) -> list[tuple[int, int, str]]:
        """Use Python's tokenizer for accurate basic Python token classes."""
        result: list[tuple[int, int, str]] = []
        try:
            tokens = tokenize.generate_tokens(io.StringIO(line).readline)
            for token in tokens:
                start = token.start[1]
                end = token.end[1]
                if end <= start:
                    continue

                style = None
                if token.type == tokenize.COMMENT:
                    style = "comment"
                elif token.type == tokenize.STRING:
                    style = "string"
                elif token.type == tokenize.NUMBER:
                    style = "number"
                elif token.type == tokenize.OP:
                    style = "operator"
                elif token.type == tokenize.NAME:
                    if keyword.iskeyword(token.string):
                        style = "keyword"
                    elif token.string in dir(builtins):
                        style = "builtin"
                    elif token.string in {"True", "False", "None"}:
                        style = "keyword"

                if style:
                    result.append((start, min(end, len(line)), style))
        except (tokenize.TokenError, IndentationError):
            # Incomplete input is normal while the user is typing.
            return result
        return result

    def _highlight_pattern(self, line: str) -> list[tuple[int, int, str]]:
        """Highlight common tokens in C-like, shell, and JSON files."""
        result: list[tuple[int, int, str]] = []
        keywords = {
            "c-like": _C_LIKE_KEYWORDS,
            "shell": _SHELL_KEYWORDS,
            "json": _JSON_KEYWORDS,
        }.get(self.language, set())

        for match in _TOKEN_PATTERN.finditer(line):
            kind = match.lastgroup
            value = match.group()
            style = None

            if kind == "comment":
                # '#' starts comments only in shell; '//' is used elsewhere.
                if value.startswith("//") or self.language == "shell":
                    style = "comment"
            elif kind == "string":
                style = "string"
            elif kind == "number":
                style = "number"
            elif kind == "identifier" and value in keywords:
                style = "keyword"
            elif kind == "operator":
                style = "operator"

            if style:
                result.append((match.start(), match.end(), style))

        return result
