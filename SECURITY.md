# Security and data flow

Run Community on projects you trust, in a disposable development environment. Use a trusted Docker daemon and image with no embedded credentials. Pin the image by digest for repeatable checks. A container shares its host kernel. Review generated code before use.

| Recipient | Data |
| --- | --- |
| Writer endpoint | Issue title and body, complete contents of each allowed file and, on repair, the prior diff plus a failure summary or review reason |
| Reviewer endpoint | Issue title and body, candidate diff |
| Local test container | A read-only copy of the checked-out project with the patch applied, excluding Git metadata. It receives no host environment variables through the command. |
| Local output | JSON record and HTML report with the patch, review comments and up to the final 8 KiB of test output. A passing run also writes a patch file. |
| GitHub | Issue lookup through GitHub CLI. Only a run with `--draft-pr` can submit changed files, create a branch or open a draft. |

The live workflow keeps raw test output local. Review file contents before allowing them. Source files and issue descriptions can contain confidential data. Do not select tests, secrets, CI definitions or deployment scripts. Keep reports out of source control. Review your provider's retention settings. A hosted model may charge for each request.

A bug report should include the platform, versions and the smallest reproducible example. For sensitive issues use GitHub private vulnerability reporting if enabled. Otherwise open an issue requesting a private contact channel without posting details or credentials.
