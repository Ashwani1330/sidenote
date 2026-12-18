import unittest
from unittest.mock import patch

from sidenote.desktop.demo import DEMO
from sidenote.desktop.markdown import highlighted, markdown_runs, render, tags, theme


class MarkdownTests(unittest.TestCase):
    def test_markdown(self):
        parts = list(markdown_runs(DEMO))
        flat = "".join(x for x, t in parts)
        self.assertNotIn("**", flat)
        self.assertNotIn(chr(96), flat)
        self.assertIn("Bonjour", flat)
        self.assertIn("•", flat)
        self.assertIn(("article:42", ("inline",)), parts)
        self.assertTrue(any("block" in tags and "def article_key" in text for text, tags in parts))

    def test_short_table_aligns_columns_and_keeps_inline_code(self):
        parts = list(
            markdown_runs("| Key | Name |\n|---|---|\n| `a` | English |\n| `bb` | French |")
        )
        lines = "".join(text for text, _ in parts).splitlines()
        self.assertEqual(lines[0].index("Name"), lines[1].index("English"))
        self.assertEqual(lines[1].index("English"), lines[2].index("French"))
        self.assertIn(("bb", ("table-cell", "inline")), parts)

    def test_wide_table_stacks_and_normalizes_list_markup(self):
        long_cell = "A detailed description of the cache implementation"
        parts = list(
            markdown_runs(
                f"| File | Change |\n|---|---|\n| cache.py | <ul><li>{long_cell}</li></ul> |"
            )
        )
        self.assertIn(("Change   ", ("column",)), parts)
        flat = "".join(text for text, _ in parts)
        self.assertIn(long_cell, flat)
        self.assertNotIn("<li>", flat)

    def test_color_is_optional_and_preserves_source(self):
        code = 'def hello():\n    return "bonjour"\n'
        self.assertEqual("".join(t for t, _ in highlighted(code, "python")), code)
        fallback = [(code, ("block",))]
        self.assertEqual(highlighted(code, "unknown-language"), fallback)
        with patch.dict("sys.modules", {"pygments.lexers": None}):
            self.assertEqual(highlighted(code, "python"), fallback)

    def test_real_gtk_buffer(self):
        try:
            import gi
        except ImportError:
            self.skipTest("GTK bindings not installed")
        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk

        style = Gtk.CssProvider()
        errors = []
        style.connect("parsing-error", lambda a, b, c: errors.append(str(c)))
        style.load_from_string(theme())
        self.assertFalse(errors)
        b = Gtk.TextBuffer()
        tags(b)
        render(b, DEMO)
        self.assertIn("Test it", b.get_text(*b.get_bounds(), False))
