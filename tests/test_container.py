"""Optional integration check against a preloaded local test image."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from dfcommunity import demo
from dfcommunity.__main__ import docker_check, docker_image
from dfcommunity.pipeline import run


@unittest.skipUnless(os.environ.get('DF_TEST_IMAGE'), 'Set DF_TEST_IMAGE to run the Docker integration')
class ContainerTest(unittest.TestCase):
    def test_git_to_docker_to_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            demo.init(source)
            image = docker_image(os.environ['DF_TEST_IMAGE'])['id']
            result = run(source=source, allowed=demo.ALLOWED, title=demo.TITLE,
                         origin='fixture', mode='demo', notify=lambda _: None,
                         author=lambda work, n, feedback: demo.propose(n),
                         reviewer=lambda work, diff: demo.review(diff),
                         check=lambda work: docker_check(work, image, ['python', *demo.CHECK[1:]]))
            self.assertIn('AssertionError', result['attempts'][0]['output'])
            self.assertEqual(result['status'], 'passed', result['attempts'][-1]['output'])

    def test_output_limit_stops_and_removes_the_container(self):
        token = uuid4()
        name = 'df-check-' + token.hex
        with tempfile.TemporaryDirectory() as tmp:
            try:
                with patch('dfcommunity.__main__.uuid4', return_value=token):
                    ok, output = docker_check(Path(tmp), os.environ['DF_TEST_IMAGE'],
                        ['python', '-c', 'import os,time; os.write(1,b"x"*2097152); time.sleep(30)'])
                self.assertFalse(ok)
                self.assertIn('output exceeded', output)
                self.assertLessEqual(len(output.encode()), 8192)
                result = subprocess.run(['docker', 'inspect', name], capture_output=True, timeout=15)
                self.assertNotEqual(result.returncode, 0, 'The check container is still present')
            finally:
                subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=15)
