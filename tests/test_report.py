import unittest
from html.parser import HTMLParser

from dfcommunity.report import render


class PatchText(HTMLParser):
    """Read the same text that the clipboard button sees."""

    text = ""
    inside = False

    def handle_starttag(self, tag, attrs):
        if tag == "pre" and dict(attrs).get("id") == "patch":
            self.inside = True

    def handle_endtag(self, tag):
        if tag == "pre":
            self.inside = False

    def handle_data(self, text):
        if self.inside:
            self.text += text


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.run = dict(
            title="Pad signed values", source="demo", base="f" * 40, elapsed=1.5,
            mode="demo", status="passed", pr="",
            diff="--- a/text.py\n+++ b/text.py\n@@ -1 +1 @@\n- 3 < 4\n+ 2 > 1\n",
            attempts=[
                dict(number=1, checks="failed", output="Wrong sign", review="skipped", reason=""),
                dict(number=2, checks="passed", output="OK", review="approved", reason="Sign kept"),
            ],
        )

    def test_demo_shows_both_attempts_and_preserves_patch(self):
        page = render(self.run)
        for expected in ("Offline demo", "Passed", "Attempt 1", "Wrong sign",
                         "Skipped", "Attempt 2", "Sign kept", "Approved"):
            self.assertIn(expected, page)
        self.assertNotIn("View pull request", page)
        parser = PatchText()
        parser.feed(page)
        self.assertEqual(parser.text, self.run["diff"])

    def test_empty_failed_run(self):
        page = render(dict(self.run, mode="live", status="failed", attempts=[], diff=""))
        self.assertIn("Failed", page)
        self.assertIn("No attempts recorded", page)
        self.assertIn("No patch recorded", page)
        self.assertNotIn("Offline demo", page)

    def test_escape_input_and_restrict_navigation(self):
        attack = '</pre><img src=x onerror="alert(1)">'
        self.run["attempts"][0].update(output=attack, reason=attack)
        self.run.update(title=attack, source=attack, diff=attack, base=attack)
        for url in ("javascript:alert(1)", "https://github.com@example.org/a/b/pull/1"):
            page = render(dict(self.run, pr=url))
            self.assertNotIn("<img", page)
            self.assertNotIn("href=", page)
            self.assertIn("&lt;img", page)
            self.assertIn("default-src 'none'", page)

    def test_link_to_github_pull_request(self):
        url = "https://github.com/org/repo/pull/42"
        page = render(dict(self.run, mode="live", pr=url))
        self.assertIn(f'href="{url}"', page)
        self.assertIn("View pull request", page)
