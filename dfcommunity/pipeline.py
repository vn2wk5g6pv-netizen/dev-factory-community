"""Two bounded proposals against a fixed Git revision."""

from pathlib import Path
import subprocess
from tempfile import TemporaryFile
from time import monotonic

from .repo import checkout, apply_patch


def check_command(work: Path, command: list[str]) -> tuple[bool, str]:
    """Run the known fixture locally or the Docker CLI for a live task."""
    with TemporaryFile() as log:
        proc = subprocess.run(command, cwd=work, stdin=subprocess.DEVNULL, stdout=log,
                              stderr=subprocess.STDOUT, timeout=150)
        size = log.tell()
        log.seek(max(0, size - 8192))
        return proc.returncode == 0, log.read().decode(errors='replace')


def run(*, source, allowed, title, origin, mode, author, reviewer, check,
        publish=None, notify=print):
    started = monotonic()
    data = dict(title=title, source=origin, base='', status='failed', pr='',
                diff='', attempts=[], mode=mode)
    feedback = ''
    previous = None
    for n in (1, 2):
        with checkout(source) as (work, base):
            if data['base'] and base != data['base']:
                raise ValueError('Source revision changed between attempts')
            data['base'] = base
            notify(f'Attempt {n}  ·  {base[:10]}')
            patch = author(work, n, feedback)
            step = dict(number=n, checks='skipped', output='', review='skipped', reason='')
            data['attempts'].append(step)
            data['diff'] = ''
            try:
                diff = apply_patch(work, patch, allowed)
            except ValueError as exc:
                step['reason'] = feedback = str(exc)[:500]
                notify('  Patch declined by the file checks')
                continue
            data['diff'] = diff
            if previous == diff:
                step['reason'] = 'Identical to the rejected patch. Stopped before another check.'
                notify('  Stopped  ·  same patch')
                break
            previous = diff
            ok, output = check(work)
            step.update(checks='passed' if ok else 'failed', output=output)
            notify('  Tests    ·  ' + step['checks'])
            if not ok:
                step['reason'] = 'Checks failed. Review skipped.'
                feedback = 'The previous patch failed checks.\n' + diff
                if mode == 'demo':
                    feedback += '\n' + output
                continue
            approved, reason = reviewer(diff)
            step.update(review='approved' if approved else 'rejected', reason=reason)
            notify('  Review   ·  ' + step['review'])
            if not approved:
                feedback = 'Reviewer rejected this patch.\n' + diff + '\n' + reason
                continue
            data['status'] = 'passed'
            break
    if publish and data['status'] == 'passed':
        # Only replay the accepted patch. The test workspace is already gone.
        with checkout(source) as (work, current):
            if current != base or apply_patch(work, diff, allowed) != diff:
                raise ValueError('The source or patch changed before publication')
            data['pr'] = publish(work, base, diff)
    data['elapsed'] = round(monotonic() - started, 3)
    return data
