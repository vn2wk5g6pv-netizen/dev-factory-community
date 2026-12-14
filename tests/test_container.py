"""Optional integration check against a preloaded local test image."""

import os
from pathlib import Path
import tempfile
import unittest

from dfcommunity import demo
from dfcommunity.__main__ import docker_check
from dfcommunity.pipeline import run


@unittest.skipUnless(os.environ.get('DF_TEST_IMAGE'), 'Set DF_TEST_IMAGE to run the Docker integration')
class ContainerTest(unittest.TestCase):
    def test_git_to_docker_to_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            demo.init(source)
            image = os.environ['DF_TEST_IMAGE']
            result = run(source=source, allowed=demo.ALLOWED, title=demo.TITLE,
                         origin='fixture', mode='demo', notify=lambda _: None,
                         author=lambda work, n, feedback: demo.propose(n), reviewer=demo.review,
                         check=lambda work: docker_check(work, image, ['python', *demo.CHECK[1:]]))
            self.assertIn('AssertionError', result['attempts'][0]['output'])
            self.assertEqual(result['status'], 'passed', result['attempts'][-1]['output'])
