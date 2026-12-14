# The two requests

Both roles use `POST <DF_API_URL>/chat/completions`. The client supplies a system message and a JSON user message. The server must return a string in `choices[0].message.content`. That string must contain a single JSON object with no Markdown fencing. Each request has a 120 second timeout.

## Writer

The user message contains the following fields.

| Field | Contents |
| --- | --- |
| `task` | Issue title and body |
| `files` | Complete contents of the files selected with `--allow`; these may be edited |
| `context` | Complete contents of files selected with `--context`; these are read-only |
| `previous_attempt` | Empty on the first attempt; rejection feedback on repair, including the prior diff when a candidate passed file checks |

Return complete replacement text for each changed editable file. For example

```json
{"padding.py":"def pad(value, width):\n    return str(value).zfill(width)\n"}
```

Only keys in `files` may appear in the response. A response that edits `context` is rejected. The two selections must not overlap and share a 64,000 byte input budget. Paths must name existing regular UTF-8 files with LF line endings; symlinks are rejected. The client builds the patch. The writer has no shell or GitHub tool. A model response outside this contract stops the run.

With `--share-check-summary`, repair feedback can also contain up to ten recognized test identifiers and exception types, within 2 KiB. The parser recognizes common unittest and pytest formats in the retained output tail. It omits exception messages and assertion values; identifiers can still be sensitive. Without this option, live test output is not included in repair feedback.

## Reviewer

The live user message contains `task`, `diff` and `context`. Here `context` includes the full contents of both `--allow` and `--context` selections from the patched checkout. The reviewer receives a separate request without writer history or test output. A rejection can request a second candidate. The `approved` decision must be a JSON boolean with a nonempty explanation.

```json
{"approved": false, "reason": "Padding before a minus sign changes -7 to 0-7. The issue requires -07."}
```

## Limits

Issue text is limited to 16,000 characters and the client reads up to 512 KiB per model response. Each check has a 150 second deadline and a 1 MiB combined output limit. Exceeding the output limit fails the check; a timeout stops the run with an error and keeps the captured output tail locally. At most the final 8 KiB of output is retained. The check process group is terminated on exit, and container removal is attempted in cleanup. An already removed container is accepted; other removal errors stop the run. Docker's logging driver is disabled.

The local test image is inspected before the workflow starts. Checks use that immutable image ID rather than resolving the supplied tag again. The record includes the original reference, ID and any repository digests reported by Docker.

## Records and publication

Checkpoints record the full task, base revision, test command, model IDs, editable/context paths, image information and each diff that passed file checks. `status` describes patch validation; `publication.status` describes the optional GitHub write. An accepted patch is saved before publication begins. If publication fails, `status` stays `passed`, `publication.status` becomes `failed` and the CLI exits with code 2. The local patch and reports remain available.

Checkpoint writes replace each JSON, HTML or patch file atomically. They are separate replacements; readers can observe files from adjacent checkpoints. This does not provide power-loss durability. A preflight error can occur before the first checkpoint. Later handled errors retain the latest completed work when the output directory remains writable.

Network and service errors stop the current run. There is no resume or publish-saved command. A new invocation starts again and can reuse a matching open draft. A draft is keyed to the issue and base revision; when reusing its branch, the parent commit and full Git tree must match the newly checked candidate.
