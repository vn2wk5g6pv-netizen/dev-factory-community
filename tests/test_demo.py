import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dfcommunity import demo


class DemoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)

    def git(self, *args, stdin=None):
        return subprocess.run(
            ["git", *args], cwd=self.path, text=True, input=stdin,
            capture_output=True, check=True,
        ).stdout

    def check_candidate(self, attempt):
        demo.init(self.path)
        self.git("apply", "--index", "-", stdin=demo.propose(attempt))
        self.assertEqual(self.git("diff", "--cached", "--name-only").splitlines(), demo.ALLOWED)
        check = subprocess.run(demo.CHECK, cwd=self.path, text=True, capture_output=True)
        verdict, reason = demo.review(self.git("diff", "--cached"))
        self.assertIn("rule", reason.lower())
        return check, verdict

    def test_first_patch_fails_only_the_sign_case(self):
        check, verdict = self.check_candidate(1)
        self.assertNotEqual(check.returncode, 0)
        self.assertIn("FAILED (failures=1)", check.stderr)
        self.assertIn("'0-7' != '-07'", check.stderr)
        self.assertFalse(verdict)

    def test_second_patch_passes_and_keeps_test_files_unchanged(self):
        check, verdict = self.check_candidate(2)
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertTrue(verdict)
        self.assertEqual(self.git("status", "--porcelain"), "M  padding.py\n")

    def test_init_ignores_external_git_config_and_refuses_to_overwrite(self):
        with patch.dict(os.environ, {"GIT_CONFIG_COUNT": "bad", "GIT_DIR": "wrong.git"}):
            demo.init(self.path)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("remote"), "")
        with self.assertRaises(ValueError):
            demo.init(self.path)
