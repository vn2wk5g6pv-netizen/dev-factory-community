import unittest

from dfcommunity.report import render


class RunReportTest(unittest.TestCase):
    def record(self):
        return dict(title='Task', source='fixture/repo#42', base='a' * 40, elapsed=1.5,
                    status='passed', mode='live', pr='', diff='final patch\n', error='',
                    publication=dict(status='failed', error='GitHub <unavailable>'),
                    settings=dict(check_command=['python', '-m', 'unittest'],
                                  models=dict(writer='writer-id', reviewer='reviewer-id')),
                    attempts=[dict(number=1, checks='failed', output='assertion', review='skipped',
                                   reason='failed', diff='first <patch>\n'),
                              dict(number=2, checks='passed', output='OK', review='approved',
                                   reason='accepted', diff='final patch\n')])

    def test_publication_error_is_distinct_from_accepted_patch(self):
        page = render(self.record())
        self.assertIn('Patch ready', page)
        self.assertIn('Publication failed', page)
        self.assertIn('GitHub &lt;unavailable&gt;', page)
        self.assertNotIn('View pull request', page)

    def test_each_attempt_and_reproduction_inputs_are_visible(self):
        page = render(self.record())
        self.assertIn('first &lt;patch&gt;', page)
        self.assertIn('Run settings', page)
        self.assertIn('writer-id', page)
        self.assertIn('unittest', page)

    def test_interrupted_run_and_untrusted_error_are_escaped(self):
        data = self.record()
        data.update(status='error', error='</pre><img src=x onerror=alert(1)>',
                    publication=dict(status='not_requested', error=''))
        page = render(data)
        self.assertIn('Stopped', page)
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)


if __name__ == '__main__':
    unittest.main()
