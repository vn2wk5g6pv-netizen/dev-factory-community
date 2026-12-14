"""Run a local exercise or work on one GitHub issue."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

from . import demo, github
from .model import Model
from .pipeline import check_command, run
from .report import render


def docker_check(work, image, command):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_./:@-]*', image):
        raise ValueError('Use a local Docker image name or digest')
    with tempfile.TemporaryDirectory(prefix='df-check-') as tmp:
        copy = Path(tmp) / 'src'
        shutil.copytree(work, copy, symlinks=True, ignore=shutil.ignore_patterns('.git'))
        name = 'df-check-' + uuid4().hex
        args = ['docker', 'run', '--rm', '--name', name, '--pull=never', '--network=none',
                '--cap-drop=ALL', '--security-opt=no-new-privileges', '--read-only',
                '--pids-limit=128', '--memory=1g', '--cpus=1', '--user=65534:65534',
                '--tmpfs', '/tmp:rw,nosuid,size=128m', '--mount', f'type=bind,src={copy},dst=/src,readonly',
                '--workdir', '/src', '--env', 'HOME=/tmp', image, *command]
        try:
            return check_command(copy, args)
        except subprocess.TimeoutExpired:
            # A killed Docker client may leave the check running.
            subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=15)
            raise ValueError('Docker checks timed out') from None


def exercise(out):
    print('Offline demo  ·  scripted patches, real Git and tests')
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder)
        demo.init(source)
        result = run(source=source, allowed=demo.ALLOWED, title=demo.TITLE, origin='demo',
                     mode='demo', author=lambda work, n, feedback: demo.propose(n),
                     check=lambda work: check_command(work, demo.CHECK), reviewer=demo.review)
        # The patch can be applied to this local, unmodified fixture.
        shutil.copytree(source, out / 'example', ignore=shutil.ignore_patterns('.git'))
        return result


def live(args):
    source = args.repo.resolve()
    command = args.check[1:] if args.check[:1] == ['--'] else args.check
    if not command:
        raise ValueError('Specify a test command after --')
    for key in ('DF_API_URL', 'DF_MODEL', 'DF_REVIEW_MODEL'):
        if not os.environ.get(key):
            raise ValueError('Set ' + key)
    model = Model(os.environ['DF_API_URL'], os.getenv('DF_API_KEY',''),
                  os.environ['DF_MODEL'], os.environ['DF_REVIEW_MODEL'])
    slug, title, body = github.issue(source, args.issue)
    task = title + '\n' + body
    if len(task) > 16000:
        raise ValueError('Issue exceeds 16,000 characters')
    print(f'Live run  ·  {slug}#{args.issue}')
    def publish(work, base, diff):
        return github.publish(work, slug, args.issue, base, diff)
    return run(source=source, allowed=args.allow, title=title, origin=f'{slug}#{args.issue}',
               mode='live', author=lambda work, n, feedback: model.propose(task, work, args.allow, feedback),
               check=lambda work: docker_check(work, args.image, command),
               reviewer=lambda diff: model.review(task, diff),
               publish=publish if args.draft_pr else None)


def main(argv=None):
    cli = argparse.ArgumentParser(prog='python3 -m dfcommunity', description=__doc__)
    commands = cli.add_subparsers(dest='mode', required=True)
    offline = commands.add_parser('demo', help='run a scripted repair offline')
    online = commands.add_parser('run', help='read one GitHub issue and propose a patch')
    for p in (offline, online):
        p.add_argument('--out', type=Path, help='a new output directory (default: temporary)')
    online.add_argument('--repo', type=Path, required=True, help='root of a clean GitHub checkout')
    online.add_argument('--issue', type=int, required=True)
    online.add_argument('--allow', action='append', required=True, help='one editable source file, repeatable')
    online.add_argument('--image', required=True, help='locally installed Docker test image')
    online.add_argument('--draft-pr', action='store_true', help='create a branch and draft PR if approved')
    online.add_argument('check', nargs=argparse.REMAINDER, help='-- COMMAND [ARG ...]')
    args = cli.parse_args(argv)
    print('Dev Factory / Community')
    try:
        if args.out:
            out = args.out.resolve()
            out.mkdir(parents=True, mode=0o700)
        else:
            out = Path(tempfile.mkdtemp(prefix='df-result-'))
        result = exercise(out) if args.mode == 'demo' else live(args)
        (out / 'run.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        (out / 'report.html').write_text(render(result), encoding='utf-8')
        passed = result['status'] == 'passed'
        if passed:
            (out / 'change.patch').write_text(result['diff'], encoding='utf-8', newline='\n')
        print('Passed  ·  patch ready' if passed else 'Stopped  ·  no approved patch')
        if result['pr']:
            print('PR      ' + result['pr'])
        print('Report  ' + str(out / 'report.html'))
        return 0 if passed else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'Stopped: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
