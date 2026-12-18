"""Request retrieval uses a fictional publishing service and a stub provider."""

import json
import subprocess

from tests.support import WorkspaceCase


class RequestTests(WorkspaceCase):
    selection = "Sends draftOnly: true to /publish"

    def setUp(self):
        super().setUp()
        self.write(
            "editor.ts",
            """const result = await client.post(
  getPublishUrl(),
  {
    title,
    content,
    // Keep unpublished edits out of the feed.
    // This line separates the field from its URL.
    draftOnly: true,
  },
  options
);
""",
        )
        self.write(
            "settings.ts",
            'export const getPublishUrl = () =>\n  process.env.PUBLISH_URL || "https://example.org/publish";',
        )
        self.write("routes.ts", 'app.get("/publish", preview);\napp.post("/publish", publish);')
        self.write(
            "handler.ts",
            """export async function publish(req, res) {
  const body = req.body;
  return processArticle(body);
}
""",
        )
        self.write(
            "service.ts",
            """export function processArticle(req) {
  const mode = ["draft", "public"].includes(req.mode);
  return writeArticle({
    draftOnly: req.draftOnly === true,
  });
}
""",
        )
        self.write("storage.ts", "if (draftOnly) {\n  return saveDraft();\n}")
        self.write("tests/mirror.ts", 'app.post("/publish", fakePublish);')
        self.write("secret.ts", 'app.post("/publish", privateHandler);')
        self.write(
            "not_safe.ts", 'const password = "syntheticpassword";\napp.post("/publish", other);'
        )
        (self.root / "untracked.ts").write_text('app.post("/publish", unrelated);')

    def write(self, name, source):
        path = self.root / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(source)
        subprocess.run(["git", "-C", str(self.root), "add", name], check=True)

    def test_find_caller_route_forwarding_and_guard_without_filename_bias(self):
        for focus in ("", "| editor.ts | Sends draftOnly: true to /publish |"):
            self.state.repo.refresh()
            blocks = self.state.repo.search(
                self.selection, "Which API? How does the flag affect it?", focus
            )
            self.assertEqual(
                [b["path"] for b in blocks],
                ["editor.ts", "settings.ts", "routes.ts", "handler.ts", "service.ts", "storage.ts"],
            )
            source = "\n".join(b["lines"] for b in blocks)
            for expected in (
                "client.post(",
                "getPublishUrl()",
                "draftOnly: true",
                "PUBLISH_URL",
                'post("/publish", publish)',
                "req.body",
                "processArticle(body)",
                '"draft", "public"',
                "req.draftOnly === true",
                "saveDraft()",
            ):
                self.assertIn(expected, source)
            self.assertNotIn("preview", source)
            self.assertLessEqual(sum(len(b["lines"]) for b in blocks), 2300)

    def test_ambiguous_route_is_not_auto_linked(self):
        self.write("other.ts", 'router.post("/publish", testPublish);')
        blocks = self.draft(quote=self.selection).fields["code_now"]
        paths = {b["path"] for b in blocks}
        self.assertFalse({"routes.ts", "other.ts", "handler.ts"} & paths)
        self.assertIn("editor.ts", paths)

    def test_unrelated_api_with_shared_field_does_not_pick_a_caller(self):
        self.write("also.ts", 'await client.post("/preview", { draftOnly: true });')
        blocks = self.draft(quote="How is draftOnly sent to the API?").fields["code_now"]
        self.assertLessEqual(len(blocks), 2)
        self.assertNotIn("handler.ts", {b["path"] for b in blocks})

    def test_request_budget_for_long_body(self):
        self.write(
            "editor.ts",
            'client.post("/publish", {\n'
            + ("  // " + "a" * 120 + "\n") * 13
            + "  draftOnly: true,\n});",
        )
        self.write(
            "storage.ts", ("if (draftOnly) {\n" + ("  log('" + "b" * 250 + "');\n") * 4 + "}\n") * 3
        )
        blocks = self.draft(quote=self.selection).fields["code_now"]
        self.assertIn('client.post("/publish"', blocks[0]["lines"])
        self.assertIn("draftOnly: true", blocks[0]["lines"])
        self.assertLessEqual(sum(len(b["lines"]) for b in blocks), 2300)

    def test_reuse_review_and_source_opt_out(self):
        draft = self.draft(quote=self.selection)
        self.state.send(draft)
        same = self.draft("Which API?", quote=self.selection)
        self.assertEqual(json.loads(same.payload)["replace_changed_fields"], {})
        (self.root / "storage.ts").write_text("if (draftOnly) return hold();")
        updated = self.draft(quote=self.selection)
        self.assertIn("hold()", updated.payload)
        self.assertTrue(self.state.needs_review(updated))
        self.assertNotIn("code_now", self.draft(quote=self.selection, code=False).fields)
        unrelated = self.draft(quote="A draftOnly cache key")
        self.assertLessEqual(len(unrelated.fields["code_now"]), 2)
