"""Two bounded proposals against a fixed Git revision."""

import subprocess
from time import monotonic

from .checks import TAIL_BYTES, check_command
from .diagnostics import check_summary
from .repo import checkout, apply_patch


def run(*, source, allowed, title, origin, mode, author, reviewer, check,
        publish=None, notify=print, checkpoint=None, settings=None, share_check_summary=False):
    started = monotonic()
    data = dict(title=title, source=origin, base='', status='running', pr='',
                diff='', attempts=[], mode=mode, error='', settings=settings or {},
                publication=dict(status='not_started' if publish else 'not_requested', error=''))
    feedback = ''
    previous = None

    def save():
        data['elapsed'] = round(monotonic() - started, 3)
        if checkpoint:
            checkpoint(data)

    save()
    try:
        for n in (1, 2):
            with checkout(source) as (work, base):
                if data['base'] and base != data['base']:
                    raise ValueError('Source revision changed between attempts')
                data['base'] = base
                notify(f'Attempt {n}  ·  {base[:10]}')
                step = dict(number=n, checks='skipped', output='', review='skipped', reason='', diff='')
                data['attempts'].append(step)
                save()
                patch = author(work, n, feedback)
                data['diff'] = ''
                try:
                    diff = apply_patch(work, patch, allowed)
                except ValueError as exc:
                    step['reason'] = feedback = str(exc)[:500]
                    notify('  Patch declined by the file checks')
                    save()
                    continue
                data['diff'] = step['diff'] = diff
                if previous == diff:
                    step['reason'] = 'Identical to the rejected patch. Stopped before another check.'
                    notify('  Stopped  ·  same patch')
                    save()
                    break
                previous = diff
                step['checks'] = 'running'
                save()
                ok, output = check(work)
                step.update(checks='passed' if ok else 'failed', output=output)
                notify('  Tests    ·  ' + step['checks'])
                if not ok:
                    step['reason'] = 'Checks failed. Review skipped.'
                    feedback = 'The previous patch failed checks.\n' + diff
                    if mode == 'demo':
                        feedback += '\n' + output
                    elif share_check_summary:
                        feedback += '\nCheck summary:\n' + check_summary(output)
                    save()
                    continue
                step['review'] = 'running'
                save()
                approved, reason = reviewer(work, diff)
                step.update(review='approved' if approved else 'rejected', reason=reason)
                notify('  Review   ·  ' + step['review'])
                if not approved:
                    feedback = 'Reviewer rejected this patch.\n' + diff + '\n' + reason
                    save()
                    continue
                data['status'] = 'passed'
                save()
                break
        if data['status'] != 'passed':
            data['status'] = 'failed'
        if publish and data['status'] == 'passed':
            data['publication']['status'] = 'pending'
            save()
            # Only replay the accepted patch. The test workspace is already gone.
            with checkout(source) as (work, current):
                if current != base or apply_patch(work, diff, allowed) != diff:
                    raise ValueError('The source or patch changed before publication')
                data['pr'] = publish(work, base, diff)
            data['publication']['status'] = 'published'
    except (OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        error = str(exc) or 'Interrupted'
        data['error'] = error
        if data['publication']['status'] == 'pending':
            data['publication'].update(status='failed', error=error)
        else:
            data['status'] = 'error'
            if data['attempts']:
                step = data['attempts'][-1]
                step['reason'] = error
                if isinstance(exc, subprocess.TimeoutExpired) and step['checks'] == 'running':
                    output = exc.output or b''
                    if isinstance(output, str):
                        output = output.encode('utf-8')
                    step['output'] = output[-TAIL_BYTES:].decode('utf-8', errors='ignore')
                for stage in ('checks', 'review'):
                    if step[stage] == 'running':
                        step[stage] = 'error'
        save()
        raise
    save()
    return data
