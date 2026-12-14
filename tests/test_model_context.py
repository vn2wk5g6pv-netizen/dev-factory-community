from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dfcommunity.model import Model


class ModelContextTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.source = 'def pad(value, width):\n    return str(value)\n'
        self.context = 'Negative values keep the sign before their zero padding.\n'
        (self.path / 'padding.py').write_text(self.source)
        (self.path / 'contract.txt').write_text(self.context)
        self.model = Model('http://localhost:1234/v1', '', 'writer', 'reviewer')

    def test_writer_receives_separate_context_without_edit_permission(self):
        with patch.object(self.model, 'request', return_value={
                'padding.py': 'def pad(value, width):\n    return str(value).zfill(width)\n'}) as api:
            diff = self.model.propose('Keep the negative sign', self.path,
                                      ['padding.py'], 'previous attempt', context=['contract.txt'])
        payload = api.call_args.args[2]
        self.assertEqual(payload['files'], {'padding.py': self.source})
        self.assertEqual(payload['context'], {'contract.txt': self.context})
        self.assertEqual(payload['previous_attempt'], 'previous attempt')
        self.assertIn('+    return str(value).zfill(width)', diff)
        self.assertNotIn('contract.txt', diff)
        self.assertEqual((self.path / 'contract.txt').read_text(), self.context)

    def test_writer_cannot_return_a_change_to_context(self):
        with patch.object(self.model, 'request', return_value={
                'padding.py': 'fixed\n', 'contract.txt': 'weakened requirement\n'}):
            with self.assertRaisesRegex(ValueError, 'allowed file names'):
                self.model.propose('task', self.path, ['padding.py'], '', context=['contract.txt'])

    def test_editable_and_context_paths_cannot_overlap(self):
        with patch.object(self.model, 'request') as api:
            with self.assertRaisesRegex(ValueError, 'overlap'):
                self.model.propose('task', self.path, ['padding.py'], '', context=['padding.py'])
        api.assert_not_called()

    def test_source_and_context_share_the_64_kb_budget(self):
        (self.path / 'padding.py').write_text('a' * 31999 + '\n')
        (self.path / 'contract.txt').write_text('b' * 32000 + '\n')
        with patch.object(self.model, 'request', return_value={'padding.py': 'fixed\n'}) as api:
            with self.assertRaisesRegex(ValueError, '64 KB total'):
                self.model.propose('task', self.path, ['padding.py'], '', context=['contract.txt'])
            api.assert_not_called()
            (self.path / 'contract.txt').write_text('b' * 31999 + '\n')
            self.model.propose('task', self.path, ['padding.py'], '', context=['contract.txt'])
            api.assert_called_once()

    def test_context_uses_existing_path_and_symlink_boundaries(self):
        (self.path / 'linked.txt').symlink_to(self.path / 'contract.txt')
        (self.path / 'linked').symlink_to(self.path)
        invalid = ['../contract.txt', str(self.path / 'contract.txt'), '.git/config',
                   'missing.txt', 'linked.txt', 'linked/contract.txt']
        with patch.object(self.model, 'request') as api:
            for name in invalid:
                with self.subTest(path=name), self.assertRaises(ValueError):
                    self.model.propose('task', self.path, ['padding.py'], '', context=[name])
        api.assert_not_called()

    def test_context_must_be_lf_terminated_utf8_text(self):
        with patch.object(self.model, 'request') as api:
            for content in (b'CRLF\r\n', b'no final newline', b'null\0\n', b'\xff\n'):
                (self.path / 'contract.txt').write_bytes(content)
                with self.subTest(content=content), self.assertRaises(ValueError):
                    self.model.propose('task', self.path, ['padding.py'], '', context=['contract.txt'])
        api.assert_not_called()

    def test_review_gets_selected_context_without_writer_history(self):
        selected = {'padding.py': self.source, 'contract.txt': self.context}
        with patch.object(self.model, 'request', side_effect=[
                {'padding.py': 'fixed\n'}, {'approved': False, 'reason': 'Missing sign handling'}]) as api:
            diff = self.model.propose('task', self.path, ['padding.py'], 'writer-only feedback',
                                      context=['contract.txt'])
            self.assertEqual(self.model.review('task', diff, context=selected),
                             (False, 'Missing sign handling'))
        request = api.call_args_list[1]
        self.assertEqual(request.args[0], 'reviewer')
        self.assertEqual(request.args[2], {'task': 'task', 'diff': diff, 'context': selected})
        self.assertNotIn('writer-only feedback', str(request))

    def test_review_without_context_keeps_existing_payload(self):
        with patch.object(self.model, 'request', return_value={'approved': True, 'reason': 'OK'}) as api:
            self.assertEqual(self.model.review('task', 'diff'), (True, 'OK'))
        self.assertEqual(api.call_args.args[2], {'task': 'task', 'diff': 'diff'})
