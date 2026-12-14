# Changelog

## 0.2.0

### Changes

- Add repeatable `--context` files for both model roles. They remain read-only and share the 64,000 byte budget with editable files. The reviewer now receives complete selected files from the patched checkout alongside the diff.
- Add opt-in `--share-check-summary` for recognized failing test identifiers and exception types. Raw test output stays local; identifiers may still be sensitive.
- Save checkpoints with the task, run settings and each applied attempt's diff. Preserve the accepted patch before GitHub publication, and report publication failure separately from patch validation.
- Bound combined check output to 1 MiB while retaining an 8 KiB tail. Keep the 150 second deadline, terminate the check process group on exit and preserve the output tail on timeout.
- Resolve the local Docker image to an immutable ID for all attempts and record its identity. Disable container logging and confirm container cleanup after success, failure or interruption.
- Reject output directories inside the source repository. Report saved artifact paths after errors and return exit code 130 for user interruption.

These workflow changes were introduced in [PR #1](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/pull/1).

### Packaging and documentation

- Document installation from the `v0.2.0` GitHub tag in a virtual environment, and provide a first-run feedback form.
- Build and publish versioned GitHub release artifacts after CI passes, with a clean wheel-install check and SHA-256 checksums. Published assets are not overwritten.
- Clarify the intended audience, scripted demo, data flow and recovery limits. Add a [protocol for evaluating 20 real issues](docs/evaluation.md).

The evaluation protocol has not been completed. The demo uses scripted responses, and automated service fixtures do not measure a real model's success rate. There is no resume or saved-patch publication command, automatic merge or deployment.

## 0.1.0

- Introduce a CLI for one GitHub issue, editable-file restrictions, up to two proposals, Docker checks and a separate model review.
- Add local HTML/JSON reports, an approved patch file and optional draft PR publication.
- Include an offline scripted demo, synthetic service tests and a Docker integration check in CI.
