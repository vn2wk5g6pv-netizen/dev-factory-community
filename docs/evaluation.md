# Real-issue evaluation protocol

Status: this is a protocol, not a completed benchmark. No results for a 20-issue live evaluation are reported here. The offline demo and automated model fixtures use scripted responses; they verify workflow behavior, not a real model's ability to solve issues.

## Fix the inputs before running

Select 20 real GitHub issues before inspecting model results. Record each issue URL, title/body and exact base commit. Use trusted projects within the current scope: existing text files, a combined editable/context selection up to 64,000 bytes and a test command that fits the container limits. Record exclusions before running so unsupported tasks are visible.

Freeze an acceptance test for each requirement and verify that it fails for the expected reason on the base commit. Keep these tests outside `--allow`; they may be included in `--context`. Record the file selections, test command, image digest, Community commit, provider/model IDs and whether summaries are shared. Do not change these inputs after seeing an attempt. Record any later experiment separately.

## Run and assess each issue

1. Use a clean checkout at the recorded base and the documented `run` command, with a new `--out` directory. Start without `--draft-pr` so patch quality and publication can be assessed separately.
2. Allow the normal maximum of two proposals. Keep failed runs and service errors in the results. A manual retry is an additional run, not a replacement for the first result.
3. For an approved patch, apply it to a fresh copy of the same base. Repeat the acceptance and regression checks with the recorded image ID. Have a human inspect the requirement, diff and test coverage; model approval alone is not acceptance.
4. Record the outcome and artifact locations. If publication is tested, record its result separately, including any branch or draft created before an error.

## Result record

Create one record per issue, including failures. Leave unavailable measurements blank and explain why; do not estimate them from the offline demo.

| Field | What to record |
| --- | --- |
| Task | Issue URL, exact title/body, base commit and frozen acceptance test |
| Environment | Community commit, run date, OS, Python/Git/Docker versions |
| Model setup | Provider, writer/reviewer model IDs and summary-sharing choice |
| Inputs | Editable/context paths, test command, image reference/ID/digests |
| Baseline | Expected failing assertion and reproduction result |
| Workflow | Exit code, patch status, number of attempts and failure reason |
| Independent check | Fresh application result, acceptance/regression results, human decision and reason |
| Publication | Not requested, confirmed draft URL or error; separate from patch acceptance |
| Time and cost | Wall time, human setup/review time, provider-reported usage and cost with currency; identify unavailable usage |
| Evidence | Local `run.json`, `report.html`, accepted patch if any, independent check results |

The primary result is the number of human-accepted fixes out of the 20 preselected issues, with every issue accounted for. Also report first-attempt acceptance, failed checks, reviewer rejections, service errors and publication outcomes. Report time and cost only for measured runs and state which costs are included. Keep private issue text, source and logs out of public result tables.
