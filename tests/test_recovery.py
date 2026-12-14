from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dfcommunity import demo
from dfcommunity.__main__ import main
from dfcommunity.pipeline import check_command


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / 'source'
        self.out = Path(folder.name) / 'result'
        demo.init(self.source)
        self.image = dict(reference='fixture:local', id='sha256:' + 'a' * 64,
                          repo_digests=['fixture@sha256:' + 'b' * 64])
        self.fixed = {'padding.py': 'def pad(value, width):\n    return str(value).zfill(width)\n'}
        self.broken = {'padding.py': 'def pad(value, width):\n    return str(value).rjust(width, "0")\n'}
        self.approved = {'approved': True, 'reason': 'Preserves the sign'}

    def invoke(self, responses, extra=(), publish=None, check=None):
        env = dict(DF_API_URL='http://127.0.0.1:1/v1', DF_MODEL='fixture-writer',
                   DF_REVIEW_MODEL='fixture-reviewer')
        with patch.dict(os.environ, env), \
             patch('dfcommunity.github.issue', return_value=('fixture/repo', demo.TITLE, demo.TASK)), \
             patch('dfcommunity.__main__.docker_image', create=True, return_value=self.image), \
             patch('dfcommunity.__main__.docker_check',
                   side_effect=check or (lambda work, image, command: check_command(work, demo.CHECK))), \
             patch('dfcommunity.model.Model.request', side_effect=responses) as requests, \
             patch('dfcommunity.github.publish', side_effect=publish) as publishing:
            rc = main(['run', '--repo', str(self.source), '--issue', '42',
                       '--allow', 'padding.py', '--image', 'fixture:local',
                       '--out', str(self.out), *extra, '--', 'python', '-B', '-m', 'unittest'])
        return rc, requests, publishing

    def record(self):
        self.assertTrue((self.out / 'run.json').is_file(), 'The completed work must survive an error')
        return json.loads((self.out / 'run.json').read_text())

    def test_publish_error_keeps_checked_patch_and_report(self):
        saved_before_publish = []
        def fail_publish(*args):
            saved_before_publish.append((self.out / 'change.patch').is_file())
            raise ValueError('Simulated GitHub failure')
        rc, _, publishing = self.invoke([self.fixed, self.approved], ['--draft-pr'], fail_publish)
        self.assertEqual(rc, 2)
        publishing.assert_called_once()
        self.assertEqual(saved_before_publish, [True])
        data = self.record()
        self.assertEqual(data['status'], 'passed')
        self.assertEqual(data['publication']['status'], 'failed')
        self.assertIn('Simulated GitHub failure', data['publication']['error'])
        self.assertEqual((self.out / 'change.patch').read_text(), data['diff'])
        self.assertIn('Publication failed', (self.out / 'report.html').read_text())

    def test_model_error_keeps_completed_attempt_without_approved_patch(self):
        rc, _, publishing = self.invoke([self.broken, ValueError('Simulated model failure')])
        self.assertEqual(rc, 2)
        publishing.assert_not_called()
        data = self.record()
        self.assertEqual(data['status'], 'error')
        self.assertIn('Simulated model failure', data['error'])
        self.assertEqual(data['attempts'][0]['checks'], 'failed')
        self.assertIn('rjust', data['attempts'][0]['diff'])
        self.assertFalse((self.out / 'change.patch').exists())
        self.assertTrue((self.out / 'report.html').is_file())

    def test_report_records_reproduction_inputs_and_every_diff(self):
        rc, _, publishing = self.invoke([self.broken, self.fixed, self.approved])
        self.assertEqual(rc, 0)
        publishing.assert_not_called()
        data = self.record()
        self.assertIn('rjust', data['attempts'][0]['diff'])
        self.assertIn('zfill', data['attempts'][1]['diff'])
        settings = data['settings']
        self.assertEqual(settings['check_command'], ['python', '-B', '-m', 'unittest'])
        self.assertEqual(settings['test_image'], self.image)
        self.assertEqual(settings['models'], {'writer': 'fixture-writer', 'reviewer': 'fixture-reviewer'})
        self.assertEqual(settings['allowed_files'], ['padding.py'])
        self.assertEqual(settings['context_files'], [])
        self.assertEqual(settings['task'], demo.TITLE + '\n' + demo.TASK)
        self.assertNotIn('DF_API_KEY', json.dumps(data))

    def test_context_and_opt_in_diagnostics_reach_the_correct_requests(self):
        rc, requests, _ = self.invoke([self.broken, self.fixed, self.approved],
                                     ['--context', 'test_padding.py', '--share-check-summary'])
        self.assertEqual(rc, 0)
        first, repair, review = [call.args[2] for call in requests.call_args_list]
        self.assertEqual(list(first['files']), ['padding.py'])
        self.assertEqual(list(first['context']), ['test_padding.py'])
        self.assertIn('test_negative', repair['previous_attempt'])
        self.assertNotIn("'0-7' != '-07'", repair['previous_attempt'])
        self.assertIn('test_padding.py', review['context'])
        self.assertIn('padding.py', review['context'])
        self.assertNotIn('previous_attempt', review)
        self.assertTrue(self.record()['settings']['share_check_summary'])

    def test_default_repair_does_not_send_test_output(self):
        rc, requests, _ = self.invoke([self.broken, self.fixed, self.approved])
        self.assertEqual(rc, 0)
        feedback = requests.call_args_list[1].args[2]['previous_attempt']
        self.assertNotIn('test_negative', feedback)
        self.assertNotIn("'0-7' != '-07'", feedback)

    def test_existing_output_directory_does_not_advertise_an_older_result(self):
        rc, _, _ = self.invoke([self.fixed, self.approved])
        self.assertEqual(rc, 0)
        original = (self.out / 'run.json').read_bytes()
        output = StringIO()
        with redirect_stdout(output):
            rc, requests, publishing = self.invoke([])
        self.assertEqual(rc, 2)
        requests.assert_not_called()
        publishing.assert_not_called()
        self.assertNotIn('Report  ', output.getvalue())
        self.assertNotIn('Patch   ', output.getvalue())
        self.assertEqual((self.out / 'run.json').read_bytes(), original)

    def test_output_inside_source_is_rejected_without_dirtying_the_repository(self):
        self.out = self.source / 'results'
        error = StringIO()
        with redirect_stderr(error):
            rc, requests, publishing = self.invoke([])
        self.assertEqual(rc, 2)
        self.assertIn('outside the source repository', error.getvalue())
        self.assertFalse(self.out.exists())
        requests.assert_not_called()
        publishing.assert_not_called()

    def test_timeout_keeps_the_captured_output_local(self):
        def timeout(work, image, command):
            raise subprocess.TimeoutExpired(command, 150, output=b'LOCAL_HANG_MARKER\n')
        rc, requests, publishing = self.invoke([self.fixed], check=timeout)
        self.assertEqual(rc, 2)
        publishing.assert_not_called()
        data = self.record()
        self.assertEqual(data['status'], 'error')
        self.assertEqual(data['attempts'][0]['checks'], 'error')
        self.assertEqual(data['attempts'][0]['output'], 'LOCAL_HANG_MARKER\n')
        self.assertNotIn('LOCAL_HANG_MARKER', str(requests.call_args_list))
        self.assertFalse((self.out / 'change.patch').exists())


if __name__ == '__main__':
    unittest.main()
