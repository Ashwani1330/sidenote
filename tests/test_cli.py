"""Entry points and public examples work without reading a user's workspace."""

import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from sidenote import cli
from tests.support import WorkspaceCase

ROOT = Path(__file__).resolve().parents[1]


class CLITests(WorkspaceCase):
    def test_probe_never_sends_or_opens_a_window(self):
        buf = io.StringIO()
        with (
            patch.object(cli, "launch") as gui,
            patch.object(cli.SideChat, "send") as send,
            redirect_stdout(buf),
        ):
            self.assertEqual(cli.main(["--probe", self.quote, "-w", str(self.root)]), 0)
        result = json.loads(buf.getvalue())
        self.assertEqual(result["matches"], 1)
        self.assertEqual(result["files"], ["cache.ts"])
        self.assertFalse(result["sent"])
        self.assertNotIn(self.quote, buf.getvalue())
        send.assert_not_called()
        gui.assert_not_called()

    def test_probe_requires_specific_workspace(self):
        for argv in (["--probe", "text"], ["--probe", "text", "-w", "/"]):
            with self.assertRaises(SystemExit) as error, redirect_stderr(io.StringIO()):
                cli.main(argv)
            self.assertEqual(error.exception.code, 2)


class TraceTest(unittest.TestCase):
    def test_synthetic_example(self):
        trace = json.loads(
            subprocess.check_output([sys.executable, ROOT / "examples/trace.py"], cwd=ROOT)
        )
        self.assertEqual(trace["turn"], 1)
        self.assertIn("French", trace["conversation"]["user_at_selection"])
        self.assertEqual(trace["code_now"][0]["path"], "cache.py")
        self.assertIn("article_key", trace["code_now"][0]["lines"])
        self.assertFalse(trace["sent"])

    def test_compare_reports_evidence_without_a_provider(self):
        output = subprocess.check_output([sys.executable, ROOT / "examples/compare.py"], cwd=ROOT)
        results = [json.loads(line) for line in output.splitlines()]
        self.assertEqual(len(results), 6)
        self.assertFalse(any(item["sent"] for item in results))
        self.assertEqual(results[1]["question"], results[4]["question"])
        self.assertEqual(results[1]["initial_files"], ["worker.py"])
        self.assertEqual(results[4]["initial_files"], [])
