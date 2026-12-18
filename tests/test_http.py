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

    def add_result_path(self):
        self.write(
            "editor.ts",
            """export async function submitArticle(article) {
  const result = await client.post(getPublishUrl(), {draftOnly: true});
  if (result.status !== "ok") return review(result);
  const denied = publishingGuard(result);
  if (denied) return review(result);
}
export function checkArticle(result) {
  const denied = publishingGuard(result);
  if (denied) return review(result);
}
""",
        )
        self.write(
            "policy.ts",
            """export function publishingGuard(result) {
  if (result.draftOnly && !result.author) return "missing author";
}
export const review = (result) =>
  response(200, {
    status: "needs_review",
  });
""",
        )
        self.write(
            "actions.ts",
            """export async function editorRoutes(app) {
  app.post("/editor", submitArticle);
  app.get("/editor/:id", checkArticle);
}
""",
        )
        self.write(
            "routes.ts",
            """export async function publicRoutes(app) {
  app.post("/publish", publish);
}
""",
        )
        self.write("app.ts", "app.register(editorRoutes);\napp.register(publicRoutes);")
        self.write(
            "storage.ts",
            """export function writeArticle(options) {
  let mode = options.mode || "draft";
  if (draftOnly) {
    if (restricted) throw new Error("restricted");
  }
  if (mode === "blocked") {
    const fallbackMode = modes[0];
    mode = fallbackMode;
  }
}
""",
        )
        self.write(
            "jobs.ts",
            """async function saveState(result) {
  await store({
    status: "failed",
  });
}
export function submitJob(req) {
  return writeArticle({
    draftOnly: req.draftOnly === true,
  });
}
export async function runJob(req) {
  try {
    const article = await submitJob(req);
  } catch (err) {
    await saveState({ kind: "failed", error: err.message });
  }
}
""",
        )
        # Keep exactly one forwarding function in this scenario.
        self.write("service.ts", "const defaultMode = 'draft';")

    def test_outcome_is_optional_and_tracks_both_sides(self):
        self.add_result_path()
        plain = self.draft(quote=self.selection)
        self.assertNotIn("outcome_candidates", plain.fields)
        self.assertNotIn("needs_review", plain.payload)
        self.assertGreater(plain.outcome_chars, 0)
        trace = self.state.prepare(self.selection, "Why?", "claude", True, trace=True)
        self.assertEqual(trace.fields["code_now"], plain.fields["code_now"])
        extra = trace.fields["outcome_candidates"]
        self.assertEqual(trace.outcome_chars, sum(len(b["lines"]) for b in extra))
        self.assertLessEqual(trace.outcome_chars, 2300)
        self.assertLessEqual(len(extra), 7)
        text = "\n".join(b["lines"] for b in extra)
        full = text + "\n" + "\n".join(b["lines"] for b in trace.fields["code_now"])
        self.assertEqual(full.count("draftOnly &&"), 1)
        for expected in (
            "needs_review",
            "register(publicRoutes)",
            "register(editorRoutes)",
            '"/editor"',
            '"/editor/:id"',
            "mode = fallbackMode",
            'status: "failed"',
            "catch (err)",
        ):
            self.assertIn(expected, text)
        self.assertEqual(text.count("publishingGuard(result);"), 2)
        self.assertNotIn("privateHandler", text)

    def test_outcome_delta_review_and_source_off(self):
        self.add_result_path()

        def ask(trace, source=True):
            return self.state.prepare(self.selection, "Why?", "claude", source, trace=trace)

        self.state.send(ask(False))
        extended = ask(True)
        self.assertTrue(extended.reuse)
        self.assertEqual(
            list(json.loads(extended.payload)["replace_changed_fields"]), ["outcome_candidates"]
        )
        self.assertTrue(self.state.needs_review(extended))
        self.state.send(extended)
        self.assertEqual(json.loads(ask(True).payload)["replace_changed_fields"], {})
        self.assertIsNone(
            json.loads(ask(False).payload)["replace_changed_fields"]["outcome_candidates"]
        )
        off = ask(True, False)
        self.assertNotIn("code_now", off.fields)
        self.assertNotIn("outcome_candidates", off.fields)
        self.assertFalse(off.reuse)
        self.assertEqual(off.outcome_chars, 0)
        (self.root / "policy.ts").write_text(
            (self.root / "policy.ts").read_text().replace("needs_review", "queued")
        )
        changed = ask(True)
        self.assertIn("queued", changed.payload)
        self.assertTrue(self.state.needs_review(changed))
