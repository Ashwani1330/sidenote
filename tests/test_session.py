import json

from tests.support import WorkspaceCase, claude


class SessionTests(WorkspaceCase):
    def test_warm_follow_up_and_reselection(self):
        d = self.draft()
        self.assertEqual(self.state.send(d), "**turn** 1")
        self.assertEqual(self.state.driver.usage["cache_read_input_tokens"], 99)
        next_d = self.draft("Why this?")
        self.assertTrue(next_d.reuse)
        self.assertEqual(json.loads(next_d.payload)["replace_changed_fields"], {})
        self.assertFalse(self.state.needs_review(next_d))
        self.assertEqual(self.state.send(next_d), "**turn** 2")
        second = self.draft(quote=self.next_quote)
        self.assertEqual(d.key, second.key)
        self.assertTrue(second.reuse)
        self.assertTrue(self.state.needs_review(second))
        self.assertEqual(self.state.send(second), "**turn** 3")
        self.assertFalse(self.draft(quote="Missing passage").reuse)
        self.assertFalse(self.draft(code=False).reuse)
        self.state.reset(d.key)
        self.assertFalse(self.draft().reuse)

    def test_changes_refresh_and_invalidate(self):
        d = self.draft()
        self.state.send(d)
        self.source.write_text('function cacheKey(useLocale) { return "new code" }')
        new = self.draft()
        self.assertIn("new code", new.payload)
        self.assertTrue(self.state.needs_review(new))
        self.state.workspace(None)
        self.assertFalse(self.state.history)
        self.assertFalse(self.draft().reuse)

    def test_provider_isolation(self):
        self.state.send(self.draft())
        other = self.draft(provider="codex")
        self.assertFalse(other.reuse)
        self.assertEqual(self.state.send(other), "history=0")
        self.assertEqual(self.state.send(self.draft(provider="codex")), "history=1")
        self.assertFalse(self.draft().reuse)

    def test_error_recovery(self):
        with self.assertRaisesRegex(RuntimeError, "test error"):
            self.state.send(self.draft("fail"))
        self.assertEqual(self.state.send(self.draft()), "**turn** 1")

    def test_abort(self):
        import threading

        timer = threading.Timer(0.25, self.state.driver.stop)
        timer.start()
        try:
            with self.assertRaisesRegex(RuntimeError, "Stopped"):
                self.state.send(self.draft("slow"))
        finally:
            timer.cancel()

    def test_context_rotation(self):
        for _ in range(8):
            self.state.send(self.draft())
        self.assertFalse(self.draft().reuse)
        self.assertEqual(self.state.send(self.draft()), "**turn** 1")

    def test_different_parent_cannot_reuse_a_session(self):
        self.state.send(self.draft())
        second = self.log.with_name("second.jsonl")
        second.write_text(claude("assistant", "Unique answer from parent two", self.root))
        other = self.draft(quote="Unique answer from parent two")
        self.assertFalse(other.reuse)
        self.assertNotIn(self.quote, other.payload)
