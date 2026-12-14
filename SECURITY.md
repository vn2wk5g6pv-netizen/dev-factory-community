# Security and data flow

Run Community on projects you trust, in a disposable development environment. Use a trusted Docker daemon and image with no embedded credentials. The command inspects the local image and uses its immutable ID throughout a run. Pin `--image` by digest to select the same image across runs. A container shares its host kernel. Review generated code before use.

| Recipient | Data |
| --- | --- |
| Writer endpoint | Issue title and body, complete contents of editable files and selected read-only context. On repair: the prior diff and a check-failure notice or review reason; optional test identifiers and exception types with `--share-check-summary`. |
| Reviewer endpoint | Issue title and body, candidate diff, complete selected source and context files from the patched checkout. No writer conversation history. |
| Local test container | A read-only copy of the checked-out project with the patch applied, excluding Git metadata. It receives no host environment variables through the command. |
| Local output | JSON record and HTML report containing the full task, command, file selections, model IDs, image reference/ID/digests, attempt diffs, review comments and up to 8 KiB of test output per check, including a captured tail after a timeout. An approved result also writes a patch file before publication. |
| GitHub | Issue lookup through GitHub CLI. Only a run with `--draft-pr` can submit changed files, create a branch or open a draft. |

The live workflow keeps raw test output local. `--share-check-summary` extracts recognized test identifiers and exception types, without copying exception messages or assertion values. It is an opt-in format parser, not a guarantee of anonymization: file, module and test names can contain confidential information. Unsupported formats may produce no useful summary.

Review every file selected with `--allow` or `--context`; both lists are sent to the model endpoint. Keep acceptance tests read-only through `--context`. Do not grant edit permission to CI definitions or deployment scripts, and do not select secrets for either list. Issue text, command arguments, code and local reports can contain confidential data. Keep reports out of source control. Review your provider's retention settings. A hosted model may charge for each request.

Checks have a 150 second deadline and a 1 MiB combined output limit. The runner retains only an 8 KiB tail and terminates the check process group when the check ends. Docker runs with `--log-driver=none`, and forced container removal is attempted on success, failure and interruption. An already removed container is accepted; other removal errors stop the run before another attempt. Cleanup still depends on a working Docker daemon.

A bug report should include the platform, versions and the smallest reproducible example. For sensitive issues use GitHub private vulnerability reporting if enabled. Otherwise open an issue requesting a private contact channel without posting details or credentials.
