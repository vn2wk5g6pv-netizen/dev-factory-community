"""Offline exercise with scripted candidates, a rule-based review and real tests."""

from difflib import unified_diff
import os
from pathlib import Path
import subprocess
import sys


TITLE = "Keep the minus sign in front of zero padding"
TASK = """Fix pad(value, width) for integers. Return a string padded with zeros
to a minimum width including the minus sign. Never truncate digits.
Examples: pad(7, 3) == '007', pad(-7, 3) == '-07', pad(-123, 2) == '-123'."""
ALLOWED = ["padding.py"]
CHECK = [sys.executable, "-B", "-m", "unittest", "-v", "test_padding"]
_BASE = """def pad(value: int, width: int) -> str:
    return str(value)
"""
_TESTS = """import unittest

from padding import pad


class PaddingTest(unittest.TestCase):
    def test_positive(self):
        self.assertEqual(pad(7, 3), "007")

    def test_negative(self):
        self.assertEqual(pad(-7, 3), "-07")

    def test_zero(self):
        self.assertEqual(pad(0, 3), "000")

    def test_exact_width(self):
        self.assertEqual(pad(23, 2), "23")

    def test_no_truncation(self):
        self.assertEqual(pad(-123, 2), "-123")

    def test_zero_width(self):
        self.assertEqual(pad(9, 0), "9")
"""


def init(path: Path) -> None:
    """Create a local fixture with a repeatable commit, independent of user Git settings."""
    path.mkdir(parents=True, exist_ok=True)
    if any(path.iterdir()):
        raise ValueError("The demo needs an empty directory.")
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_DATE="2025-01-01T00:00:00Z", GIT_COMMITTER_DATE="2025-01-01T00:00:00Z")
    (path / "padding.py").write_text(_BASE, encoding="utf-8", newline="\n")
    (path / "test_padding.py").write_text(_TESTS, encoding="utf-8", newline="\n")
    for args in (
        ["init", "-q", "--template=", "-b", "main"],
        ["add", "padding.py", "test_padding.py"],
        ["-c", "user.name=Dev Factory Demo", "-c", "user.email=demo@example.invalid",
         "commit", "-qm", "Reproduce missing zero padding"],
    ):
        subprocess.run(["git", *args], cwd=path, env=env, check=True)


def propose(attempt: int) -> str:
    """Generate each scripted candidate against the same baseline."""
    suffix = '.rjust(width, "0")' if attempt == 1 else ".zfill(width)"
    candidate = _BASE.rstrip() + suffix + "\n"
    return "".join(unified_diff(
        _BASE.splitlines(True), candidate.splitlines(True), "a/padding.py", "b/padding.py"
    ))


def review(diff: str) -> tuple[bool, str]:
    """The offline reviewer recognizes one sign-aware idiom, without executing the patch."""
    if "+    return str(value).zfill(width)" in diff.splitlines():
        return True, "Demo rule passed. str.zfill inserts zeros after the minus sign."
    return False, "Demo rule failed. Use sign-aware padding so -7 becomes -07 at width 3."
