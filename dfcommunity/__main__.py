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
from .checks import CHECK_TIMEOUT, MAX_CHECK_OUTPUT, TAIL_BYTES
from .model import Model, sources
from .pipeline import check_command, run
from .report import render


def docker_image(image):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_./:@-]*', image):
        raise ValueError('Use a local Docker image name or digest')
    try:
        result = subprocess.run(['docker', 'image', 'inspect', '--format', '{{json .}}', image],
                                capture_output=True, timeout=15, check=True)
        details = json.loads(result.stdout)
        image_id = details['Id']
        if not isinstance(image_id, str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', image_id):
            raise ValueError('Invalid Docker image ID')
        return dict(reference=image, id=image_id, repo_digests=details.get('RepoDigests') or [])
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        raise ValueError('Cannot inspect the local test image. Start Docker and load the image first.') from exc


def docker_check(work, image, command):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_./:@-]*', image):
        raise ValueError('Use a local Docker image name or digest')
    with tempfile.TemporaryDirectory(prefix='df-check-') as tmp:
        copy = Path(tmp) / 'src'
        shutil.copytree(work, copy, symlinks=True, ignore=shutil.ignore_patterns('.git'))
        name = 'df-check-' + uuid4().hex
        args = ['docker', 'run', '--rm', '--name', name, '--pull=never', '--network=none',
                '--log-driver=none',
                '--cap-drop=ALL', '--security-opt=no-new-privileges', '--read-only',
                '--pids-limit=128', '--memory=1g', '--cpus=1', '--user=65534:65534',
                '--tmpfs', '/tmp:rw,nosuid,size=128m', '--mount', f'type=bind,src={copy},dst=/src,readonly',
                '--workdir', '/src', '--env', 'HOME=/tmp', image, *command]
        try:
            return check_command(copy, args)
        finally:
            # A stopped Docker client can leave its container running.
            cleanup = subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=15)
            if cleanup.returncode:
                absent = rf'(?:Error response from daemon: )?No such container: {re.escape(name)}'
                if not re.fullmatch(absent, cleanup.stderr.decode(errors='replace').strip()):
                    raise ValueError(f'Could not confirm Docker cleanup for {name}. Check the daemon before retrying.')


def save_result(out, data):
    files = {'run.json': json.dumps(data, indent=2) + '\n'}
    if data['status'] == 'passed':
        files['change.patch'] = data['diff']
    files['report.html'] = render(data)
    for name, content in files.items():
        path = out / name
        temporary = out / (name + '.tmp')
        temporary.write_text(content, encoding='utf-8', newline='\n')
        temporary.replace(path)


def exercise(out, checkpoint):
    print('Offline demo  ·  scripted patches, real Git and tests')
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder)
        demo.init(source)
        result = run(source=source, allowed=demo.ALLOWED, title=demo.TITLE, origin='demo',
                     mode='demo', author=lambda work, n, feedback: demo.propose(n),
                     check=lambda work: check_command(work, demo.CHECK),
                     reviewer=lambda work, diff: demo.review(diff), checkpoint=checkpoint,
                     settings=dict(task=demo.TASK, allowed_files=demo.ALLOWED, context_files=[],
                                   check_command=demo.CHECK, test_image=None,
                                   models=dict(writer='scripted', reviewer='rule-based'),
                                   share_check_summary=False))
        # The patch can be applied to this local, unmodified fixture.
        shutil.copytree(source, out / 'example', ignore=shutil.ignore_patterns('.git'))
        return result


def live(args, checkpoint):
    source = args.repo.resolve()
    command = args.check[1:] if args.check[:1] == ['--'] else args.check
    if not command:
        raise ValueError('Specify a test command after --')
    for key in ('DF_API_URL', 'DF_MODEL', 'DF_REVIEW_MODEL'):
        if not os.environ.get(key):
            raise ValueError('Set ' + key)
    model = Model(os.environ['DF_API_URL'], os.getenv('DF_API_KEY',''),
                  os.environ['DF_MODEL'], os.environ['DF_REVIEW_MODEL'])
    if set(args.allow) & set(args.context):
        raise ValueError('Editable files and read-only context must not overlap')
    image = docker_image(args.image)
    slug, title, body = github.issue(source, args.issue)
    task = title + '\n' + body
    if len(task) > 16000:
        raise ValueError('Issue exceeds 16,000 characters')
    print(f'Live run  ·  {slug}#{args.issue}')
    def publish(work, base, diff):
        return github.publish(work, slug, args.issue, base, diff)
    settings = dict(task=task, allowed_files=args.allow, context_files=args.context,
                    check_command=command, test_image=image,
                    models=dict(writer=model.writer, reviewer=model.reviewer),
                    share_check_summary=args.share_check_summary,
                    check_limits=dict(timeout_seconds=CHECK_TIMEOUT,
                                      output_bytes=MAX_CHECK_OUTPUT, tail_bytes=TAIL_BYTES))
    return run(source=source, allowed=args.allow, title=title, origin=f'{slug}#{args.issue}',
               mode='live', author=lambda work, n, feedback: model.propose(
                   task, work, args.allow, feedback, context=args.context),
               check=lambda work: docker_check(work, image['id'], command),
               reviewer=lambda work, diff: model.review(
                   task, diff, context=sources(work, [*args.allow, *args.context])),
               publish=publish if args.draft_pr else None, checkpoint=checkpoint,
               settings=settings, share_check_summary=args.share_check_summary)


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
    online.add_argument('--context', action='append', default=[],
                        help='one read-only source or test file shared with both models, repeatable')
    online.add_argument('--share-check-summary', action='store_true',
                        help='share failing test names and exception types with the writer on repair')
    online.add_argument('--image', required=True, help='locally installed Docker test image')
    online.add_argument('--draft-pr', action='store_true', help='create a branch and draft PR if approved')
    online.add_argument('check', nargs=argparse.REMAINDER, help='-- COMMAND [ARG ...]')
    args = cli.parse_args(argv)
    print('Dev Factory / Community')
    out = None
    try:
        if args.mode == 'run' and args.out and args.out.resolve().is_relative_to(args.repo.resolve()):
            raise ValueError('Choose --out outside the source repository')
        if args.out:
            destination = args.out.resolve()
            destination.mkdir(parents=True, mode=0o700)
            out = destination
        else:
            out = Path(tempfile.mkdtemp(prefix='df-result-'))
        checkpoint = lambda data: save_result(out, data)
        result = exercise(out, checkpoint) if args.mode == 'demo' else live(args, checkpoint)
        passed = result['status'] == 'passed'
        print('Passed  ·  patch ready' if passed else 'Stopped  ·  no approved patch')
        if result['pr']:
            print('PR      ' + result['pr'])
        print('Report  ' + str(out / 'report.html'))
        return 0 if passed else 1
    except (OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print(f'Stopped: {exc}', file=sys.stderr)
        if out is not None:
            for label, name in (('Record', 'run.json'), ('Report', 'report.html'), ('Patch', 'change.patch')):
                if (out / name).is_file():
                    print(f'{label:8}' + str(out / name))
        return 130 if isinstance(exc, KeyboardInterrupt) else 2


if __name__ == '__main__':
    sys.exit(main())
