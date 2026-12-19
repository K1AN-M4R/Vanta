"""Tests for Vanta's lightweight syntax highlighter."""

import unittest

from vanta.features.syntax import SyntaxHighlighter


class SyntaxHighlighterTests(unittest.TestCase):
    def test_detects_python_language(self):
        self.assertEqual(SyntaxHighlighter("main.py").language, "python")

    def test_highlights_python_keywords_strings_comments_and_numbers(self):
        highlighter = SyntaxHighlighter("main.py")
        line = 'print("hello", 42)  # greeting'
        styles = {style for _, _, style in highlighter.highlight_line(line)}
        self.assertTrue({"builtin", "string", "number", "comment"}.issubset(styles))

    def test_highlights_python_keyword(self):
        spans = SyntaxHighlighter("main.py").highlight_line("if value:")
        self.assertIn((0, 2, "keyword"), spans)

    def test_highlights_c_like_keywords_and_strings(self):
        spans = SyntaxHighlighter("main.c").highlight_line('int main() { return "ok"; }')
        styles = {style for _, _, style in spans}
        self.assertIn("keyword", styles)
        self.assertIn("string", styles)

    def test_plain_text_has_no_highlighting(self):
        self.assertEqual(SyntaxHighlighter("notes.txt").highlight_line("hello"), [])


if __name__ == "__main__":
    unittest.main()
