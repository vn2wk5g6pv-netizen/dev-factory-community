import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dfcommunity import demo
from dfcommunity.__main__ import main, docker_check


class CliTest(unittest.TestCase):
    def test_demo(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / 'demo'
            cli = [sys.executable, '-m', 'dfcommunity', 'demo', '--out', str(out)]
            env = dict(os.environ, DF_API_URL='https://invalid.invalid')
            result = subprocess.run(cli, capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('scripted',result.stdout)
            self.assertIn('zfill', (out/'change.patch').read_text())
            report = json.loads((out/'run.json').read_text())
            self.assertEqual(report['mode'],'demo')
            self.assertEqual(report['status'],'passed')
            self.assertIn('Offline demo',(out/'report.html').read_text())
            self.assertIn('Ran 6 tests',report['attempts'][1]['output'])
            self.assertNotEqual(subprocess.run(cli,capture_output=True).returncode,0)

    def test_docker_boundary(self):
        with TemporaryDirectory() as tmp, patch('dfcommunity.__main__.check_command',
                                                  return_value=(True,'')) as invoke, \
             patch('dfcommunity.__main__.subprocess.run', return_value=subprocess.CompletedProcess([], 0)):
            root=Path(tmp)
            def check(work, cmd):
                self.assertIn('--network=none',cmd)
                self.assertIn('--pull=never',cmd)
                self.assertIn('--read-only',cmd)
                self.assertIn('--cap-drop=ALL',cmd)
                self.assertNotIn('DF_API_KEY',str(cmd))
                self.assertEqual(cmd[-3:],['python','test.py','echo example'])
                self.assertFalse((work/'.git').exists())
                return True,'ok'
            invoke.side_effect=check
            (root/'.git').mkdir()
            docker_check(root,'python:3.12-slim',['python','test.py','echo example'])
            invoke.assert_called_once()

    def test_real_issue_workflow_without_publishing(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ,dict(
                DF_API_URL='http://localhost:1234/v1', DF_MODEL='writer',DF_REVIEW_MODEL='reviewer')):
            src=Path(tmp)/'project'
            out=Path(tmp)/'out'
            demo.init(src)
            with patch('dfcommunity.github.issue',return_value=('example/example',demo.TITLE,demo.TASK)), \
                 patch('dfcommunity.github.publish') as pub, \
                 patch('dfcommunity.__main__.docker_image', return_value=dict(
                     reference='python:3.12-slim', id='sha256:' + 'a' * 64, repo_digests=[])), \
                 patch('dfcommunity.__main__.docker_check',return_value=(True,'6 tests passed')), \
                 patch('dfcommunity.model.Model.request', side_effect=[
                    {'padding.py':'def pad(value, width):\n    return str(value).zfill(width)\n'},
                    {'approved':True,'reason':'accept'}]):
                rc=main(['run','--repo',str(src),'--issue','11','--allow','padding.py',
                         '--image','python:3.12-slim','--out',str(out),'--','python','-m','unittest'])
            self.assertEqual(rc,0)
            pub.assert_not_called()
            self.assertEqual(json.loads((out/'run.json').read_text())['mode'],'live')
