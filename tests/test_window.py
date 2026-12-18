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

        with patch("sidenote.desktop.window.read_clipboard", return_value=self.quote):
            window.show({"workspace": str(self.root), "provider": "claude"})
            wait_for(lambda: window.draft is not None)
            window.entry.get_buffer().set_text("Why?")
            window.ask()
            wait_for(lambda: window.reviewing)
            self.assertTrue("cache.ts" in value(window.transcript))
            self.assertEqual(len(window.history()), 0)
            window.ask()
            wait_for(lambda: not window.busy)
            self.assertIn("turn 1", value(window.transcript))
            window.entry.get_buffer().set_text("Show an example")
            window.ask()
            wait_for(lambda: not window.busy)
            self.assertIn("turn 2", value(window.transcript))
            window.reset_chat()
            self.assertFalse(window.history())
