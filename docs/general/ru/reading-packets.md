# Reading packet

- Статус: принято, 2026-11-23. Решение — [ADR-0027](../../adr/ru/0027-adr-groups-and-reading-packets.md).
- Один реестр. Строка — файл и пакеты, в которые он входит. Текст остаётся в исходном файле.
- Пакет для кода — английский. На задание читают каждую строку, в ячейке пакетов которой названо это задание, и не читают остальное дерево.
- Открытые вопросы решением не являются. Строк им здесь нет. `slice-1` не решает пороги похожести, настройки из чата и пересборку векторов.

Календаря нет. Проектную документацию приводят в соответствие на revision trigger: добавлен ADR или изменён текст его решения; спецификация принята или изменён её текст; слайс реализован или это поведение изменилось; замечено расхождение русской фразы и английской; зафиксировано публикуемое состояние главной линии, и это изменение меняет картинку слепка. Обновляют файлы, которых изменение касается, на обоих языках, и строки реестра для этих файлов.

Список чтения для человека — раздел «Как читать людям» в [README.md](../../README.md). Это не пакет для кода. Инструкция владельца продукта стоит в этом списке. Строки ей здесь нет. Агент по ней задание не исполняет ([ADR-0040](../../adr/ru/0040-product-owner-instruction.md)). Список отраслевых слов тоже стоит в этом человеческом списке. Строки ему здесь нет, и слово глоссария он не выбирает ([ADR-0041](../../adr/ru/0041-industry-words.md)).

`slice-1` открыт для реализации. [specs/en/0001-one-locate.md](../../specs/en/0001-one-locate.md) принят. [specs/en/0002-assert-and-batch.md](../../specs/en/0002-assert-and-batch.md) принят. Его пакет — `slice-2`. Его исполнитель ждёт, пока слайс 1 будет готов. [specs/en/0003-coverage-and-find.md](../../specs/en/0003-coverage-and-find.md) принят. Его пакет — `slice-3`. Его исполнитель ждёт, пока слайс 2 будет готов. [specs/en/0004-drafts.md](../../specs/en/0004-drafts.md) принят. Его пакет — `slice-4`. Его исполнитель ждёт, пока слайс 3 будет готов. [specs/en/0005-retire-restore-validity.md](../../specs/en/0005-retire-restore-validity.md) принят. Его пакет — `slice-5`. Его исполнитель ждёт, пока слайс 4 будет готов. [specs/en/0006-vectors.md](../../specs/en/0006-vectors.md) принят. Его пакет — `slice-6`. Его исполнитель ждёт, пока слайс 5 будет готов. [specs/en/0007-telegram.md](../../specs/en/0007-telegram.md) принят. Его пакет — `slice-7`. Его исполнитель ждёт, пока слайс 6 будет готов. [specs/en/0008-routing-ai-model.md](../../specs/en/0008-routing-ai-model.md) принят. Его пакет — `slice-8`. Его исполнитель ждёт, пока слайс 7 будет готов. [specs/en/0009-composition-and-runtime.md](../../specs/en/0009-composition-and-runtime.md) принят. Его пакет — `slice-9`. Его исполнитель ждёт, пока слайс 8 будет готов.

`operator-guide` — для текста инструкции устанавливающему. Самого текста ещё нет. Он в предварительном списке поздней версии в [открытых вопросах](open-questions.md). Во время слайсов 1–9 этот пакет не запускать. `security-pass` — ревизия безопасности использования, не слайс кода. `plan-revision` — на revision trigger; кроме строк таблицы читают файлы, которые называет этот revision trigger. `snapshot` — картинка комплекса на последнюю фиксацию. Это не пакет для кода и не источник требований. Его читают, когда эту картинку обновляют. `orchestrator` — инструкция роли, которая запускает исполнителей слайсов. Исполнителем может быть человек или агент. Это не пакет для кода. Исполнитель слайса читает пакет этого слайса.

| Файл | Пакеты |
|---|---|
| [specs/en/0001-one-locate.md](../../specs/en/0001-one-locate.md) | slice-1 |
| [specs/en/0002-assert-and-batch.md](../../specs/en/0002-assert-and-batch.md) | slice-2 |
| [specs/en/0003-coverage-and-find.md](../../specs/en/0003-coverage-and-find.md) | slice-3 |
| [specs/en/0004-drafts.md](../../specs/en/0004-drafts.md) | slice-4, slice-5 |
| [specs/en/0005-retire-restore-validity.md](../../specs/en/0005-retire-restore-validity.md) | slice-5 |
| [specs/en/0006-vectors.md](../../specs/en/0006-vectors.md) | slice-6 |
| [specs/en/0007-telegram.md](../../specs/en/0007-telegram.md) | slice-7 |
| [specs/en/0008-routing-ai-model.md](../../specs/en/0008-routing-ai-model.md) | slice-8 |
| [specs/en/0009-composition-and-runtime.md](../../specs/en/0009-composition-and-runtime.md) | slice-9 |
| [general/en/ontology.md](../en/ontology.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-8 |
| [general/en/schema.md](../en/schema.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-6, slice-7, slice-8, slice-9, snapshot |
| [adr/en/0021-interface-language.md](../../adr/en/0021-interface-language.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-7 |
| [adr/en/0028-one-placed-in.md](../../adr/en/0028-one-placed-in.md) | slice-1 |
| [adr/en/0016-agent-workspace.md](../../adr/en/0016-agent-workspace.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-6, slice-7, slice-8, slice-9, orchestrator |
| [general/en/operator-guide-plan.md](../en/operator-guide-plan.md) | operator-guide, security-pass |
| [general/en/settings.md](../en/settings.md) | operator-guide, slice-6, slice-9 |
| [general/en/security.md](../en/security.md) | operator-guide, security-pass |
| [adr/en/0013-process-secrets.md](../../adr/en/0013-process-secrets.md) | operator-guide, security-pass, slice-9 |
| [adr/en/0014-telegram-channel.md](../../adr/en/0014-telegram-channel.md) | operator-guide, slice-7, slice-9 |
| [adr/en/0015-runtime-and-stack.md](../../adr/en/0015-runtime-and-stack.md) | operator-guide, slice-6, slice-9 |
| [adr/en/0017-archive-encryption.md](../../adr/en/0017-archive-encryption.md) | operator-guide, security-pass |
| [adr/en/0024-settings-catalog.md](../../adr/en/0024-settings-catalog.md) | operator-guide, slice-9 |
| [adr/en/0025-routing-model-preference.md](../../adr/en/0025-routing-model-preference.md) | operator-guide, slice-8 |
| [adr/en/0011-security-baseline.md](../../adr/en/0011-security-baseline.md) | security-pass |
| [adr/en/0005-sensitivity-classes.md](../../adr/en/0005-sensitivity-classes.md) | security-pass, slice-2, slice-7 |
| [adr/en/0006-multi-command-hitl.md](../../adr/en/0006-multi-command-hitl.md) | slice-2 |
| [adr/en/0018-replies-and-router-boundary.md](../../adr/en/0018-replies-and-router-boundary.md) | security-pass, slice-5, slice-8 |
| [AGENTS.md](../../AGENTS.md) | plan-revision |
| [adr/en/0026-english-terms-and-coding-copy.md](../../adr/en/0026-english-terms-and-coding-copy.md) | plan-revision |
| [adr/en/0027-adr-groups-and-reading-packets.md](../../adr/en/0027-adr-groups-and-reading-packets.md) | plan-revision |
| [adr/en/0029-no-thesaurus.md](../../adr/en/0029-no-thesaurus.md) | plan-revision |
| [adr/en/0030-project-documentation.md](../../adr/en/0030-project-documentation.md) | plan-revision |
| [adr/en/0031-snapshot.md](../../adr/en/0031-snapshot.md) | plan-revision, snapshot |
| этот файл | plan-revision |
| [general/en/architecture.md](../en/architecture.md) | snapshot |
| [general/en/stack.md](../en/stack.md) | slice-7, slice-8, slice-9, snapshot |
| [snapshot/en/README.md](../../snapshot/en/README.md) | snapshot |
| [snapshot/en/c4-context.md](../../snapshot/en/c4-context.md) | snapshot |
| [snapshot/en/c4-container.md](../../snapshot/en/c4-container.md) | snapshot |
| [snapshot/en/deployment.md](../../snapshot/en/deployment.md) | snapshot |
| [snapshot/en/physical-schema.md](../../snapshot/en/physical-schema.md) | snapshot |
| [adr/en/0032-orchestrator.md](../../adr/en/0032-orchestrator.md) | plan-revision, orchestrator |
| [adr/en/0038-dispatcher.md](../../adr/en/0038-dispatcher.md) | plan-revision, orchestrator |
| [adr/en/0039-missing-gate-tool.md](../../adr/en/0039-missing-gate-tool.md) | plan-revision, orchestrator |
| [adr/en/0040-product-owner-instruction.md](../../adr/en/0040-product-owner-instruction.md) | plan-revision |
| [adr/en/0041-industry-words.md](../../adr/en/0041-industry-words.md) | plan-revision |
| [adr/en/0033-sequential-slice-development.md](../../adr/en/0033-sequential-slice-development.md) | plan-revision |
| [adr/en/0034-one-repository.md](../../adr/en/0034-one-repository.md) | plan-revision, slice-9 |
| [adr/en/0035-closed-lists-by-check.md](../../adr/en/0035-closed-lists-by-check.md) | plan-revision |
| [adr/en/0036-statements-select-nodes.md](../../adr/en/0036-statements-select-nodes.md) | plan-revision, slice-2, slice-3 |
| [adr/en/0037-find-expands-the-set.md](../../adr/en/0037-find-expands-the-set.md) | plan-revision, slice-3, slice-6, slice-8 |
| [adr/en/0019-word-coverage.md](../../adr/en/0019-word-coverage.md) | slice-3, slice-6, slice-8 |
| [adr/en/0002-sqlite-system-of-record.md](../../adr/en/0002-sqlite-system-of-record.md) | slice-6 |
| [adr/en/0022-similarity-thresholds-later.md](../../adr/en/0022-similarity-thresholds-later.md) | slice-6 |
| [adr/en/0020-draft-reply-thread.md](../../adr/en/0020-draft-reply-thread.md) | slice-4, slice-7 |
| [adr/en/0023-cancel-command.md](../../adr/en/0023-cancel-command.md) | slice-4, slice-8 |
| [adr/en/0003-deterministic-pipeline.md](../../adr/en/0003-deterministic-pipeline.md) | slice-8 |
| [adr/en/0007-outbox-and-scheduler.md](../../adr/en/0007-outbox-and-scheduler.md) | slice-5, slice-7 |
| [adr/en/0042-outbox-retry-limit.md](../../adr/en/0042-outbox-retry-limit.md) | plan-revision, slice-7, slice-9 |
| [adr/en/0043-gates-that-join-later.md](../../adr/en/0043-gates-that-join-later.md) | slice-6, slice-7, slice-8, slice-9 |
| [general/en/orchestrator.md](../en/orchestrator.md) | orchestrator |
| [specs/en/README.md](../../specs/en/README.md) | orchestrator |
