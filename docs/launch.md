# Launch drafts

**Status: draft, not published.** Publish after the `v0.2.0` release and the first-run issue form are available. Nothing in this file has been posted externally.

## Metadata

Description:

```text
Turn one GitHub issue into a patch checked by tests and a separate AI review. Limit editable files and optionally open a draft PR.
```

Topics:

```json
["ai", "developer-tools", "code-review", "cli", "python", "docker", "github-issues", "test-automation"]
```

## English announcement

Dev Factory Community is a CLI for developers who already have a reproducible test for a small GitHub issue. Choose which files a model may edit and provide tests as read-only context. Candidates run through Docker checks and a separate model review; opening a draft PR is optional.

The local report records attempt diffs, check results and run settings. An approved patch is saved before GitHub publication, so a publication error leaves the checked result available locally.

The [offline demo](https://github.com/vn2wk5g6pv-netizen/dev-factory-community#try-the-demo) uses scripted patches and a rule-based reviewer. Git and tests are real; the demo does not call an AI model. A live run needs your model endpoint, Docker and GitHub CLI. A real-issue success rate has not been measured here.

[Install and try it](https://github.com/vn2wk5g6pv-netizen/dev-factory-community#install). If you run it on one of your own issues, [share the result](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/issues/new?template=first-run.yml), including failures and anything you had to fix manually. Remove private code and credentials before sharing.

## Russian Telegram draft

Dev Factory Community — небольшой CLI для задач в GitHub, по которым уже есть воспроизводимый тест. Указываешь, какие файлы модель может менять. Тесты и нужный контекст можно дать только для чтения.

Изменения проходят проверки в Docker и отдельный запрос к модели на ревью. В локальном отчёте видны результаты проверок и патчи по попыткам. Принятый патч сохраняется до публикации в GitHub и остаётся доступен при ошибке публикации. Создание черновика PR включается отдельным флагом.

В демо заранее заданы патчи и правило ревью, модель не вызывается. Git и тесты работают по-настоящему. Для своей задачи нужны Docker, GitHub CLI и совместимый endpoint модели. Замера успешности на реальных задачах пока нет.

[Установка и пример запуска](https://github.com/vn2wk5g6pv-netizen/dev-factory-community#install). Если попробуешь на своей задаче, [расскажи о результате](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/issues/new?template=first-run.yml): что сработало, где остановилось, что пришлось поправить руками. Перед отправкой убери приватный код и ключи из примера.

## Technical follow-ups

### Let the model read tests without permission to edit them

Show `--allow src/padding.py --context tests/test_padding.py`. Explain the separate editable/context payloads and demonstrate that a response attempting to modify a context file is rejected. Use `tests/test_model_context.py` as reproducible evidence; label mocked model responses. Do not imply that a file restriction proves the generated logic is correct.

### Keep an approved patch when publication fails

Demonstrate `tests.test_recovery.RecoveryTest.test_publish_error_keeps_checked_patch_and_report`: deliberately simulate a GitHub failure after checks and review pass. Show the saved patch, `status: passed`, `publication.status: failed` and exit code 2. Label this as a simulated service failure; there is no saved-patch publication or resume command.

## Evidence and release links

- [README and constraints](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/blob/main/README.md)
- [CI runs](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/actions/workflows/ci.yml)
- [Implementation in PR #1](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/pull/1)
- [Context regression tests](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/blob/main/tests/test_model_context.py)
- [Recovery regression tests](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/blob/main/tests/test_recovery.py)
- [v0.2.0 release](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/releases/tag/v0.2.0) — use after publication; do not describe it as released before that.

Automated test counts describe implementation checks, not tasks solved by a real model. The [20-issue evaluation protocol](https://github.com/vn2wk5g6pv-netizen/dev-factory-community/blob/main/docs/evaluation.md) has no completed benchmark results.
