import unittest

from sidenote.desktop.demo import DEMO
from sidenote.desktop.markdown import markdown_runs, render, tags, theme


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
