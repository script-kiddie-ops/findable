# Слайс 2. Обычный `assert` и пачка

- Статус: принято, 2026-11-30. Эта приёмка не заполняет `app/`. Исполнитель ждёт, пока слайс 1 будет готов. Запускает его оркестратор.
- Правка: 2026-12-03. Этот слайс добавляет `inbound_messages` и два внешних ключа, которые слайс 1 не объявлял.
- Источники: [онтология](../../general/ru/ontology.md) — command, класс и несколько command; [схема](../../general/ru/schema.md) — `statements`, `inbound_messages` и одна транзакция; каталог ответов [ADR-0021](../../adr/ru/0021-interface-language.md); секреты [ADR-0005](../../adr/ru/0005-sensitivity-classes.md); потолок списка [ADR-0006](../../adr/ru/0006-multi-command-hitl.md); значение утверждения остаётся текстом [ADR-0036](../../adr/ru/0036-statements-select-nodes.md).
- Проверки, когда появится дерево приложения: [ADR-0016](../../adr/ru/0016-agent-workspace.md). Этот файл сканер не добавляет.

Command приходят структурой. Ничто в этом слайсе не читает Telegram и не вызывает AI model. База — временный файл SQLite. Пишет одно соединение. `apply_locate` слайса 1 остаётся как задан. Этот слайс добавляет `apply_commands`.

## В этом слайсе

1. Обычный `assert` на актуальном узле, который вызывающий уже назвал по id. Значение — текст. Объект узлом не становится.
2. Список независимых command `locate` и `assert`, одна correlation, одно входящее сообщение. `command_cap` равен 5. Функция получает это число аргументом и файл настроек не читает.
3. Те же `chat_id` и `telegram_message_id` ещё раз. Второй пачки нет.
4. Секретная command снимается до какой-либо строки базы этой command. Ответ называет вид и не содержит значения. Следующие command списка всё равно исполняются.
5. То же актуальное утверждение ещё раз. Нового event нет.

`locate` в списке следует слайсу 1 для нового листа и для того же места, включая те ответы. Correlation и входящее сообщение у него общие с пачкой. Вторую correlation он не открывает.

## Не в этом слайсе

Это задаёт поздний слайс. Такая command ничего не пишет. Command, уже зафиксированные в этом вызове, остаются. Хвост после остановившей command не исполняется и не хранится.

- `find`, `retire`, `restore`, `cancel`, `expire` и `synonyms`.
- `sensitivity` `personal`. Секрет в этом слайсе есть; подтверждения личного нет.
- `valid_until`. Пояс домохозяйства и планировщик позже.
- Новый узел у `assert` (`node.id` пустой), новый предок, спор места родителя, несколько кандидатов, покрытие слов, векторы, FTS.
- `outbox`, `drafts`, `ops_events`. Отказ секрету в этом слайсе — только возвращённая фраза. Строки `ops_events` и `outbox` для этого отказа из схемы ждут слайса Telegram.
- `heard_alias`, routing AI model, long polling.
- Пороги похожести и правка настроек из чата.

`not_in_slice` побеждает, когда command попадает в этот список, даже если предусловие тоже сломано.

## Вход вызывающего

Тест сначала вставляет `actors` и `chats` и передаёт их id. `interface_language` — `ru` или `en`. `observed_at` и `recorded_at` — текст ISO-8601 UTC от вызывающего. `telegram_message_id` задаёт вызывающий. Тип SQLite у идентификатора Telegram этот слайс не назначает сверх столбца схемы.

`command_cap` равен 5. Список длиннее — `rejected` с `over_cap` и ни одной записи, в том числе без строки `inbound_messages`. Вызывающий этого слайса обновление канала ещё не принял. Слайс 8, после того как обновление принято, оставляет строку inbound, household-event не пишет и шлёт каталожную фразу про слишком много command. Пустой список — `rejected` с `empty_batch` и ни одной записи. Слайс 8 шлёт каталожную фразу про пустой список command и оставляет строку inbound.

Каждая command — `locate` или `assert`. `sensitivity` — `ordinary` либо `secret` у command, которую этот слайс снимает. `valid_until` нет и `synonyms` нет.

`locate` несёт `relation = placed-in`, id `parent` и `ancestors` списком id. Список может быть пустым. Правила узла — из слайса 1.

`assert` несёт `node.id` существующего узла, `statement.predicate` и `statement.value`. Обе строки непустые. Хранятся как переданы. Этот слайс их не обрезает и регистр не сводит. `ancestors` может быть пустым. Непустой список — проверка: каждый id существует и является предком субъекта в `closure` с `depth > 0`. `parent` и `relation` отсутствуют. Имя в ответе — хранимое `canonical_name`.

Секретная command несёт `sensitivity = secret`, `secret_kind` один из `password`, `document_or_card`, `payment`, `account_balance`, и значение только затем, чтобы тест показал, что оно не сохранено. Результат значение не повторяет.

## Что возвращает функция

`sqlite3` касается только модуль `store`. `apply_commands` выполняет записи и возвращает один исход на command, в порядке вызывающего, и исход пачки. `render_command_replies` склеивает фразы каталога одним переводом строки. Каталоги перевода aiogram не используются.

| Исход | Когда | Ситуация ответа |
|---|---|---|
| `recorded` | `assert` зафиксирован или зафиксирован новый лист слайса 1 | Утверждение или блок новой вещи слайса 1 |
| `unchanged` | То же актуальное утверждение или то же место слайса 1 | Уже записал или Уже там |
| `refused` | Секрет снят | Отказ секрету |
| `not_in_slice` | Список выше | Фразы каталога нет |
| `rejected` | Сломанное предусловие, `over_cap` или `empty_batch` | Фразы каталога нет |
| `duplicate` | У этого чата и `telegram_message_id` уже есть строка `inbound_messages` | Фразы каталога нет |

Причины `rejected` у command этого слайса: `actor_missing`, `chat_missing`, `bad_language`, `empty_predicate`, `empty_value`, `bad_secret_kind`, `node_missing`, `node_inactive`, `ancestor_missing`, `ancestor_not_held`, `bad_command`, `bad_relation`, плюс причины `locate` из слайса 1. `bad_command` включает `attach`. `bad_relation` включает `part-of` у `locate`.

Command с `rejected` или `not_in_slice` ничего не пишет для себя. Когда у command этого слайса сломано несколько предусловий, можно вернуть любую из этих причин.

## Порядок одного вызова

1. `over_cap` и `empty_batch` возвращаются до всякой вставки.
2. Вставить `inbound_messages` для этого чата и `telegram_message_id`. `reply_to_telegram_message_id` пуст. `observed_at` и `received_at` — `observed_at` и `recorded_at` вызывающего. Конфликт уникальности `(chat_id, telegram_message_id)` возвращает `duplicate` и оставляет все таблицы как были.
3. Пройти список по порядку. Секрет снимается здесь. Он не вставляет `correlations`, `events`, `nodes`, `statements` и никакую другую строку. Его исход — `refused`.
4. Первая command, которой ещё нужна строка домохозяйства, вставляет `correlations`. `opening_message_id` — входящая строка. `opened_at` — `recorded_at`. Дальнейшие command вызова используют ту же correlation.
5. Каждый оставшийся `locate` или `assert` идёт после фиксации предыдущего. `rejected` или `not_in_slice` останавливает проход. Хвост не применяется и не хранится. Зафиксированное остаётся.

Вызов, где каждая command — `refused`, вставляет `inbound_messages` и не вставляет correlation.

## Assert

Все предусловия, иначе command — `rejected` и для себя ничего не пишет:

- `actor_id` и `chat_id` существуют.
- `interface_language` — `ru` или `en`.
- `node.id` существует, узел `active`.
- `statement.predicate` и `statement.value` непустые.
- Каждый id предка существует и является предком субъекта в `closure` с `depth > 0`.

Если актуальная строка `statements` уже имеет этого субъекта, этот предикат и это значение, исход — `unchanged`. Строки `events` нет. Projection побайтно та же.

Иначе в транзакции этой command:

1. Вставить `events` `statement_set`. `command` — `assert`. `node_id` — субъект. Заданы `statement_predicate`, `statement_value` и `sensitivity = ordinary`. `parent_node_id`, `relation`, `valid_until`, `heard_alias`, `parser_ai_model` и `cause_event_id` пусты. `actor_id`, `chat_id`, `inbound_message_id`, `observed_at` и `recorded_at` — от вызывающего. `correlation_id` — correlation пачки.
2. Вставить или заменить projection `statements` для `(subject_node_id, predicate)`. Одна строка. `value` — новый текст. `sensitivity = ordinary`, `status = active`, `valid_until` пуст, `expired_event_id` пуст, `event_id` — этот event. Новое значение второй строки не добавляет. Прежний `statement_set` остаётся в `events`.

Предикат и значение — не узлы. Ребро этот слайс не пишет.

## Ответы

`render_command_replies` берёт строки каталога и никакие другие формулировки. Новый лист слайса 1 — по-прежнему две фразы каталога. Строка секрета берёт `{вид}` из закрытого списка, никогда значение и никогда слово из фразы человека.

| `secret_kind` | `ru` `{вид}` | `en` `{kind}` |
|---|---|---|
| `password` | пароль | password |
| `document_or_card` | номер документа или карты | document or card number |
| `payment` | платёжные данные | payment data |
| `account_balance` | суммы на счетах | account balances |

| `interface_language` | `recorded` для assert |
|---|---|
| `ru` | `Записал: у «{имя}» {предикат} — {значение}.` |
| `en` | `Recorded: "{name}", {predicate} — {value}.` |

| `interface_language` | `unchanged` для assert |
|---|---|
| `ru` | `Уже записал: у «{имя}» {предикат} — {значение}.` |
| `en` | `Already recorded: "{name}", {predicate} — {value}.` |

| `interface_language` | `refused` |
|---|---|
| `ru` | `{вид} не сохраняю.` |
| `en` | `I don't keep a {kind}.` |

`{имя}` и `{name}` — `canonical_name`. `{предикат}` и `{predicate}` — хранимый предикат. `{значение}` и `{value}` — хранимое значение. У строки `refused` слота значения нет.

Разобранный пример. Хранимые имена: `дача` (корень), `погреб` в `дача`, `красная монтировка` в `погреб`. Один вызов, три command: `assert` с предикатом `производитель`, значением `Milwaukee`, предок `дача`; `locate` новой `изолента` вида `thing` в `погреб` с предком `дача`; секрет `password` со значением `<secret-value>`. Ответ `ru` — четыре строки:

- `Записал: у «красная монтировка» производитель — Milwaukee.`
- `Завёл «изолента».`
- `Записал: изолента лежит в погреб. Путь: погреб, дача.`
- `пароль не сохраняю.`

Ответ `en` берёт английские фразы каталога и те же хранимые имена. `<secret-value>` среди них нет. Пример тумбочки из слайса 1 не меняется.

## Форма базы в этом слайсе

Единый SQL-скрипт получает таблицы, которые пишет этот слайс. Поздние слайсы правят тот же скрипт. Этот слайс не грузит `sqlite-vec` и не создаёт таблицы FTS и векторов.

К набору слайса 1 добавляются `inbound_messages` и `statements`.

`inbound_messages` совпадает с логической схемой: столбцы, уникальная пара `(chat_id, telegram_message_id)` и внешние ключи на `chats` и `actors`. Та же правка объявляет `FOREIGN KEY` с `correlations.opening_message_id` и с `events.inbound_message_id` на `inbound_messages(id)`. Слайс 1 оставил эти столбцы пустыми и без ссылки. Этот слайс направляет оба на вставленную входящую строку.

`schema_meta` остаётся строкой слайса 1.

На соединении писателя `PRAGMA foreign_keys = ON` и WAL. У `events` остаются триггеры дописывания. Update или delete по `events` обрывается.

`statements.sensitivity` — только `ordinary` или `personal`. Этот слайс пишет только `ordinary`. У секрета столбца нет.

## Запрещено

- Звать Telegram, сеть или AI model из тестов этого слайса или из `apply_commands`.
- Хранить текст фразы, секретное значение или токен. Тест может передать `<secret-value>` и должен упасть, если любая таблица или любой ответ его содержит.
- Писать `outbox`, `drafts`, `ops_events`, FTS или векторные таблицы.
- Удалять или обновлять `events`. Замена утверждения обновляет только projection.
- Заводить узел из `assert` или делать значение узлом.
- Сливать два узла из-за совпадения canonical name.
- Второе пишущее соединение.
- Запускать цикл `asyncio`, Litestream или файл настроек.
- Ответ в чат, формулировка которого не строка каталога.
- Исполнять хвост после `not_in_slice` или `rejected`.

## Как проверить

Pytest, временный файл, без сети. Один тестовый модуль может открыть файл, применить скрипт и вызвать функции. `command_cap` равен 5.

1. Набор: актуальная `дача` без ребра, актуальный `погреб` `placed-in` `дача`, актуальная `красная монтировка` `placed-in` `погреб`. Closure совпадает с этими рёбрами.
2. Разобранный вызов. Ожидается одна строка `inbound_messages`, одна correlation, один `statement_set` и introduce слайса 1 плюс `edge_set` для `изолента`, одна строка `statements` со статусом `active` и значением `Milwaukee`. Ни одна строка не содержит `<secret-value>`. Оба языка совпадают с разобранным ответом. Число рёбер монтировки остаётся 1.
3. Новый id сообщения с тем же предикатом и значением. Ожидается `unchanged`, то же число event и строки «Уже записал».
4. Новый id сообщения с тем же предикатом и значением `Bosch`. Ожидается второй `statement_set`, по-прежнему одна строка `statements`, значение `Bosch`.
5. Тот же `telegram_message_id`, что у разобранного вызова. Ожидается `duplicate` и те же числа строк.
6. Шесть command и пустой список — каждый не пишет ничего.
7. `personal`, `valid_until`, `find`, `assert` с пустым id и `attach` останавливают на этой command. Предыдущий обычный `assert` того же вызова остаётся зафиксированным. `attach` — `rejected` с `bad_command`. Остальные — `not_in_slice`. Слайс 5 отвергает полный timestamp с `bad_validity`.
8. Предок не над субъектом — `rejected` с `ancestor_not_held` и для этой command ничего не пишет.
9. Update и delete по `events` обрываются.

## Контур безопасности

Когда этот слайс реализован в дереве приложения, изменение не готово, пока не выполнена локальная command из ADR-0016: `ruff`, `mypy` strict, `pytest` по временной базе, `bandit` на среднем уровне, `gitleaks` с `--redact`, локальный Semgrep `p/python` и Snyk по этому дереву. Этот репозиторий проектной документации второй сканер не заводит. Command не нужен токен, Telegram или живая AI model.
