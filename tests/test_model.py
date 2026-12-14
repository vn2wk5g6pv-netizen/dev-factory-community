import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dfcommunity.model import Model, sources, make_patch
from dfcommunity import demo, repo


class ModelTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        demo.init(self.path)

    def test_file_scope_before_read(self):
        for bad in ['/tmp/file', '../secret', '.git/config', '.github/workflows/r.yml', '*.py',
                    'a/../b', 'padding.py\nfoo', 'a/.env', 'padding.py/', '.env.local']:
            with self.subTest(path=bad), self.assertRaises(ValueError):
                sources(self.path, [bad])
        (self.path / 'linked').symlink_to(self.path)
        with self.assertRaises(ValueError):
            sources(self.path, ['linked/padding.py'])

    def test_patch_applies_to_revision(self):
        with repo.checkout(self.path) as (work, _):
            given = sources(work, demo.ALLOWED)
            fixed = given['padding.py'].replace('str(value)', 'str(value).zfill(width)')
            diff = make_patch(given, {'padding.py':fixed})
            repo.apply_patch(work, diff, demo.ALLOWED)
            self.assertEqual((work/'padding.py').read_text(), fixed)

    def test_forbidden_file_and_bad_response(self):
        for bad in ({'x':'foo'}, [], {'padding.py': 5}, {}, {'padding.py':''}):
            with self.assertRaises(ValueError):
                make_patch({'padding.py':'before\n'},bad)

    def test_plaintext_http_only_loopback(self):
        for host in ['http://example.com/v1', 'https://x:y@example.com/v1',
                     'file:///foo', 'http://localhost.example.com', 'https://']:
            with self.assertRaises(ValueError):
                Model(host, 'key', 'one', 'two')

    def test_model_roles_and_independent_review(self):
        m = Model('http://localhost:1234/v1','key','writer','reviewer')
        with patch.object(m,'request',side_effect=[{'padding.py':'done\n'},
                        {'approved':False,'reason':'Missing negative sign'}]) as api:
            diff = m.propose('task',self.path,demo.ALLOWED,'earlier')
            self.assertIn('+done',diff)
            self.assertEqual(m.review('task',diff),(False,'Missing negative sign'))
            self.assertEqual([call.args[0] for call in api.call_args_list],['writer','reviewer'])
            self.assertNotIn('earlier',str(api.call_args_list[1]))

    def test_no_approval_by_accident(self):
        m = Model('https://example.com/v1','','a','b')
        for reply in ({'approved':'false','reason':'OK'}, {'approved':True}, True, {}):
            with patch.object(m,'request',return_value=reply), self.assertRaises(ValueError):
                m.review('task','diff')

    def test_symlinked_temp_root(self):
        (self.path / 'tmp').symlink_to(self.path)
        self.assertIn('padding.py', sources(self.path / 'tmp', ['padding.py']))
