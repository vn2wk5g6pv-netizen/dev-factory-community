"""Bound check output and stop real subprocesses without Docker."""

import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
import unittest
from unittest.mock import patch

from dfcommunity import checks


class CheckTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)

    def run_child(self, code):
        return checks.check_command(self.work, [sys.executable, '-c', code])

    def test_exit_status_and_merged_output(self):
        for code in (0, 7):
            with self.subTest(code=code):
                result = self.run_child(
                    'import os, sys; os.write(1, b"stdout\\n"); '
                    f'os.write(2, b"stderr\\n"); sys.exit({code})')
                self.assertEqual(result, (code == 0, 'stdout\nstderr\n'))

    def test_tail_stays_bounded_after_decoding_invalid_utf8(self):
        with patch.object(checks, 'TAIL_BYTES', 8192):
            ok, output = self.run_child(
                'import os; os.write(1, b"\\xff" * 20000 + b"\\nlast line\\n")')
        self.assertTrue(ok)
        self.assertLessEqual(len(output.encode('utf-8')), 8192)
        self.assertTrue(output.endswith('\nlast line\n'))
        self.assertIn('\ufffd', output)

    def test_output_limit_stops_writer_before_it_continues(self):
        with patch.object(checks, 'MAX_CHECK_OUTPUT', 32768):
            ok, output = self.run_child(
                'import os, time; from pathlib import Path; '
                'Path("pid").write_text(str(os.getpid())); '
                'os.write(1, b"a" * 32768); os.write(2, b"b" * 32768); '
                'time.sleep(0.8); Path("continued").touch()')
        self.assertFalse(ok)
        self.assertIn('output exceeded 32768 bytes', output)
        self.assertLessEqual(len(output.encode('utf-8')), 8192)
        self.assertFalse((self.work / 'continued').exists())
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.work / 'pid').read_text()), 0)

    def test_exact_output_limit_is_allowed(self):
        with patch.object(checks, 'MAX_CHECK_OUTPUT', 32768):
            ok, output = self.run_child('import os; os.write(1, b"x" * 32768)')
        self.assertTrue(ok)
        self.assertEqual(output, 'x' * 8192)

    def test_timeout_stops_parent_and_grandchild(self):
        grandchild = (
            'import time; from pathlib import Path; time.sleep(0.6); '
            'Path("grandchild-survived").touch(); time.sleep(2)')
        parent = (
            'import os, subprocess, sys, time; from pathlib import Path; '
            f'p = subprocess.Popen([sys.executable, "-c", {grandchild!r}]); '
            'Path("pids").write_text(f"{os.getpid()} {p.pid}"); '
            'print("ready", flush=True); time.sleep(1)')
        try:
            with patch.object(checks, 'CHECK_TIMEOUT', 0.25):
                with self.assertRaises(subprocess.TimeoutExpired) as error:
                    self.run_child(parent)
            self.assertEqual(error.exception.timeout, 0.25)
            self.assertTrue((self.work / 'pids').exists())
            pid, _ = map(int, (self.work / 'pids').read_text().split())
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)
            sleep(0.6)
            self.assertFalse((self.work / 'grandchild-survived').exists())
        finally:
            if (self.work / 'pids').exists():
                _, child = map(int, (self.work / 'pids').read_text().split())
                try:
                    os.kill(child, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_closed_output_does_not_remove_timeout(self):
        with patch.object(checks, 'CHECK_TIMEOUT', 0.1):
            with self.assertRaises(subprocess.TimeoutExpired):
                self.run_child('import os, time; os.close(1); os.close(2); time.sleep(0.8)')
