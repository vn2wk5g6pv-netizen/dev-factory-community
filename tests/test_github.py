import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dfcommunity import demo, github
from dfcommunity.repo import _git, apply_patch


SLUG = "demo/tools"
URL = "https://github.com/demo/tools/pull/12"


class GitHubTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        demo.init(self.work)
        self.base = _git(self.work, "rev-parse", "HEAD").decode().strip()
        self.diff = apply_patch(self.work, demo.propose(2), demo.ALLOWED)
        self.tree = _git(self.work, "write-tree").decode().strip()
        self.branch = "dfc/issue-42-" + self.base[:10]
        self.head = "a" * 40
        self.default = self.base
        self.remote = None
        self.pulls = []
        self.posts = []
        run = subprocess.run

        def fake(args, **opts):
            if args[0] == "git":
                return run(args, **opts)
            self.assertEqual(args[:4], ["gh", "api", "--hostname", "github.com"])
            route = args[4].lstrip("/")
            self.assertTrue(route.startswith("repos/" + SLUG))
            path = route.removeprefix("repos/" + SLUG)
            data = json.loads(opts["input"]) if opts.get("input") else None
            if data is not None:
                self.assertIn("--input", args)
                self.posts.append(path)
            result = self.respond(path, data)
            return subprocess.CompletedProcess(args, 0, json.dumps(result).encode(), b"")

        mock = patch("subprocess.run", side_effect=fake)
        mock.start()
        self.addCleanup(mock.stop)

    def respond(self, path, data):
        if path == "/issues/42":
            return {"title": "Fix pad", "body": None}
        if not path:
            return {"default_branch": "main", "full_name": SLUG}
        if path == "/git/ref/heads/main":
            return {"object": {"sha": self.default}}
        if path == "/git/matching-refs/heads/" + self.branch:
            return [self.remote] if self.remote else []
        if path == "/git/trees":
            self.assertEqual(data["base_tree"], _git(self.work, "rev-parse", "HEAD^{tree}").decode().strip())
            self.assertEqual(data["tree"], [{"path": "padding.py", "mode": "100644", "type": "blob",
                                             "content": _git(self.work, "show", ":padding.py").decode()}])
            return {"sha": self.tree}
        if path == "/git/commits":
            self.assertEqual(data["parents"], [self.base])
            self.assertEqual(data["tree"], self.tree)
            return {"sha": self.head}
        if path == "/git/refs":
            self.assertIsNone(self.remote)
            self.assertEqual(data, {"ref": "refs/heads/" + self.branch, "sha": self.head})
            self.remote = {"ref": data["ref"], "object": {"sha": self.head}}
            return self.remote
        if path == "/git/commits/" + self.head:
            return {"tree": {"sha": self.tree}, "parents": [{"sha": self.base}]}
        if path.startswith("/pulls?"):
            return self.pulls
        if path == "/pulls":
            self.assertTrue(data["draft"])
            self.assertEqual(data["base"], "main")
            self.assertEqual(data["head"], self.branch)
            pr = {"state": "open", "html_url": URL, "head": {"sha": self.head, "ref": self.branch,
                  "repo": {"full_name": SLUG}}, "base": {"ref": "main"}, "draft": True}
            self.pulls.append(pr)
            return pr
        self.fail(path)

    def publish(self):
        return github.publish(self.work, SLUG, 42, self.base, self.diff)

    def test_issue_supports_both_origin_forms_and_rejects_other_hosts(self):
        for url in ("git@github.com:demo/tools.git", "https://github.com/demo/tools"):
            _git(self.work, "config", "remote.origin.url", url)
            self.assertEqual(github.issue(self.work, 42), (SLUG, "Fix pad", ""))
        _git(self.work, "config", "remote.origin.url", "https://github.com.example.org/demo/tools")
        with self.assertRaises(ValueError):
            github.issue(self.work, 42)
        self.assertEqual(self.posts, [])

    def test_draft_uses_staged_data_and_retries_are_idempotent(self):
        (self.work / "padding.py").write_text("unstaged", encoding="utf-8")
        self.assertEqual(self.publish(), URL)
        self.assertEqual(self.publish(), URL)
        self.assertEqual(self.posts, ["/git/trees", "/git/commits", "/git/refs", "/pulls"])
        self.pulls.clear()
        self.posts.clear()
        self.assertEqual(self.publish(), URL)
        self.assertEqual(self.posts, ["/pulls"])

    def test_refuses_changed_index_or_stale_default_branch(self):
        self.default = "b" * 40
        with self.assertRaises(ValueError):
            self.publish()
        self.default = self.base
        self.diff += "unexpected change"
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.posts, [])

    def test_refuses_existing_branch_with_different_tree(self):
        self.publish()
        self.posts.clear()
        self.tree = "c" * 40
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.posts, [])

    def test_missing_head_repository_cannot_confirm_an_existing_pull(self):
        self.publish()
        self.posts.clear()
        self.pulls[0]["head"]["repo"] = None
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.posts, [])

    def test_inconsistent_remote_tree_does_not_create_a_commit_or_ref(self):
        self.tree = "b" * 40
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.posts, ["/git/trees"])

    def test_closed_or_ready_pull_cannot_confirm_draft(self):
        self.publish()
        for state, draft in [('closed', False), ('open', False)]:
            self.pulls[0].update(state=state,draft=draft)
            with self.assertRaises(ValueError):
                self.publish()
        self.assertEqual(self.posts.count('/pulls'), 1)
