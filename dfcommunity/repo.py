"""Disposable Git checkouts and exact-path validation of staged patches."""

import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


def _git(root, *args, data=b"", index=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="file", GIT_OPTIONAL_LOCKS="0")
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args],
        cwd=root, input=data, capture_output=True, env=env,
    )
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Git failed")
    return result.stdout


@contextmanager
def checkout(source: Path):
    """Clone local HEAD without hard links. This does not sandbox execution."""
    source = source.resolve()
    if not source.is_dir() or _git(source, "rev-parse", "--show-prefix").strip():
        raise ValueError("Use the root directory of a local Git repository")
    if _git(source, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("A clean Git working tree is required")
    base = _git(source, "rev-parse", "--verify", "HEAD").decode().strip()
    with TemporaryDirectory(prefix="df-") as temp:
        work = Path(temp) / "work"
        _git(temp, "clone", "--no-local", "--no-checkout", "--", source, work)
        _git(work, "remote", "remove", "origin")
        _git(work, "checkout", "--detach", base, "--")
        yield work, base


def apply_patch(work: Path, patch: str, allowed: list[str]) -> str:
    """Check the actual index in a fresh checkout before materializing files."""
    with TemporaryDirectory(dir=work / ".git") as temp:
        index = Path(temp) / "index"

        def git(*args, data=b""):
            return _git(work, *args, index=index, data=data)

        git("read-tree", "HEAD")
        git("apply", "--cached", "-", data=patch.encode())
        records = git("diff", "--cached", "--no-renames", "--no-abbrev",
                      "--raw", "-z", "HEAD").split(b"\0")[:-1]
        if not records:
            raise ValueError("Patch contains no changes")
        paths = records[1::2]
        for raw, path in zip(records[::2], paths):
            name = path.decode()
            old, new, before, after, kind = raw[1:].split()
            if (name not in allowed or set(name) & set("*?[]\\")
                    or {".git", ".github", ".."} & set(name.casefold().split("/"))):
                raise ValueError(f"Path outside allowed scope: {name!r}")
            if not (kind == b"A" and new == b"100644"
                    or kind == b"M" and old == new and new in (b"100644", b"100755")):
                raise ValueError(f"Expected a regular file addition or edit: {name!r}")
            for oid in ([before, after] if kind == b"M" else [after]):
                contents = git("cat-file", "blob", oid.decode())
                if b"\0" in contents:
                    raise ValueError(f"Binary file: {name!r}")
                contents.decode("utf-8")

        stats = git("diff", "--cached", "--numstat", "-z", "HEAD")
        if any(row.startswith(b"-\t-\t") for row in stats.split(b"\0")):
            raise ValueError("Binary diff cannot be reviewed")
        diff = git("diff", "--cached", "--no-ext-diff", "--no-textconv", "HEAD").decode()
        git("checkout-index", "--force", "-z", "--stdin", data=b"\0".join(paths) + b"\0")
        os.replace(index, work / ".git/index")
        return diff
