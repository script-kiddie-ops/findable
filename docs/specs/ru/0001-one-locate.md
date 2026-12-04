# Слайс 1. Один `locate`

- Статус: принято, 2026-11-30. Эта приёмка не заполняет `app/`. Исполнителя запускает оркестратор.
- Правка: 2026-12-02. Этот слайс создаёт и засевает пять таблиц `catalog_*` и не читает их.
- Правка: 2026-12-03. Скрипт не создаёт `inbound_messages` и не объявляет ссылки на неё.
- Источники: прогон 2 и суждения 3 и 4 [онтологии](../../general/ru/ontology.md), [схема](../../general/ru/schema.md), каталог ответов бота [ADR-0021](../../adr/ru/0021-interface-language.md), одна связь [ADR-0028](../../adr/ru/0028-one-placed-in.md), single-writer в [стеке](../../general/ru/stack.md).
- Проверки, когда появится дерево приложения: [ADR-0016](../../adr/ru/0016-agent-workspace.md). Этот файл не добавляет сканер.

Это прогон 2: новые саморезы кладут в тумбочку, которая уже стоит в прихожей.

Command приходит структурой. Этот слайс не читает Telegram и не вызывает AI model. База — временный файл SQLite. Пишет в него одно соединение.

## В этом слайсе

1. Новый лист. Родитель уже есть и актуален. Command заводит узел и кладёт его связью `placed-in`.
2. Тот же родитель и та же связь. Узел уже там. Event нет. Ответ бота об этом говорит.
3. Предки в command — только проверка. Если каждый из них уже предок родителя, отдельного ребра для них нет. Тумбочка остаётся в прихожей без нового event.

Обе записи нового листа идут одной transaction и одним `correlation_id`.

## Не в этом слайсе

Это зададут следующие слайсы. Функция для них ничего не пишет и возвращает `not_in_slice`. Черновик она не открывает, узел не переносит и не угадывает.

- Узел уже есть, а родитель другой. Онтология уже говорит: перенос — новый `edge_set`, прежнее ребро остаётся в журнале. Этот слайс перенос не выполняет.
- `assert`, `retire`, `restore`, `find`, `cancel`, `expire`.
- `sensitivity` `personal` и любой секрет.
- `valid_until`. Пояс домохозяйства и планировщик — позже.
- Новый предок, спор места родителя, несколько кандидатов, покрытие слов, векторы, FTS.
- Telegram, `inbound_messages`, `outbox`, routing AI model, `heard_alias`.
- Вторая command в той же correlation и idempotency повторного сообщения. Это слайс 2.
- Пороги похожести и правка настроек из чата.

## Вход

Тест сначала вставляет строки `actors` и `chats` и передаёт их id. `interface_language` — `ru` или `en`. `observed_at` и `recorded_at` — текст ISO-8601 в UTC от вызывающего, чтобы тест не читал часы.

Command несёт `command = locate`, `sensitivity = ordinary`, `relation = placed-in`, id родителя и список id `ancestors`. Список может быть пуст. `valid_until` и `statement` нет.

Новый лист: `node.id` пуст, `node.name` непустое, `node.kind` одно из `place`, `thing`, `digital`, `person`. Повтор того же места: `node.id` существующего актуального узла. Имя берётся из уже лежащей строки. По имени этот слайс узел не ищет: одно canonical name может быть у двух узлов, пустой id всегда заводит новую строку.

## Что возвращает функция

`sqlite3` видит только модуль `store`. `apply_locate` проводит transaction на этом соединении и возвращает результат. `render_locate_reply` собирает из результата фразу каталога. Каталоги перевода aiogram не используются.

| Исход | Когда | Ситуация ответа бота |
|---|---|---|
| `recorded` | Новый лист зафиксирован | Новая вещь, затем записанное место |
| `unchanged` | Тот же родитель и та же связь, предки уже сходятся | Уже там |
| `not_in_slice` | Перечислено выше | Фразы каталога нет |
| `rejected` | Сломанное предусловие command этого слайса | Фразы каталога нет |

Причины `rejected`: `actor_missing`, `chat_missing`, `bad_language`, `empty_name`, `bad_kind`, `parent_missing`, `parent_inactive`, `parent_is_self`, `node_missing`, `ancestor_missing`, `ancestor_not_held`, `bad_command`, `bad_relation`. `bad_command` — command не `locate` и не из списка поздних слайсов выше, включая `attach`. `bad_relation` — связь не `placed-in`, включая `part-of`.

`rejected` и `not_in_slice` оставляют все таблицы как были.

Вызов из списка «Не в этом слайсе» возвращает `not_in_slice`, даже если предусловие тоже сломано. Когда у command этого слайса сломано несколько предусловий, можно вернуть любую из этих причин `rejected`.

## Новый лист

Все предусловия сразу, иначе вызов `rejected` и записей нет:

- `actor_id` и `chat_id` есть в таблицах.
- `interface_language` — `ru` или `en`.
- `node.name` непустое, `node.kind` из четырёх видов, `node.id` пуст.
- Родитель есть, `status = active`, и это не сам ребёнок.
- Каждый id предка есть в таблице. Каждый является предком родителя в `closure` с `depth > 0`.

Одна transaction, в таком порядке:

1. Вставить `correlations`. `opening_message_id` пуст. `opened_at` равен `recorded_at`. Входящего сообщения в этом слайсе нет. Актор — человеческая строка, которую вставил тест, не планировщик.
2. Вставить `events` `node_introduced`. `node_id` пуст. `command` — `locate`. Заданы `node_kind`, `canonical_name` и `sensitivity = ordinary`. Пусты `parser_ai_model`, `cause_event_id`, `inbound_message_id`, `valid_until`, `heard_alias`, родитель и связь. `actor_id`, `chat_id`, `observed_at` и `recorded_at` — от вызывающего.
3. Вставить `nodes`. `status = active`. `introduced_event_id` и `status_event_id` — это event. `canonical_name`, `kind` и `sensitivity` копируются из event.
4. Вставить `node_aliases`. `alias` — canonical name, `source = canonical`, `created_event_id` — event введения.
5. Вставить `events` `edge_set` в той же correlation. `node_id` — новый узел. Заданы `parent_node_id` и `relation = placed-in`. Пусты `sensitivity`, имя, вид, `valid_until` и `heard_alias`.
6. Вставить `edges`. primary key — `child_node_id`. `event_id` — этот `edge_set`. `valid_until` пуст. Родитель — другой узел.
7. Пересобрать `closure` для нового листа. Одна строка на себя, `depth = 0`. Родитель — предок с глубиной 1. Каждый предок родителя копируется с глубиной на единицу больше. Пара `(ancestor_id, descendant_id)` остаётся уникальной.

Путь — canonical name родителя, затем предки к корню, через `", "`, в том написании, в каком имена лежат в базе. У корневого родителя путь из одного этого имени. Подставляемые поля не переводятся.

## То же место

Предусловия те же, что у нового листа, кроме `node.id`: он задан, узел `active`. Текущая строка `edges` имеет тот же `parent_node_id` и `relation = placed-in`. Предки сходятся той же проверкой `closure`.

Функция не пишет ни `correlations`, ни `events`. `nodes`, `node_aliases`, `edges` и `closure` остаются побайтно теми же. Исход — `unchanged`. Путь строится так же.

## Ответы бота

`render_locate_reply` берёт строки каталога и никаких других формулировок. Новый лист — две фразы каталога через один перевод строки. Онтология требует сказать, что заведён новый узел, а строка места говорит, куда его положили.

| `interface_language` | `recorded`, первая строка |
|---|---|
| `ru` | `Завёл «{имя}».` |
| `en` | `Added "{name}".` |

| `interface_language` | `recorded`, вторая строка |
|---|---|
| `ru` | `Записал: {имя} лежит в {родитель}. Путь: {путь}.` |
| `en` | `Recorded: {name} is in {parent}. Path: {path}.` |

| `interface_language` | `unchanged` |
|---|---|
| `ru` | `{имя} уже там: {путь}.` |
| `en` | `{name} is already there: {path}.` |

`{имя}` и `{name}` — `canonical_name` узла. `{родитель}` и `{parent}` — `canonical_name` родителя. `{путь}` и `{path}` — путь вверх. Приписку про reply этот слайс не прибавляет: открытого вопроса нет.

Пример. В базе имена `саморезы`, `тумбочка`, `прихожая`. `прихожая` — корень, `тумбочка` лежит в ней. Уже лежащее ребро тумбочки заново не пишется. Ответ бота при записи — две строки:

- `ru`, запись: `Завёл «саморезы».` и следом `Записал: саморезы лежит в тумбочка. Путь: тумбочка, прихожая.`
- `en`, запись: `Added "саморезы".` и следом `Recorded: саморезы is in тумбочка. Path: тумбочка, прихожая.`
- `ru`, то же место: `саморезы уже там: тумбочка, прихожая.`
- `en`, то же место: `саморезы is already there: тумбочка, прихожая.`

## Какая база в этом слайсе

Единственный SQL-скрипт получает таблицы, которые пишет этот слайс. Следующие слайсы правят тот же скрипт. `sqlite-vec` этот слайс не грузит. Таблиц FTS и векторов нет.

Таблицы: `schema_meta`, `actors`, `chats`, `correlations`, `events`, `nodes`, `node_aliases`, `edges`, `closure` и пять таблиц каталога `catalog_commands`, `catalog_node_kinds`, `catalog_relations`, `catalog_event_types`, `catalog_sensitivity`. Таблицы `inbound_messages` нет.

`correlations.opening_message_id` и `events.inbound_message_id` — пустые целые столбцы. Этот слайс оставляет оба пустыми. Скрипт не объявляет `REFERENCES` и не объявляет `FOREIGN KEY` с этих столбцов на `inbound_messages`. SQLite не умеет ссылаться на таблицу, которой в этом скрипте нет. В логической схеме эти ссылки есть. Слайс 2 добавляет таблицу в тот же скрипт и тогда же эти ссылки.

`schema_meta` — одна строка, только столбец `ontology_revision` со значением `2026-11-23`. Столбцов эмбеддинга в скрипте этого слайса нет. Слайс 6 добавляет их на новом файле.

Посев каталога — закрытые списки схемы. Строки `catalog_commands`: `locate`, `retire`, `restore`, `assert`, `find`, `cancel`, `expire`. `writes_event` равен `0` у `find` и `cancel` и `1` у остальных пяти. `in_router_schema` равен `0` у `expire` и `1` у остальных шести. `catalog_node_kinds`: `place`, `thing`, `digital`, `person`. `catalog_relations`: `placed-in`. `catalog_event_types`: семь типов event, включая `alias_added`. `catalog_sensitivity`: `ordinary` и `personal`. `apply_locate` эти таблицы не читает. Слайс 8 читает `writes_event` и `in_router_schema`.

Ровно одна строка актора `kind = system`, `display_name = scheduler`, `telegram_user_id` пуст. Человеческого актора и чат добавляет тест.

На соединении писателя включены `PRAGMA foreign_keys = ON` и WAL. Первичные ключи — целые. На `events` висят trigger запрета обновления и удаления из схемы. Обновление или удаление `events` обрывается.

Имена столбцов и проверка формы строки — из схемы. `sensitivity` принимает только `ordinary` и `personal`. Этот слайс пишет только `ordinary`.

## Запрещено

- Звать из тестов этого слайса или из `apply_locate` Telegram, сеть или AI model.
- Хранить текст фразы, секрет или токен.
- Писать `outbox`, `drafts`, `inbound_messages`, `statements`. Создавать таблицу `inbound_messages`.
- Загружать допустимые коды из таблицы каталога. Списки в коде — закрытые типы. Посев нужен для чтения в слайсе 8.
- Удалять или обновлять `events`, в том числе чтобы изобразить «уже там».
- Сливать два узла из-за совпадения canonical name.
- Второе пишущее соединение. Тесты вызывают `apply_locate` у single-writer.
- Поднимать цикл `asyncio`, Litestream или файл настроек. `interface_language` приходит аргументом, как выше.
- Ответ бота, чья формулировка не равна строке каталога.

## Как проверить

Pytest, временный файл, без сети. Один тестовый модуль может открыть файл, применить скрипт и вызвать обе функции.

1. Заготовка: актуальная `прихожая` без ребра, актуальная `тумбочка` со связью `placed-in` к `прихожая`. В closure строки на себя и `прихожая` как предок `тумбочка` с глубиной 1.
2. `locate` для `саморезы`, вид `thing`, родитель `тумбочка`, предок `прихожая`. Ожидается `recorded`, два event одной correlation (`node_introduced`, затем `edge_set`), одна строка `nodes` со статусом `active`, один канонический alias, одна строка `edges`, глубины closure 0, 1 и 2. Число рёбер тумбочки остаётся 1. Оба языка совпадают с примером.
3. Повтор с `node.id` узла `саморезы`. Ожидается `unchanged`, то же число event и ответа бота «уже там».
4. Второй новый лист с тем же canonical name и пустым id вставляет другой узел.
5. Нет родителя, родитель выбыл, пустое имя, дурной вид, дурной язык, класс `personal`, связь `part-of`, command `attach`, заданный `valid_until` и существующий узел с другим родителем оставляют базу прежней. `personal`, `valid_until` и другой родитель — это `not_in_slice`. `part-of` — `rejected` с `bad_relation`. `attach` — `rejected` с `bad_command`. Остальное — `rejected` с причинами выше.
6. Предок не над родителем — `rejected` с `ancestor_not_held`, записей нет.
7. Обновление и удаление `events` обрываются.
8. После скрипта в `schema_meta` одна строка и нет столбца эмбеддинга. В `catalog_commands` семь строк: у `find` и `cancel` признак `writes_event` равен 0, у `expire` признак `in_router_schema` равен 0. В `catalog_sensitivity` нет строки `secret`.

## Контур безопасности

Когда этот слайс будет реализован в дереве приложения, правка не готова, пока не выполнена local command из ADR-0016: `ruff`, строгий `mypy`, `pytest` на временной базе, `bandit` с порогом medium, `gitleaks` с `--redact`, локальный Semgrep `p/python` и Snyk по этому дереву. Репозиторий проектной документации второй сканер не заводит. Local command не нужны токен, Telegram и живая AI model.
