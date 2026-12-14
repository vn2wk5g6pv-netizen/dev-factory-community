"""Read an issue or publish one checked tree as a draft PR via GitHub CLI."""

import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote, urlencode

from .repo import _git


def _api(slug, path="", data=None):
    args = ["gh", "api", "--hostname", "github.com", f"repos/{slug}{path}"]
    if data is not None:
        args.extend(["--method", "POST", "--input", "-"])
    try:
        result = subprocess.run(args, input=json.dumps(data).encode() if data is not None else None,
                                capture_output=True, timeout=60, check=True)
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError(f"GitHub request failed for {slug}{path}. Check gh auth status and access.") from exc


def _validate(slug, number):
    if (not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+", slug)
            or slug.split("/")[1] in (".", "..") or type(number) is not int or number < 1):
        raise ValueError("Expected a GitHub owner/repository and positive issue number.")


def issue(source: Path, number: int) -> tuple[str, str, str]:
    url = _git(source, "remote", "get-url", "origin").decode().strip()
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)(.+)", url)
    if not match:
        raise ValueError("Expected a github.com origin over HTTPS or SSH.")
    slug = match[1].removesuffix("/").removesuffix(".git")
    _validate(slug, number)
    item = _api(slug, f"/issues/{number}")
    if "pull_request" in item:
        raise ValueError("Select a GitHub issue instead of a pull request.")
    return slug, item["title"], item["body"] or ""


def _entries(work, tree):
    records = _git(work, "diff-tree", "-r", "--raw", "--no-renames", "--no-abbrev",
                   "-z", "HEAD", tree).split(b"\0")[:-1]
    for raw, path in zip(records[::2], records[1::2]):
        _, mode, _, oid, kind = raw[1:].split()
        if mode not in (b"100644", b"100755") or kind not in (b"A", b"M"):
            raise ValueError("Only regular file edits and additions can be published.")
        text = _git(work, "cat-file", "blob", oid.decode()).decode()
        if "\0" in text:
            raise ValueError("Binary files cannot be published.")
        yield {"path": path.decode(), "type": "blob", "mode": mode.decode(), "content": text}


def publish(work: Path, slug: str, number: int, base: str, diff: str) -> str:
    """Create a draft once. Never update a branch, even when resuming a partial write."""
    _validate(slug, number)
    tree = _git(work, "write-tree").decode().strip()
    if not diff or _git(work, "rev-parse", "HEAD").decode().strip() != base:
        raise ValueError("A checked patch on the original base is required.")
    if _git(work, "diff", "--no-ext-diff", "--no-textconv", "HEAD", tree).decode() != diff:
        raise ValueError("The staged patch differs from the reviewed patch.")

    repo = _api(slug)
    default = repo["default_branch"]
    target = _api(slug, "/git/ref/heads/" + quote(default, safe="/"))
    if repo["full_name"].lower() != slug.lower() or target["object"]["sha"] != base:
        raise ValueError("The remote repository or default branch changed. Run checks again.")

    branch = f"dfc/issue-{number}-{base[:10]}"
    ref = "refs/heads/" + branch
    refs = _api(slug, "/git/matching-refs/heads/" + branch)
    existing = next((r for r in refs if r["ref"] == ref), None)
    if existing:
        head = existing["object"]["sha"]
        commit = _api(slug, "/git/commits/" + head)
        if commit["tree"]["sha"] != tree or [p["sha"] for p in commit["parents"]] != [base]:
            raise ValueError(f"Branch {branch} already exists with different changes or ancestry.")
    else:
        base_tree = _git(work, "rev-parse", "HEAD^{tree}").decode().strip()
        created = _api(slug, "/git/trees", {"base_tree": base_tree, "tree": list(_entries(work, tree))})
        if created["sha"] != tree:
            raise ValueError("GitHub returned a different tree. No branch was created.")
        head = _api(slug, "/git/commits", {"message": f"Address #{number}", "tree": tree,
                                          "parents": [base]})["sha"]
        _api(slug, "/git/refs", {"ref": ref, "sha": head})

    query = urlencode({"head": f"{slug.split('/')[0]}:{branch}", "state": "all"})
    pulls = _api(slug, "/pulls?" + query)
    if not pulls:
        pulls = [_api(slug, "/pulls", {"title": f"Address #{number}", "body": f"Refs #{number}",
                                       "base": default, "head": branch, "draft": True})]
    for pr in pulls:
        if (pr.get("state") == "open" and pr.get("draft") is True
                and pr["head"]["repo"] and pr["head"]["sha"] == head and pr["head"]["ref"] == branch
                and pr["head"]["repo"]["full_name"].lower() == slug.lower()
                and pr["base"]["ref"] == default):
            return pr["html_url"]
    raise ValueError("An existing pull request does not match the checked revision.")
