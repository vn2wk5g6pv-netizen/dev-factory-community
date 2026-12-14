"""A self-contained run report. No assets or telemetry leave the browser."""

from base64 import b64encode
from hashlib import sha256
from html import escape
import json
import re


_CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f3f5f3;color:#171e21;font:15px/1.5 system-ui,sans-serif}
main{max-width:1220px;margin:auto;padding:0 4% 48px}
header,.row,summary,.bar,footer{display:flex;align-items:center;gap:12px}
header{padding:24px 0;border-bottom:1px solid #d8dedb;font-size:16px}
header strong{letter-spacing:-.6px;font-size:19px}
.logo{width:30px;height:30px;border-radius:8px;background:#182022;display:grid;place-items:center}
.logo:before{content:'';width:4px;height:15px;background:#befd83;box-shadow:7px 0 #befd83;
 transform:translateX(-4px) skew(-18deg)}
.mute,footer,.meta{color:#596569}
.mode,.tag{font-size:12px;font-weight:600;border-radius:5px;padding:4px 9px;background:#edf0ef;color:#48545a}
.mode{margin-left:auto;border:1px solid #d4dad9;background:white}
.hero{padding:35px 0 30px}
h1,h2,p,pre{margin:0}
h1{font-size:clamp(26px,3.4vw,42px);font-weight:650;line-height:1.17;letter-spacing:-.04em;
 margin:10px 0 19px;text-wrap:balance;overflow-wrap:anywhere}
h2,summary{font-size:15px;font-weight:650}
.row{flex-wrap:wrap}
.meta{font-size:13px;gap:7px 20px;overflow-wrap:anywhere}
code,pre{font:13px/1.65 ui-monospace,'SFMono-Regular',Consolas,monospace}
code{background:#e4e9e6;border-radius:4px;padding:2px 6px;color:#314348}
.ok{color:#066446;background:#dcf7e8}
.bad{color:#a8292d;background:#ffe5e2}
.verdict{font-size:18px;display:inline-flex;align-items:center;gap:8px;background:none;padding:0}
.verdict b{border-radius:50%;display:grid;place-items:center;width:24px;height:24px;color:white;font-size:16px}
.ok b{background:#067454}.bad b{background:#b93338}
article{display:grid;grid-template-columns:minmax(0, .78fr) minmax(0,1.22fr);gap:22px;align-items:start}
section,.patch{background:white;border:1px solid #d8dedb;border-radius:13px;overflow:hidden}
.bar,summary{padding:17px 20px}
summary{cursor:pointer;flex-wrap:wrap;gap:8px;border-top:1px solid #e3e8e5}
summary:hover{background:#f7faf8}
summary:after{content:'+';color:#506165;font-size:18px}
details[open] summary:after{content:'−'}
summary .tag{margin-left:auto}
.review{padding:0 20px 20px;font-size:14px;overflow-wrap:anywhere}
.review pre,.reason{white-space:pre-wrap;overflow-wrap:anywhere;max-height:310px;overflow:auto}
.review pre{padding:12px 14px;background:#f3f5f5;border-radius:7px}
.review .row{margin:16px 0 8px;justify-content:space-between;font-weight:600}
.patch{background:#192326;color:#e5eeef;border-color:#192326}
.patch .bar{border-bottom:1px solid #364044;flex-wrap:wrap;justify-content:space-between}
#patch{overflow:auto;padding:12px 0;max-height:65vh;tab-size:4}
#patch span{display:inline-block;padding:0 20px;min-width:100%}
.add{background:#1b3931;color:#acf1c2}.del{background:#402d30;color:#ffc4b9}.hunk{color:#9cc6fe}
button,a{font:600 13px system-ui,sans-serif;color:white;background:#263236;
 border:1px solid #536063;border-radius:7px;text-decoration:none;padding:7px 11px;cursor:pointer}
button:hover,a:hover{background:#3b4a50}
footer{font-size:13px;justify-content:space-between;margin-top:22px;flex-wrap:wrap}
.empty{padding:16px 20px 24px}
@media(max-width:800px){article{grid-template-columns:100%}.hero{padding:24px 0}header{gap:7px}}
@media(max-width:480px){header{font-size:12px}header strong{font-size:16px}.bar,summary{padding:14px}
 .mode{font-size:11px;padding:3px 5px}.review{padding:0 14px 14px}.logo{width:25px;height:25px}}
"""

_JS = """
const copy = document.getElementById('copy');
if (copy) copy.onclick = async () => {
  const patch = document.getElementById('patch');
  try {
    await navigator.clipboard.writeText(patch.textContent);
    copy.textContent = 'Copied';
  } catch {
    window.getSelection().selectAllChildren(patch);
    copy.textContent = 'Selected';
  }
  setTimeout(() => copy.textContent = 'Copy patch', 2000);
};
"""


def _hash(text):
    return b64encode(sha256(text.encode()).digest()).decode()


def _attempt(item, latest):
    checks, review = item["checks"], item["review"]
    color = {"passed": "ok", "approved": "ok", "failed": "bad", "rejected": "bad", "error": "bad"}
    output = escape(item["output"] or "No output recorded.")
    reason = escape(item["reason"] or "")
    patch = ''
    if item.get('diff'):
        patch = '<details><summary>Attempt patch</summary><pre>' + escape(item['diff']) + '</pre></details>'
    return f"""<details name="attempts"{' open' if latest else ''}>
<summary>Attempt {int(item['number'])}<span class="tag {color.get(checks, '')}">Checks · {escape(checks.title())}</span></summary>
<div class="review"><pre>{output}</pre><div class="row">Review
<span class="tag {color.get(review, '')}">{escape(review.title())}</span></div>
<p class="reason">{reason}</p>{patch}</div></details>"""


def _patch(diff):
    if not diff:
        return '<p class="empty">No patch recorded.</p>'
    lines = []
    colors = {"-": "del", "+": "add", "@": "hunk"}
    for line in diff.split("\n"):
        color = "" if line.startswith(("--- ", "+++ ")) else colors.get(line[:1], "")
        lines.append(f'<span class="{color}">{escape(line)}</span>' if line else "")
    return '<pre id="patch" tabindex="0">' + "\n".join(lines) + "</pre>"


def render(data: dict) -> str:
    """Render an English HTML document from a run record."""
    demo = data["mode"] == "demo"
    passed = data["status"] == "passed"
    attempts = data["attempts"]
    cards = "".join(_attempt(item, i == len(attempts) - 1) for i, item in enumerate(attempts))
    cards = cards or '<p class="empty">No attempts recorded.</p>'
    if data.get('settings'):
        settings = escape(json.dumps(data['settings'], indent=2))
        cards += f'<details><summary>Run settings</summary><div class="review"><pre>{settings}</pre></div></details>'
    publication = data.get('publication', {})
    verdict = {'passed': 'Passed', 'failed': 'Failed', 'running': 'Running', 'error': 'Stopped'}[data['status']]
    notice = ''
    if passed and publication.get('status') in ('pending', 'failed'):
        verdict = 'Patch ready'
        message = 'Publication failed' if publication['status'] == 'failed' else 'Publication pending'
        notice = f'<div class="review"><p>{message}</p><pre>{escape(publication.get("error", ""))}</pre></div>'
    elif data.get('error'):
        notice = '<div class="review"><pre>' + escape(data['error']) + '</pre></div>'
    title = escape(data["title"])
    url = data["pr"]
    link = ""
    if url and re.fullmatch(r"https://github\.com/[\w-]+/[\w.-]+/pull/[1-9][0-9]*", url, re.ASCII):
        link = f'<a href="{escape(url)}" rel="noreferrer">View pull request ↗</a>'
    diff = data["diff"]
    button = '<button id="copy">Copy patch</button>' if diff else ""
    note = "Offline demo · Scripted patches, local tests and a rule-based review." if demo else "Review the patch before merging."
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-{_hash(_CSS)}'; script-src 'sha256-{_hash(_JS)}'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Dev Factory</title><style>{_CSS}</style></head>
<body><main><header><i class="logo"></i><strong>Dev Factory</strong>
<span class="mute">/ Community</span><span class="mode">{'Offline demo' if demo else 'Live run'}</span></header>
<div class="hero"><span class="tag verdict {'ok' if passed else 'bad'}">
<b aria-hidden="true">{'✓' if passed else '…' if data['status'] == 'running' else '×'}</b>{verdict}</span>
<h1>{title}</h1><div class="row meta"><span>{escape(data['source'])}</span>
<span>Base <code title="{escape(data['base'])}">{escape(data['base'][:8])}</code></span>
<span>{len(attempts)} {'attempt' if len(attempts) == 1 else 'attempts'}</span>
<span>{data['elapsed']:.2f} s elapsed</span></div></div>{notice}
<article><section><div class="bar"><h2>Verification</h2></div>{cards}</section>
<section class="patch"><div class="bar"><h2>Final patch</h2>{button}</div>{_patch(diff)}</section></article>
<footer><p>{note}</p>{link}</footer></main><script>{_JS}</script></body></html>"""
