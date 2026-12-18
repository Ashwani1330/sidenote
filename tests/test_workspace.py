"""Workspace authorization, observation and transport using a disposable CLI."""

import json
import subprocess
from unittest.mock import patch

from tests.support import WorkspaceCase, claude


class WorkspaceTests(WorkspaceCase):
    def agent(self, question="Why?", quote=None):
        return self.state.prepare(quote or self.quote, question, "claude", True, investigate=True)

    def test_tool_use_is_separate_and_does_not_require_local_ranking(self):
        before = self.log.read_bytes()
        with patch.object(self.state.repo, "lookup", side_effect=AssertionError):
            draft = self.agent()
            self.assertIn("Why cache?", draft.payload)
            self.assertNotIn("function cacheKey", draft.payload)
            self.assertTrue(self.state.needs_review(draft))
            self.assertIsNone(self.state.driver.proc)
            self.assertIn("function cacheKey", self.state.send(draft))
            self.assertEqual(self.state.driver.tools, {"Grep": 1, "Read": 1})
            proc = self.state.driver.proc
            self.source.write_text("function cacheKey() { return 'unsaved-in-git' }")
            again = self.agent("And now?")
            self.assertTrue(again.reuse)
            self.assertFalse(self.state.needs_review(again))
            self.assertEqual(json.loads(again.payload)["replace_changed_fields"], {})
            self.assertIn("unsaved-in-git", self.state.send(again))
            self.assertIs(self.state.driver.proc, proc)
            self.assertTrue(self.agent(quote=self.next_quote).reuse)
        self.assertEqual(before, self.log.read_bytes())

    def test_new_main_thread_messages_trigger_review(self):
        self.state.send(self.agent())
        with self.log.open("a") as log:
            log.write(claude("user", "Correction, the fallback is Spanish.", self.root))
        draft = self.agent("Why is that?")
        self.assertTrue(draft.reuse)
        self.assertTrue(self.state.needs_review(draft))
        change = json.loads(draft.payload)["replace_changed_fields"]
        self.assertIn("Spanish", change["conversation"]["later_messages"][-1]["text"])
        self.assertNotIn("workspace", change)

    def test_permission_boundaries(self):
        self.state.send(self.agent())
        for draft in (self.draft(), self.draft(code=False), self.draft(provider="codex")):
            self.assertFalse(draft.reuse)
            self.assertEqual(json.loads(draft.payload.splitlines()[-1])["recent_side_chat"], [])
        self.state.driver.close()
        self.assertTrue(self.state.needs_review(self.agent()))
        with self.assertRaises(ValueError):
            self.state.prepare(self.quote, "Why?", "codex", True, investigate=True)
        with self.assertRaises(ValueError):
            self.state.prepare(self.quote, "Why?", "claude", False, investigate=True)
        with self.assertRaises(ValueError):
            self.state.prepare(self.quote, "Why?", "claude", True, investigate=True, trace=True)
        draft = self.agent()
        self.state.workspace(None)
        with self.assertRaises(ValueError):
            self.agent()
        with self.assertRaisesRegex(RuntimeError, "Workspace changed"):
            self.state.send(draft)

    def test_changed_branch_and_replaced_folder_stop_a_draft(self):
        draft = self.agent()
        subprocess.run(
            ["git", "-C", str(self.root), "symbolic-ref", "HEAD", "refs/heads/next"],
            check=True,
        )
        with self.assertRaisesRegex(RuntimeError, "Workspace changed"):
            self.state.send(draft)
        self.assertIsNone(self.state.driver.proc)
        draft = self.agent()
        other = self.root.rename(self.root.with_name("replaced"))
        self.root.mkdir()
        (other / ".git").rename(self.root / ".git")
        with self.assertRaisesRegex(RuntimeError, "Workspace changed"):
            self.state.send(draft)
        self.assertIsNone(self.state.driver.proc)

    def test_unexpected_tool_set_stops_the_process(self):
        with self.assertRaisesRegex(RuntimeError, "Unexpected Claude tools"):
            self.state.send(self.agent("unsafe"))
        self.assertIsNone(self.state.driver.proc)
        self.assertFalse(self.state.history)
        self.assertFalse(self.agent().reuse)

    def test_other_parent_and_ambiguous_text(self):
        self.state.send(self.agent())
        other = self.log.with_name("other.jsonl")
        other.write_text(claude("assistant", self.quote + " in another project task", self.root))
        self.assertIsNone(self.agent())
        self.assertFalse(self.agent(quote="another project task").reuse)
