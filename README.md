# Dev Factory Community

[![CI](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/actions/workflows/ci.yml/badge.svg)](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/actions/workflows/ci.yml)

**Give a coding agent one GitHub issue. Get a patch you can check.**

Community is a CLI for developers and maintainers who already have tests for a small GitHub issue.

Choose which source files the writer can edit, which files it can read for context and which tests it must pass. A second model reviews the diff and selected files against the original issue. You get a local report for both attempts and, if you ask for it, a draft pull request.

[Install](#install) · [Try the demo](#try-the-demo) · [Use a real issue](#use-a-real-issue) · [How checks work](#how-checks-work) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

![Offline run. A test rejects a misplaced minus sign. A second patch passes all six tests.](docs/preview.gif)

## Install

You need Python 3.10+ and Git 2.28+ on Linux or macOS. Install the tagged version in a virtual environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install "git+https://github.com/vn2wk5g6pv-netizen/dev-factory-community.git@v0.2.0"
dev-factory --help
```

Keep the environment active for the commands below. For a local source checkout, use `python3 -m pip install .` inside the environment instead.

## Try the demo

```sh
dev-factory demo
```

**The demo uses scripted patches and a rule-based reviewer. It does not call an AI model.** It creates a real Git repository and runs real Python tests. No model key, Docker daemon or GitHub account is needed. From a source checkout, `python3 -m dfcommunity demo` also works without installation.

The task looks simple. Pad an integer with zeros so that `pad(-7, 3)` returns `"-07"`. The first candidate returns `"0-7"`. One of six tests catches it. The next candidate starts from the same commit and fixes the sign.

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
  --allow src/padding.py --context tests/test_padding.py \
  --image python:3.12-slim \
  -- python -B -m unittest discover -s tests
```

For a hosted endpoint, use HTTPS and supply `DF_API_KEY` through your environment. Provider charges may apply. Review [what leaves your machine](SECURITY.md) first. The container runs as a non-root user without network access. Its working directory is read-only and it can write temporary files in `/tmp`.

Repeat `--allow` for each editable file and `--context` for read-only source or test files. The lists must not overlap. Both lists require existing UTF-8 files with LF line endings, plain relative names and a combined size up to 64,000 bytes. Put acceptance tests in `--context`. Both models receive the selected context; only files in `--allow` can change. Model responses must contain a plain JSON object. See the [request and review contract](docs/contract.md).

After failed checks, a repair receives the prior diff and a failure notice. Add `--share-check-summary` before `--` to include recognized failing test identifiers and exception types. Exception messages and raw logs stay local. Identifiers can themselves contain sensitive information; review your test names before enabling this option.

The command inspects the local Docker image before starting the workflow and uses its immutable image ID for all attempts. The original reference, ID and available repository digests are recorded. Use a digest as `--image` to select the same image across runs.

### Opening a draft

The command above only reads GitHub. Add `--draft-pr` **before** the `--` separator to authorize remote writes for that run. It can create a branch and a draft PR after tests and review pass. It requires write access. Do this only in repositories where the new branch is safe to run through your CI.

The local base must match the default branch on GitHub. Repeating a run can reuse a matching open draft. A conflicting branch stops publication. There is no automatic merge or deployment.

## How checks work

1. Read the issue, take a clean copy of the current Git revision and send the selected editable files and read-only context to the writer along with the task.
2. Compute a diff locally. Check the actual paths and file modes in Git's index before writing the candidate into the temporary checkout.
3. Run your command in the selected Docker image. A failed test skips review. On passing tests, a fresh reviewer request examines the issue, diff and full selected files from the patched checkout.
4. Allow one repair. A repeated rejected diff stops the run. A changed base also stops the run.
5. Save checkpoints as the workflow progresses. Save `change.patch` once checks and review pass, before any publication. If requested, replay the reviewed diff on a fresh checkout before creating the draft.

Checks stop after 150 seconds or when combined standard output and error exceed 1 MiB. Only an output tail of up to 8 KiB is retained. The check process group is terminated when the check ends, and Docker cleanup is attempted after every outcome. Container logging is disabled. A passing check means your command returned zero within these limits. Choose tests that cover the requirement. Read the diff before merging.

### Reports and errors

Use `--out` with a new directory outside the target checkout to keep results at a chosen path. Otherwise results go to a temporary directory. `run.json` and `report.html` include the original task, base commit, test command, model IDs, selected file paths, image identity and attempt diffs. The report separates patch validation from publication.

If tests and review pass but GitHub publication fails, the command exits with code 2. The record keeps `status: passed` and `publication.status: failed`; the approved patch and reports remain available. After a later model or check error, completed checkpoints remain. Preflight errors can occur before a report exists. There is no resume or saved-patch publication command; starting again runs the workflow again.

| Exit | Meaning |
| --- | --- |
| 0 | Checks and review passed; any requested draft publication succeeded |
| 1 | No candidate passed both checks and review |
| 2 | Input, environment or service error |
| 130 | Interrupted by the user |

## First real run

Tried Community on your own issue? [Share the result](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/issues/new?template=first-run.yml), whether the run passed or failed. Include the version, what you tried and what happened. Use a minimal example that you can share publicly; review the [data guidance](SECURITY.md) before attaching reports or logs.

## Contributing

Run `python3 -m unittest discover -v` from the repository root. The tests use temporary Git repositories, a loopback HTTP fixture and simulated service calls. CI also runs the optional integration test with real Docker. These checks do not require cloud credentials and do not measure a model's success rate on real issues. [Contribution guide](CONTRIBUTING.md) · [Real-issue evaluation protocol](docs/evaluation.md)

Released under the [Apache License 2.0](LICENSE).
