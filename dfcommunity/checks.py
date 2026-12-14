"""Run checks with bounded output and a process-group deadline."""

import os
from pathlib import Path
import selectors
import signal
import subprocess
from time import monotonic


CHECK_TIMEOUT = 150
MAX_CHECK_OUTPUT = 1024 * 1024
TAIL_BYTES = 8192


def _output(tail, notice=''):
    # Replacement characters can take more bytes than the invalid input.
    text = tail.decode('utf-8', errors='replace').encode('utf-8')
    return (text + notice.encode('utf-8'))[-TAIL_BYTES:].decode('utf-8', errors='ignore')


def check_command(work: Path, command: list[str]) -> tuple[bool, str]:
    """Keep only a small output tail; stop the whole group on limits or exit."""
    deadline = monotonic() + CHECK_TIMEOUT
    proc = subprocess.Popen(command, cwd=work, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=True)
    tail = b''
    total = 0
    try:
        with selectors.DefaultSelector() as ready:
            ready.register(proc.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, CHECK_TIMEOUT)
                if not ready.select(remaining):
                    continue
                chunk = os.read(proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                total += len(chunk)
                tail = (tail + chunk)[-TAIL_BYTES:]
                if total > MAX_CHECK_OUTPUT:
                    notice = f'\nChecks stopped: output exceeded {MAX_CHECK_OUTPUT} bytes.\n'
                    return False, _output(tail, notice)
        code = proc.wait(timeout=max(0, deadline - monotonic()))
        return code == 0, _output(tail)
    except subprocess.TimeoutExpired:
        raise subprocess.TimeoutExpired(command, CHECK_TIMEOUT,
                                        output=_output(tail).encode('utf-8')) from None
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        proc.stdout.close()
