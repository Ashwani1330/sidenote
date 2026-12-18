"""All installation checks use a disposable HOME and a fake niri executable."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from sidenote.desktop import niri


class NiriTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cfg = self.root / ".config/niri/config.kdl"
        self.cfg.parent.mkdir(parents=True)
        self.initial = 'include "./keybinds.kdl"\n'
        self.cfg.write_text(self.initial)
        self.target = self.root / ".local/bin/sidenote"
        self.validator = self.root / "niri"
        self.validator.write_text('#!/bin/sh\n[ "$1" = validate ] && [ -f "$3" ]\n')
        self.validator.chmod(0o700)
        changed = patch.dict(
            os.environ,
            {
                "HOME": str(self.root),
                "XDG_CONFIG_HOME": str(self.root / ".config"),
                "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
                "PYTHONPATH": "",
            },
        )
        changed.start()
        self.addCleanup(changed.stop)

    def test_standalone_reinstall_and_remove(self):
        niri.configure()
        self.assertTrue(niri.managed(self.target.read_bytes()))
        with ZipFile(self.target) as z:
            self.assertIn("sidenote/desktop/theme.css", z.namelist())
            self.assertIn("sidenote/desktop/window.py", z.namelist())

        def run(option):
            return subprocess.check_output([self.target, option], cwd=self.root, text=True)

        self.assertIn("--probe", run("--help"))
        run("--install")
        self.assertEqual(self.cfg.read_text().count(niri.START), 1)
        run("--uninstall")
        self.assertFalse(self.target.exists())
        self.assertEqual(self.cfg.read_text(), self.initial)

    def test_bad_config_is_never_installed(self):
        self.validator.write_text("#!/bin/sh\nexit 1\n")
        with self.assertRaises(subprocess.CalledProcessError):
            niri.configure()
        self.assertFalse(self.target.exists())
        self.assertEqual(self.cfg.read_text(), self.initial)

    def test_refuse_modified_launcher(self):
        self.target.parent.mkdir(parents=True)
        data = niri.launcher() + b"modified"
        self.target.write_bytes(data)
        with self.assertRaises(ValueError):
            niri.configure()
        self.assertEqual(self.target.read_bytes(), data)
        self.assertEqual(self.cfg.read_text(), self.initial)

    def test_unpaired_markers(self):
        with self.assertRaises(ValueError):
            niri.config_text(self.initial + niri.START, remove=True)
