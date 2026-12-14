# Dev Factory Community

[![CI](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/actions/workflows/ci.yml/badge.svg)](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/actions/workflows/ci.yml)

**Give a coding agent one GitHub issue. Get a patch you can check.**

Choose which source files the writer can edit and which tests it must pass. A second model reviews the diff against the original issue. You get a local report for both attempts and, if you ask for it, a draft pull request.

[Try the demo](#try-the-demo) · [Use a real issue](#use-a-real-issue) · [How checks work](#how-checks-work) · [Security](SECURITY.md)

![Offline run. A test rejects a misplaced minus sign. A second patch passes all six tests.](docs/preview.gif)

## Try the demo

You need Python 3.10+ and Git 2.28+ on Linux or macOS. The demo runs offline with the Python standard library. From this directory, run

```sh
python3 -m dfcommunity demo
```

Or install the command from a local copy with `python3 -m pip install .` inside a virtual environment. Run `dev-factory demo` from anywhere.

The task looks simple. Pad an integer with zeros so that `pad(-7, 3)` returns `"-07"`. The first candidate returns `"0-7"`. One of six tests catches it. The next candidate starts from the same commit and fixes the sign. The demo uses scripted patches and a rule-based reviewer. It creates a real Git repository and runs real Python tests. No model key, Docker daemon or GitHub account is needed.

Open the printed **report.html** path in your browser. Expand attempt 1 to see the failing assertion. To reproduce the accepted change on a fresh example, run

```sh
python3 -m dfcommunity demo --out /tmp/df-demo
cd /tmp/df-demo/example
git apply ../change.patch
python3 -m unittest -v
```

Choose a new directory for each run. The example is a disposable copy.

## Use a real issue

Start with a small trusted repository and an issue that already has a reproducible test. Use a clean checkout with a GitHub.com origin. Authenticate GitHub CLI (`gh`) and start Docker. Have a local test image with the needed dependencies. The example below assumes the target uses standard library tests.

Configure a Chat Completions compatible endpoint. Replace the two model IDs with names served by your endpoint. You can point both roles to the same model. They receive separate requests with separate contexts. The endpoint must accept JSON responses in the assistant message content.

```sh
export DF_API_URL=http://127.0.0.1:8000/v1
export DF_MODEL=your-writer-model
export DF_REVIEW_MODEL=your-review-model
docker pull python:3.12-slim
python3 -m dfcommunity run --repo ../your-project --issue 42 \
  --allow src/padding.py --image python:3.12-slim \
  -- python -B -m unittest discover -s tests
```

For a hosted endpoint, use HTTPS and supply `DF_API_KEY` through your environment. Provider charges may apply. Review [what leaves your machine](SECURITY.md) first. The container runs as a non-root user without network access. Its working directory is read-only and it can write temporary files in `/tmp`.

Repeat `--allow` for each editable file. Limit the selection to existing UTF-8 source files with LF line endings, plain relative names and a combined size up to 64 KB. Keep acceptance tests outside the list. Model responses must contain a plain JSON object. See the [request and review contract](docs/contract.md).

### Opening a draft

The command above only reads GitHub. Add `--draft-pr` **before** the `--` separator to authorize remote writes for that run. It can create a branch and a draft PR after tests and review pass. It requires write access. Do this only in repositories where the new branch is safe to run through your CI.

The local base must match the default branch on GitHub. Repeating a run can reuse a matching open draft. A conflicting branch stops publication. There is no automatic merge or deployment.

## How checks work

1. Read the issue, take a clean copy of the current Git revision and send only the selected source files to the writer along with the task.
2. Compute a diff locally. Check the actual paths and file modes in Git's index before writing the candidate into the temporary checkout.
3. Run your command in the selected Docker image. A failed test skips review. On passing tests, a fresh reviewer request examines the issue and the diff.
4. Allow one repair. A repeated rejected diff stops the run. A changed base also stops the run.
5. Save the report and the JSON record. Save `change.patch` only when the checks pass and the reviewer approves. If requested, replay the reviewed diff on a fresh checkout before creating the draft.

A passing check means your command returned zero. Choose tests that cover the requirement. Read the diff before merging.

| Exit | Meaning |
| --- | --- |
| 0 | Checks passed and the patch was approved |
| 1 | No candidate passed both checks and review |
| 2 | Input, environment or service error |

## Contributing

Run `python3 -m unittest discover -v` from the repository root. The tests use temporary Git repositories, a loopback HTTP fixture and simulated GitHub and Docker calls. They do not require cloud credentials. [Contribution guide](CONTRIBUTING.md)

Released under the [Apache License 2.0](LICENSE).
