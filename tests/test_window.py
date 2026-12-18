"""Optional integration test, run under a real display or xvfb-run."""

import time
from unittest.mock import patch

from tests.support import WorkspaceCase


class WindowTests(WorkspaceCase):
    def test_review_send_followup_and_reset(self):
        try:
            import gi
        except ImportError:
            self.skipTest("GTK bindings not installed")
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        from gi.repository import Gdk, Gio, GLib, Gtk

        if Gdk.Display.get_default() is None:
            self.skipTest("No GTK display")
        from sidenote.desktop.window import Window, value

        app = Gtk.Application(
            application_id="io.sidenote.Tests", flags=Gio.ApplicationFlags.NON_UNIQUE
        )
        app.register()
        window = Window(app, self.state)
        self.addCleanup(window.win.destroy)
        self.addCleanup(window.finish)

        def wait_for(predicate):
            loop = GLib.MainContext.default()
            limit = time.monotonic() + 6
            while time.monotonic() < limit:
                loop.iteration(False)
                if predicate():
                    return
                time.sleep(0.005)
            self.fail(f"Window timed out. {window.status.get_text()} {window.info.get_text()}")

        from sidenote.desktop.demo import EXAMPLE, QUESTION

        with patch("sidenote.desktop.window.read_clipboard") as clipboard:
            window.show({"example": True})
            wait_for(lambda: window.draft is not None)
            clipboard.assert_not_called()
            self.assertEqual(value(window.excerpt), EXAMPLE)
            self.assertIn(QUESTION, value(window.transcript))
            self.assertIn("Offline example", value(window.transcript))
            self.assertEqual(value(window.entry), "")
            self.assertTrue(window.copy.get_visible())
            self.assertFalse(window.code.get_visible())
            self.assertFalse(window.history())

        with patch("sidenote.desktop.window.read_clipboard", return_value=self.quote):
            window.show({"workspace": str(self.root), "provider": "claude"})
            wait_for(lambda: window.draft is not None)
            self.assertTrue(window.code.get_visible())
            self.assertFalse(window.copy.get_visible())
            self.assertIn("demo", window.project.get_text())
            window.entry.get_buffer().set_text("Why?")
            window.ask()
            wait_for(lambda: window.reviewing)
            self.assertEqual(window.send.get_label(), "Send")
            self.assertIn("cache.ts", value(window.transcript))
            self.assertIn("What if the language is missing?", value(window.transcript))
            self.assertEqual(len(window.history()), 0)
            window.ask()
            wait_for(lambda: not window.busy)
            self.assertIn("turn 1", value(window.transcript))
            self.assertNotIn(self.quote, value(window.transcript))
            self.assertTrue(window.copy.get_visible())
            self.assertEqual(window.prompt.get_text(), "Ask a follow-up…")
            window.entry.get_buffer().set_text("Show an example")
            window.ask()
            wait_for(lambda: not window.busy)
            self.assertIn("turn 2", value(window.transcript))
            window.reset.emit("clicked")
            wait_for(lambda: window.draft is not None)
            self.assertFalse(window.history())
            window.detach.emit("clicked")
            wait_for(lambda: window.draft is not None)
            self.assertIsNone(self.state.repo)
            self.assertFalse(window.code.get_visible())
            self.assertEqual(value(window.excerpt), self.quote)
