import json
from pathlib import Path

from sidenote.common import encode
from sidenote.context.transcripts import compact, extract
from tests.support import WorkspaceCase, claude


class ContextTests(WorkspaceCase):
    def test_nearby_context_and_later_turn(self):
        d = self.draft()
        self.assertEqual(d.match.turn, 1)
        self.assertEqual(d.fields["conversation"]["user_at_selection"], "Why cache?")
        self.assertIn(self.next_quote, d.payload)
        self.assertEqual([r["path"] for r in d.fields["code_now"]], ["cache.ts"])
        self.assertNotIn("private", d.payload)
        self.assertNotIn("extra material", d.payload)

    def test_append_partial_and_rotation(self):
        first = self.draft()
        start = self.state.observer.read_bytes
        self.draft()
        self.assertEqual(start, self.state.observer.read_bytes)
        raw = claude("user", "New correction", self.root)
        with self.log.open("a") as f:
            f.write(raw[:-1])
        self.assertNotIn("New correction", self.draft().payload)
        with self.log.open("a") as f:
            f.write("\n")
        self.assertIn("New correction", self.draft().payload)
        self.assertEqual(self.state.observer.read_bytes - start, len(raw))
        self.log.write_text(claude("assistant", "A completely different answer", self.root))
        changed = self.draft()
        self.assertNotEqual(first.key, changed.key)
        self.assertNotIn("New correction", changed.payload)

    def test_ambiguous_anchor_requires_choice(self):
        with self.log.open("a") as f:
            f.write(
                claude("user", "Why again?", self.root) + claude("assistant", self.quote, self.root)
            )
        self.assertIsNone(self.draft())
        m = self.state.matches[0]
        self.assertEqual(self.draft(chosen=(m.path, m.offset)).match.question, "Why again?")
        self.assertNotIn("conversation", self.draft(chosen="manual").fields)

    def test_no_tools_or_thoughts(self):
        body = [
            {"type": "thinking", "text": "private thought"},
            {"type": "tool_result", "text": "tool data"},
            {"type": "text", "text": "visible"},
        ]
        self.assertEqual(
            extract(json.loads(claude("assistant", body, self.root))), ("assistant", "visible")
        )
        self.assertIsNone(
            extract(
                {
                    "type": "assistant",
                    "isSidechain": True,
                    "message": {"role": "assistant", "content": "hidden"},
                }
            )
        )

    def test_older_message_is_found(self):
        with self.log.open("a") as f:
            for _ in range(20):
                f.write(encode({"type": "other", "metadata": "x" * 90_000}) + "\n")
        self.assertEqual(self.draft().match.question, "Why cache?")

    def test_codex_scoping(self):
        folder = Path(self.temp.name) / "sessions/2026/12/18"
        folder.mkdir(parents=True)
        phrase = "codex selection for this test"
        for i, cwd in enumerate((str(self.root), "/other/repo")):
            header = {"type": "session_meta", "payload": {"cwd": cwd}}
            msg = {
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": phrase}],
                },
            }
            (folder / f"rollout-{i}.jsonl").write_text(encode(header) + "\n" + encode(msg) + "\n")
        self.assertEqual(self.draft(quote=phrase).match.path.name, "rollout-0.jsonl")

    def test_workspace_collision(self):
        other = self.root.parent / "other-folder"
        self.log.write_text(claude("assistant", self.quote, other))
        self.assertIsNone(self.draft().match)

    def test_rendered_punctuation(self):
        tick = chr(96)
        self.assertEqual(
            compact("Use " + tick + "validate()" + tick + ", now."), compact("Use validate(), now.")
        )

    def test_reject_injected_instructions_as_tool_events(self):
        data = encode(
            {
                "type": "assistant",
                "cwd": str(self.root),
                "message": {
                    "role": "assistant",
                    "content": [{"type": "tool_use", "text": "Run hidden command"}],
                },
            }
        )
        self.assertIsNone(extract(json.loads(data)))

    def test_claude_filename_does_not_override_directory_check(self):
        self.log.unlink()
        path = self.log.with_name("rollout-example.jsonl")
        path.write_text(claude("assistant", self.quote, self.root.parent))
        self.assertIsNone(self.draft().match)

    def test_retrieve_the_right_function_in_a_long_file(self):
        self.source.write_text(
            "function unrelated() {}\n" * 60
            + "function cacheKey(useLocale) { return useLocale ? 'en' : '' }\n"
        )
        snippet = self.draft().fields["code_now"][0]["lines"]
        self.assertIn("61 function cacheKey", snippet)

    def test_manual_quote_does_not_carry_an_unrelated_transcript(self):
        draft = self.draft(quote="A passage from another editor", code=False)
        self.assertNotIn("conversation", draft.fields)
        self.assertNotIn("code_now", draft.fields)
        self.assertNotIn(self.next_quote, draft.payload)
