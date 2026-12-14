import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from dfcommunity import demo
from dfcommunity.pipeline import run, check_command


class PipelineTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / 'source'
        demo.init(self.source)
        self.reviews = []
        self.events = []
        self.calls = []
        self.opts = dict(source=self.source, allowed=demo.ALLOWED, title=demo.TITLE,
                         origin='demo', mode='demo', author=self.write, reviewer=self.review,
                         check=lambda work: check_command(work, demo.CHECK), notify=self.events.append)

    def write(self, work, number, feedback):
        self.calls.append(feedback)
        return demo.propose(number)

    def review(self, work, diff):
        self.reviews.append(diff)
        return demo.review(diff)

    def test_red_then_green(self):
        result = run(**self.opts)
        self.assertEqual(result['status'], 'passed')
        self.assertEqual([a['checks'] for a in result['attempts']], ['failed','passed'])
        self.assertEqual([a['review'] for a in result['attempts']], ['skipped','approved'])
        self.assertIn('0-7', self.calls[1])
        self.assertEqual(self.reviews, [result['diff']])
        self.assertFalse(result['pr'])
        self.assertIn('zfill', result['diff'])
        self.assertEqual(subprocess.check_output(['git','status','--porcelain'],cwd=self.source), b'')
        self.assertNotIn('zfill', (self.source / 'padding.py').read_text())
        json.dumps(result)

    def test_failed_review_cannot_publish(self):
        self.opts.update(reviewer=lambda work, diff:(False, 'keep the sign'),
                         publish=lambda *_:self.fail('must not publish'))
        result = run(**self.opts)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['attempts'][-1]['review'],'rejected')
        self.assertIn('keep the sign',result['attempts'][-1]['reason'])

    def test_out_of_scope(self):
        self.opts.update(author=lambda *_:demo.propose(1).replace('padding.py','test_padding.py'),
                         check=lambda *_:self.fail('must not run checks'),publish=lambda *_:self.fail())
        result = run(**self.opts)
        self.assertEqual(result['status'],'failed')
        self.assertFalse(self.reviews)

    def test_infinite_repair_not_permitted(self):
        self.opts.update(author=lambda *_:demo.propose(1))
        result=run(**self.opts)
        self.assertEqual(result['status'],'failed')
        self.assertLessEqual(len(result['attempts']),2)
        self.assertFalse(self.reviews)

    def test_only_exact_accepted_diff_passes_to_publisher(self):
        seen = []
        def publish(work, base, diff):
            seen.append((base,diff))
            self.assertNotIn('garbage',(work/'padding.py').read_text())
            return 'https://github.com/example/example/pull/3'
        def check(work):
            (work/'padding.py').write_text('garbage')
            return True,'ok'
        self.opts.update(author=lambda *_:demo.propose(2),check=check,publish=publish)
        result=run(**self.opts)
        self.assertEqual(seen,[(result['base'],result['diff'])])
        self.assertTrue(result['pr'].endswith('/3'))

    def test_live_feedback_keeps_test_output_local(self):
        self.opts.update(mode='live', check=lambda work: (False, 'sensitive test payload'))
        data=run(**self.opts)
        self.assertNotIn('sensitive test payload', self.calls[1])
        self.assertIn('sensitive test payload', data['attempts'][0]['output'])
