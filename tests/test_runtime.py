import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dfcommunity import __main__ as cli


class RuntimeTest(unittest.TestCase):
    def test_image_is_resolved_to_immutable_id_before_checks(self):
        value = {'Id': 'sha256:' + 'a' * 64, 'RepoDigests': ['fixture@sha256:' + 'b' * 64]}
        with patch('subprocess.run', return_value=subprocess.CompletedProcess(
                [], 0, json.dumps(value).encode(), b'')) as invoke:
            image = cli.docker_image('fixture:local')
        self.assertEqual(image, {'reference': 'fixture:local', 'id': value['Id'],
                                 'repo_digests': value['RepoDigests']})
        self.assertEqual(invoke.call_args.args[0],
                         ['docker', 'image', 'inspect', '--format', '{{json .}}', 'fixture:local'])

    def test_invalid_image_does_not_run_docker(self):
        with patch('subprocess.run') as invoke:
            with self.assertRaises(ValueError):
                cli.docker_image('--invalid')
        invoke.assert_not_called()

    def test_cleanup_runs_on_success_output_limit_and_timeout(self):
        for result in ((True, 'ok'), (False, 'Check output exceeded 1 MiB'),
                       subprocess.TimeoutExpired(['docker'], 150, output=b'local tail')):
            with self.subTest(result=result), tempfile.TemporaryDirectory() as tmp:
                with patch('dfcommunity.__main__.check_command') as check, \
                     patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0)) as cleanup:
                    if isinstance(result, Exception):
                        check.side_effect = result
                        with self.assertRaises(subprocess.TimeoutExpired) as error:
                            cli.docker_check(Path(tmp), 'fixture:local', ['python', 'test.py'])
                        self.assertEqual(error.exception.output, b'local tail')
                    else:
                        check.return_value = result
                        self.assertEqual(cli.docker_check(Path(tmp), 'fixture:local',
                                                         ['python', 'test.py']), result)
                args = check.call_args.args[1]
                self.assertIn('--log-driver=none', args)
                name = args[args.index('--name') + 1]
                cleanup.assert_called_once()
                self.assertEqual(cleanup.call_args.args[0], ['docker', 'rm', '-f', name])

    def test_failed_cleanup_stops_the_run(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch('dfcommunity.__main__.check_command', return_value=(False, 'output limit')), \
             patch('subprocess.run', return_value=subprocess.CompletedProcess(
                 [], 1, b'', b'Cannot connect to the Docker daemon')):
            with self.assertRaisesRegex(ValueError, 'cleanup'):
                cli.docker_check(Path(tmp), 'fixture:local', ['python', 'test.py'])

    def test_already_removed_container_is_not_a_cleanup_error(self):
        def absent(args, **kwargs):
            return subprocess.CompletedProcess(args, 1, b'',
                f'Error response from daemon: No such container: {args[-1]}\n'.encode())
        with tempfile.TemporaryDirectory() as tmp, \
             patch('dfcommunity.__main__.check_command', return_value=(True, 'ok')), \
             patch('subprocess.run', side_effect=absent):
            self.assertEqual(cli.docker_check(Path(tmp), 'fixture:local', ['python', 'test.py']),
                             (True, 'ok'))


if __name__ == '__main__':
    unittest.main()
