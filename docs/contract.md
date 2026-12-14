# The two requests

Both roles use `POST <DF_API_URL>/chat/completions`. The client supplies a system message and a JSON user message. The server must return a string in `choices[0].message.content`. That string must contain a single JSON object with no Markdown fencing. Each request has a 120 second timeout.

## Writer

The user message contains `task`, `files` and `previous_attempt`. Return complete replacement text for each changed file. For example

```json
{"padding.py":"def pad(value, width):\n    return str(value).zfill(width)\n"}
```

Only specified source files can change. The client builds the patch. The writer has no shell or GitHub tool. A model response outside this contract stops the run.

## Reviewer

The user message contains only `task` and `diff`. A rejection can request a second candidate. The decision must be a JSON boolean with a nonempty explanation.

```json
{"approved": false, "reason": "Padding before a minus sign changes -7 to 0-7. The issue requires -07."}
```

## Limits

Issue text is limited to 16,000 characters and the client reads up to 512 KiB per model response. The Docker command times out after 150 seconds. Network and service errors require a new run. A draft is keyed to the issue and base revision. When reusing a branch, the parent commit and full Git tree must match the checked candidate.
