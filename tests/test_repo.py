import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dfcommunity.repo import apply_patch, checkout


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root).decode()


def addition(path, mode="100644", line="new"):
    return (f"diff --git a/{path} b/{path}\nnew file mode {mode}\n"
            f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n+{line}\n")


EDIT = "--- a/demo.py\n+++ b/demo.py\n@@ -1 +1 @@\n-old\n+fixed\n"


class RepoTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "sample repo"
        self.source.mkdir()
        git(self.source, "init", "-q")
        (self.source / "demo.py").write_text("old\n")
        git(self.source, "add", "demo.py")
        git(self.source, "-c", "user.name=Test", "-c", "user.email=test@example.org",
            "commit", "-qm", "base")

    def test_detached_snapshot_and_canonical_patch(self):
        git(self.source, "checkout", "--detach", "-q")
        expected = git(self.source, "rev-parse", "HEAD").strip()
        with checkout(self.source) as (work, base):
            self.assertEqual(base, expected)
            self.assertEqual(git(work, "rev-parse", "HEAD").strip(), base)
            self.assertEqual(git(work, "rev-parse", "--abbrev-ref", "HEAD").strip(), "HEAD")
            self.assertEqual(git(work, "remote"), "")
            objects = [p for p in (work / ".git/objects").rglob("*") if p.is_file()]
            self.assertTrue(objects)
            self.assertTrue(all(p.stat().st_nlink == 1 for p in objects))
            diff = apply_patch(work, EDIT + addition("src/new name.py"),
                               ["demo.py", "src/new name.py"])
            self.assertEqual(diff, git(work, "diff", "--cached", "HEAD"))
            self.assertEqual((work / "src/new name.py").read_text(), "new\n")
            self.assertEqual((work / "demo.py").read_text(), "fixed\n")
            self.assertEqual(git(work, "diff"), "")
        self.assertFalse(work.exists())
        self.assertEqual((self.source / "demo.py").read_text(), "old\n")
        self.assertEqual(git(self.source, "status", "--porcelain"), "")

    def test_dirty_source(self):
        (self.source / "unknown").touch()
        for stage in (False, True):
            if stage:
                git(self.source, "add", "unknown")
            with self.assertRaisesRegex(ValueError, "clean"):
                with checkout(self.source):
                    self.fail("accepted dirty repository")

    def test_file_git_marks_binary(self):
        (self.source / ".gitattributes").write_text("demo.py -diff\n")
        git(self.source, "add", ".gitattributes")
        git(self.source, "-c", "user.name=Test", "-c", "user.email=test@example.org",
            "commit", "-qm", "mark binary")
        with checkout(self.source) as (work, _):
            with self.assertRaisesRegex(ValueError, "Binary"):
                apply_patch(work, EDIT, ["demo.py"])
            self.assertEqual(git(work, "status", "--porcelain"), "")

    def test_reject_unapproved_changes_before_writing(self):
        cases = [
            (EDIT + addition("extra"), ["demo.py"]),
            (EDIT, ["*.py"]),
            (addition(".GiTHub/actions/job"), [".GiTHub/actions/job"]),
            (addition(".git/config"), [".git/config"]),
            (addition("../outside"), ["../outside"]),
            (addition("link", "120000"), ["link"]),
            (addition("ref", "160000", "Subproject commit " + "1" * 40), ["ref"]),
            (addition("binary", line="zero\x00byte"), ["binary"]),
            ("--- a/demo.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-old\n", ["demo.py"]),
            ("not a patch", ["demo.py"]),
        ]
        for change, allowed in cases:
            with self.subTest(allowed=allowed), checkout(self.source) as (work, _):
                with self.assertRaises(ValueError):
                    apply_patch(work, change, allowed)
                self.assertEqual(git(work, "status", "--porcelain"), "")
                self.assertFalse((work.parent / "outside").exists())

    def test_git_environment_does_not_target_original_index(self):
        with checkout(self.source) as (work, _):
            with patch.dict(os.environ, GIT_DIR=str(self.source / ".git"),
                            GIT_WORK_TREE=str(self.source)):
                apply_patch(work, EDIT, ["demo.py"])
            self.assertEqual(git(self.source, "status", "--porcelain"), "")
