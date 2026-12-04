# Схема базы

- Статус: принято, 2026-11-23
- Правка: 2026-12-02. `invariant` — не `CHECK` SQLite. Столбцы эмбеддинга появляются в слайсе 6. В `source` нет `synonym`.
- Решение: [ADR-0012](../../adr/ru/0012-logical-schema.md)
- Словарь, который эта схема умещает: [онтология](ontology.md)

Идентификаторы таблиц, столбцов, command и связей английские. Это canonical name. Если схеме тесно в правиле онтологии, сначала правится онтология.

Примеры имён вымышлены. Сырой текст фразы и секретные значения в эту схему не входят: для них нет столбца.

Время везде — текст ISO-8601 в UTC. Включение foreign key (`PRAGMA foreign_keys = ON`) — часть схемы, не пожелание. Внутренние первичные ключи — целые. Тип идентификатора Telegram здесь не назначается.

У каждой таблицы столбцы идут по одному. Ключ из нескольких столбцов — одна строка списка ключей, не одна ячейка столбца. Слова `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK` и `invariant` — вид ключа. `CHECK` — ограничение SQLite на одну строку. `invariant` — правило, которое держит приложение. Это не `CHECK`: ограничение строки не видит другую строку и не читает смысл текста. В столбце «Пусто» `да` значит, что значение может отсутствовать.

## Журнал и projection

`events` — журнал добавления. Строки журнала не изменяются и не удаляются. Всё текущее («где», «кто актуален», «какое утверждение») — projection, которые та же transaction пересчитывает из новых event.

`chats` и `inbound_messages` — ключи канала Telegram, не узлы домохозяйства.

Линия на картинке подписана столбцом, который ссылается. Картинка не показывает, когда столбец пуст: это в списке ключей и в описании столбца. Справочные таблицы каталога и `schema_meta` на картинке есть и ни на что не ссылаются: коды в рабочих столбцах проверяет `CHECK`, не внешний ключ. Виртуальные таблицы полнотекста и векторов на картинке нет; их ключи — в разделе поиска.

```mermaid
erDiagram
  actors ||--o{ inbound_messages : actor_id
  actors ||--o{ events : actor_id
  chats ||--o{ inbound_messages : chat_id
  chats ||--o{ events : chat_id
  chats ||--o{ outbox : chat_id
  inbound_messages |o--o| correlations : opening_message_id
  inbound_messages |o--o{ events : inbound_message_id
  correlations ||--o{ events : correlation_id
  correlations ||--o{ drafts : correlation_id
  events |o--o{ events : cause_event_id
  events ||--o| nodes : introduced_event_id
  events ||--o| nodes : status_event_id
  nodes |o--o{ events : node_id
  nodes |o--o{ events : parent_node_id
  nodes ||--o{ node_aliases : node_id
  events ||--o{ node_aliases : created_event_id
  nodes ||--o| edges : child_node_id
  nodes ||--o{ edges : parent_node_id
  events ||--o| edges : event_id
  nodes ||--o{ closure : ancestor_id
  nodes ||--o{ closure : descendant_id
  nodes ||--o{ statements : subject_node_id
  events ||--o{ statements : event_id
  events |o--o| statements : expired_event_id
  outbox |o--o| drafts : current_outbox_id
  drafts |o--o{ outbox : draft_id
  actors {
    int id PK
    text kind
    text telegram_user_id
    text display_name
    text introduced_at
  }
  chats {
    int id PK
    text telegram_chat_id
    text title
    text introduced_at
  }
  inbound_messages {
    int id PK
    int chat_id FK
    text telegram_message_id
    text reply_to_telegram_message_id
    int actor_id FK
    text observed_at
    text received_at
  }
  correlations {
    int id PK
    int opening_message_id FK
    text opened_at
  }
  events {
    int id PK
    int correlation_id FK
    int cause_event_id FK
    int actor_id FK
    int chat_id FK
    int inbound_message_id FK
    text command
    text event_type
    text parser_ai_model
    text observed_at
    text recorded_at
    text valid_until
    int node_id FK
    int parent_node_id FK
    text relation
    text node_kind
    text canonical_name
    text sensitivity
    text statement_predicate
    text statement_value
    text heard_alias
  }
  nodes {
    int id PK
    text kind
    text canonical_name
    text sensitivity
    text status
    int introduced_event_id FK
    int status_event_id FK
  }
  node_aliases {
    int node_id PK
    text alias PK
    text source
    int created_event_id FK
  }
  edges {
    int child_node_id PK
    int parent_node_id FK
    text relation
    int event_id FK
    text valid_until
  }
  closure {
    int ancestor_id PK
    int descendant_id PK
    int depth
  }
  statements {
    int subject_node_id PK
    text predicate PK
    text value
    text sensitivity
    text status
    text valid_until
    int event_id FK
    int expired_event_id FK
  }
  drafts {
    int id PK
    text status
    text question_kind
    int correlation_id FK
    text payload_json
    int current_outbox_id FK
    text expires_at
    text created_at
    text closed_at
  }
  outbox {
    int id PK
    text kind
    text body
    int chat_id FK
    int draft_id FK
    text reply_to_telegram_message_id
    text sent_telegram_message_id
    text delivered_at
    int attempt_count
    text next_attempt_at
  }
  ops_events {
    int id PK
    text kind
    text detail_json
  }
  schema_meta {
    text ontology_revision
    text embedding_ai_model
    int embedding_dimensions
  }
  catalog_node_kinds {
    text code PK
  }
  catalog_relations {
    text code PK
  }
  catalog_commands {
    text code PK
    int writes_event
    int in_router_schema
  }
  catalog_event_types {
    text code PK
  }
  catalog_sensitivity {
    text code PK
  }
```

`outbox` не хранит `event_id`. Строка пишется в той же transaction, что event домохозяйства или отказ. Отказ по секрету event домохозяйства не имеет.

## Таблицы

### actors

Актор. Ровно одна системная строка: `kind = 'system'`, `display_name = 'scheduler'`, `telegram_user_id` пуст. Люди — `kind = 'human'`.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Внутренний ключ |
| `kind` | нет | `human` или `system` |
| `telegram_user_id` | да | Пользователь Telegram. Пусто только у планировщика |
| `display_name` | да | Отображаемое имя. У планировщика `scheduler`. Пустое имя человека в ответе бота становится «участник» |
| `introduced_at` | нет | Когда строка появилась |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `telegram_user_id` | У людей идентификатор не повторяется. Пустых значений SQLite в таком ключе допускает несколько; пустая здесь одна, у планировщика |
| `UNIQUE` | `kind` где `kind = 'system'` | Ровно одна строка планировщика |
| `CHECK` | `kind` | Только `human` и `system` |

### chats

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Внутренний ключ |
| `telegram_chat_id` | нет | Чат Telegram |
| `title` | да | Подпись, если Telegram её отдал |
| `introduced_at` | нет | Когда строка появилась |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `telegram_chat_id` | Один чат — одна строка |

### inbound_messages

Идемпотентность доставки. Текст сообщения не хранится.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Внутренний ключ |
| `chat_id` | нет | Чат |
| `telegram_message_id` | нет | Сообщение в этом чате |
| `reply_to_telegram_message_id` | да | Идентификатор Telegram того сообщения, на которое это reply. Это не `inbound_messages.id`. Пусто, если связи нет |
| `actor_id` | нет | Кто прислал |
| `observed_at` | нет | Время фразы |
| `received_at` | нет | Время приёма процессом |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `chat_id`, `telegram_message_id` | Повтор того же сообщения в том же чате новой работы не создаёт |
| `FOREIGN KEY` | `chat_id` → `chats.id` | |
| `FOREIGN KEY` | `actor_id` → `actors.id` | |

### correlations

Связка одной исходной фразы. Command этой фразы, в том числе дописанные после ответа на черновик, делят один `correlation_id`.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Идентификатор correlation |
| `opening_message_id` | да | Первое сообщение фразы. Пусто у correlation планировщика |
| `opened_at` | нет | Когда correlation открыта |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `opening_message_id` → `inbound_messages.id` | |
| `UNIQUE` | `opening_message_id` где значение задано | У человека одно открывающее сообщение — одна correlation. Пустые строки планировщика друг другу не мешают |

### events

`find` строк сюда не пишет. `command` этой таблицы — `locate`, `retire`, `restore`, `assert`, `expire`.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Ключ event |
| `correlation_id` | нет | Связка фразы |
| `cause_event_id` | да | Event-причина. Заполнен, когда эта строка — следствие: `expire`, выбытие ребёнка вместе с ящиком. Прямое выбытие выбранного узла причину не пишет |
| `actor_id` | нет | Актор |
| `chat_id` | нет | Чат, в который потом слать уведомление. У человека это чат фразы |
| `inbound_message_id` | да | Сообщение, после которого event приняли. После уточнения это сообщение-ответ, не обязательно открывающее. У event планировщика может быть пусто |
| `command` | нет | Command, которая дала event |
| `event_type` | нет | Один из семи типов. Какой набор столбцов при этом заполнен, задаёт `CHECK` формы строки |
| `parser_ai_model` | да | Имя routing AI model, если command собрала она. Иначе пусто |
| `observed_at` | нет | Время фразы |
| `recorded_at` | нет | Время записи |
| `valid_until` | да | Срок факта в UTC. Только у `edge_set` и `statement_set`. Считает код по поясу домохозяйства |
| `node_id` | да | Узел, о котором event. Пусто у `node_introduced`: строка `nodes` ссылается на этот event, а не наоборот |
| `parent_node_id` | да | Родитель. Обязателен у `edge_set`. Не равен `node_id` |
| `relation` | да | Обязательна у `edge_set`. Значение только `placed-in` |
| `node_kind` | да | Вид узла. Обязателен у `node_introduced` |
| `canonical_name` | да | Имя. Обязательно у `node_introduced` |
| `sensitivity` | да | `ordinary` или `personal`. Обязателен у `node_introduced` и у `statement_set`. Значения `secret` в проверке нет: секрет нельзя записать даже ошибкой ограничения |
| `statement_predicate` | да | Обязателен у `statement_set` и у `statement_expired` |
| `statement_value` | да | Обязательно у `statement_set`. У `statement_expired` пусто |
| `heard_alias` | да | Новая услышанная форма целиком. Заполнен у `alias_added`. На другом event заполнен, только если эта command заодно приняла форму, которую узел ещё не покрывал |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `correlation_id` → `correlations.id` | |
| `FOREIGN KEY` | `cause_event_id` → `events.id` | |
| `FOREIGN KEY` | `actor_id` → `actors.id` | |
| `FOREIGN KEY` | `chat_id` → `chats.id` | |
| `FOREIGN KEY` | `inbound_message_id` → `inbound_messages.id` | |
| `FOREIGN KEY` | `node_id` → `nodes.id` | Пуст, пока узла ещё нет |
| `FOREIGN KEY` | `parent_node_id` → `nodes.id` | |
| `CHECK` | `command` | `locate`, `retire`, `restore`, `assert`, `expire` |
| `CHECK` | `event_type` | `node_introduced`, `edge_set`, `node_retired`, `node_restored`, `statement_set`, `statement_expired`, `alias_added` |
| `CHECK` | `sensitivity` | Пусто, `ordinary` или `personal` |
| `CHECK` | форма строки | `node_introduced`: пустой `node_id`, заполнены имя, вид и класс. `edge_set`: заполнены `node_id`, `parent_node_id`, `relation`. `node_retired` и `node_restored`: заполнен `node_id`. `statement_set`: заполнены `node_id`, предикат, значение и класс. `statement_expired`: заполнены `node_id` и предикат. `alias_added`: заполнены `node_id` и `heard_alias`; родителя, связи и утверждения нет |
| `CHECK` | `expire` | Когда `command` равен `expire`, `event_type` — `node_retired` или `statement_expired` |
| `invariant` | причина expire | `cause_event_id` — тот event, у которого стоял срок. Приложение проверяет другую строку |

Порядок при введении узла: сначала `node_introduced`, затем строка `nodes`. Журнал после этого не обновляется, поэтому `events.node_id` у введения так и остаётся пустым.

### nodes

Projection узла. Одинаковые canonical name разрешены: две монтировки — две строки.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Ключ узла |
| `kind` | нет | `place`, `thing`, `digital`, `person` |
| `canonical_name` | нет | Имя в именительном падеже |
| `sensitivity` | нет | `ordinary` или `personal` |
| `status` | нет | `active` или `retired` |
| `introduced_event_id` | нет | Event `node_introduced` |
| `status_event_id` | нет | Последнее из введения, выбытия или возврата |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `introduced_event_id` | Одно введение — один узел |
| `FOREIGN KEY` | `introduced_event_id` → `events.id` | |
| `FOREIGN KEY` | `status_event_id` → `events.id` | |
| `CHECK` | `kind` | Четыре вида |
| `CHECK` | `sensitivity` | `ordinary` или `personal` |
| `CHECK` | `status` | `active` или `retired` |

### node_aliases

Projection имён. Пишется в той же transaction, что и event, которое имя приняло. Canonical name дублируется сюда с `source = 'canonical'`. Новая услышанная форма берётся из `heard_alias` этого event, `source = 'heard'`. Если command другого event не пишет, тип event — `alias_added`.

| Столбец | Пусто | Описание |
|---|---|---|
| `node_id` | нет | Узел |
| `alias` | нет | Форма имени |
| `source` | нет | `canonical` или `heard`. Синоним запроса не хранится ([ADR-0037](../../adr/ru/0037-find-expands-the-set.md)) |
| `created_event_id` | нет | Какое event имя закрепило |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `node_id`, `alias` | Одна и та же форма у одного узла не хранится дважды. У двух узлов одинаковая форма может быть |
| `FOREIGN KEY` | `node_id` → `nodes.id` | |
| `FOREIGN KEY` | `created_event_id` → `events.id` | |
| `CHECK` | `source` | `canonical`, `heard` |

### edges

Текущий единственный родитель. У ребёнка одна строка. `relation` — `placed-in`, она же покрывает «является частью» ([ADR-0028](../../adr/ru/0028-one-placed-in.md)).

Выбытие строку не удаляет. Это последнее известное место. Повторное назначение того же родителя и того же типа нового `edge_set` не создаёт. Корень домохозяйства — узел без строки в `edges`.

| Столбец | Пусто | Описание |
|---|---|---|
| `child_node_id` | нет | Ребёнок. Он же первичный ключ: вторая строка того же ребёнка невозможна |
| `parent_node_id` | нет | Родитель |
| `relation` | нет | Только `placed-in` |
| `event_id` | нет | `edge_set`, который поставил текущее ребро |
| `valid_until` | да | Копия срока с того event, если срок был |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `child_node_id` | Один ребёнок — одно текущее ребро |
| `FOREIGN KEY` | `child_node_id` → `nodes.id` | |
| `FOREIGN KEY` | `parent_node_id` → `nodes.id` | |
| `FOREIGN KEY` | `event_id` → `events.id` | |
| `CHECK` | `parent_node_id` | Не равен `child_node_id` |
| `CHECK` | `relation` | Только `placed-in` |

### closure

Projection предков по `placed-in`, включая шаг «диск → блок → кабинет». «Всё внутри дома» — потомки с `depth > 0`. Упорядоченный ответ «где» — подъём по `edges`, не эта таблица. Пересчёт затронутого поддерева — в той же transaction, что и `edge_set`.

| Столбец | Пусто | Описание |
|---|---|---|
| `ancestor_id` | нет | Предок |
| `descendant_id` | нет | Потомок |
| `depth` | нет | Число шагов. Строка на себя имеет глубину 0 |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `ancestor_id`, `descendant_id` | Пара предок–потомок одна. Глубина в ключ не входит |
| `FOREIGN KEY` | `ancestor_id` → `nodes.id` | |
| `FOREIGN KEY` | `descendant_id` → `nodes.id` | |
| `CHECK` | `depth` | `depth >= 0`. Если `ancestor_id = descendant_id`, глубина равна 0 |

### statements

Текущее утверждение, одно на пару субъект + предикат. Места нет. История смены значения остаётся в `events`.

| Столбец | Пусто | Описание |
|---|---|---|
| `subject_node_id` | нет | Субъект-узел |
| `predicate` | нет | Предикат, как его назвали |
| `value` | нет | Значение текстом, не узлом |
| `sensitivity` | нет | `ordinary` или `personal` |
| `status` | нет | `active` или `expired` |
| `valid_until` | да | Срок, если был |
| `event_id` | нет | Последний `statement_set` |
| `expired_event_id` | да | `statement_expired`, если истекло |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `subject_node_id`, `predicate` | Одна пара — одна текущая строка. Новое значение заменяет проекцию, не добавляет вторую строку |
| `FOREIGN KEY` | `subject_node_id` → `nodes.id` | |
| `FOREIGN KEY` | `event_id` → `events.id` | |
| `FOREIGN KEY` | `expired_event_id` → `events.id` | |
| `CHECK` | `sensitivity` | `ordinary` или `personal` |
| `CHECK` | `status` | `active` или `expired`. При `expired` заполнен `expired_event_id` |

### drafts

Открытых черновиков в чате может быть несколько, по одному на вопрос ([ADR-0020](../../adr/ru/0020-draft-reply-thread.md)). В `payload_json` лежат ещё не исполненные command и хвост. Поля сырого текста и секретных значений в этом JSON запрещены. Класс в command — только `ordinary` или `personal`: личное может ждать подтверждения, секрет до черновика не доходит.

Форма одной command в JSON: `command`, `sensitivity`, `valid_until`, `node` (`id` или `null`, `name`, `kind`), `parent` (так же, если есть), `ancestors` (список таких же ссылок), `relation`. У `assert` ещё `statement` с `predicate` и `value`. У остальных command `statement` нет. У `find` ещё `synonyms`, список фраз ([ADR-0037](../../adr/ru/0037-find-expands-the-set.md)). У остальных command `synonyms` нет. Числовых порогов похожести здесь нет.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Внутренний ключ. На него ссылается `outbox.draft_id`. В прежнем абзаце столбец не был выписан отдельно |
| `status` | нет | `open`, `resolved`, `cancelled`, `expired` |
| `question_kind` | нет | Какой вопрос ждёт ответа |
| `correlation_id` | нет | Связка исходной фразы |
| `payload_json` | нет | Command без секретов |
| `current_outbox_id` | да | Строка `outbox` ждущего вопроса. Заполняется в той же transaction, что и черновик, когда эта строка `outbox` уже есть. `sent_telegram_message_id` и `delivered_at` пусты, пока Telegram не принял отправку |
| `expires_at` | нет | Дедлайн в UTC. От принятия вопроса Telegram плюс `draft_ttl`. Если вопрос не принят — от `created_at` |
| `created_at` | нет | Когда черновик открыт |
| `closed_at` | да | Когда статус стал `resolved`, `cancelled` или `expired` |

`question_kind`:

| Значение | Когда |
|---|---|
| `which_node` | Несколько кандидатов или средняя уверенность. Создание нового узла, если оно предложено, лежит в payload как вариант |
| `confirm_chain` | Целиком новая цепочка предков |
| `parent_conflict` | Предок, названный во фразе, уже имеет другого родителя. Перенос самого субъекта, когда субъект — один узел, пишет `edge_set` и этот вопрос не открывает |
| `confirm_personal` | Класс `personal` |
| `retire_children` | Выбытие узла, у которого есть актуальные дети |
| `restore_parent` | Возврат, а прежний родитель выбыл или не задан |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `correlation_id` → `correlations.id` | |
| `FOREIGN KEY` | `current_outbox_id` → `outbox.id` | Круг с `outbox.draft_id`: оба столбца могут быть пусты, поэтому вставка не упирается в ещё не существующую строку |
| `CHECK` | `status` | `open`, `resolved`, `cancelled`, `expired` |
| `CHECK` | `question_kind` | Шесть значений таблицы выше |
| `invariant` | `payload_json` | Нет сырого текста фразы и нет секретного значения. Это держит приложение. `CHECK` этот смысл не читает |

### outbox

Поручение уведомить чат, в одной transaction с event или с отказом. Столбца на event нет.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Внутренний ключ. Его называет частичный индекс недоставленных строк |
| `kind` | нет | Сейчас только `notify` |
| `body` | нет | Готовый текст кода, без секретных значений и без текста AI model. Отказ в секрете использует постоянную формулировку и не цитирует значение |
| `chat_id` | нет | Куда слать |
| `draft_id` | да | Заполнен у вопроса, который ждёт reply. Пуст у результата, отказа, поиска и напоминания о сроке |
| `reply_to_telegram_message_id` | да | Сообщение Telegram, на которое отвечаем. Пусто только у уведомления без исходного сообщения. Это не `inbound_messages.id` |
| `sent_telegram_message_id` | да | Пуст, пока Telegram не принял отправку и не вернул идентификатор |
| `delivered_at` | да | Пуст, пока Telegram не принял сообщение |
| `attempt_count` | нет | Его растит доставщик. На 8 строка больше не отправляется ([ADR-0042](../../adr/ru/0042-outbox-retry-limit.md)) |
| `next_attempt_at` | да | Пусто — строку можно слать сейчас. После неудачи — самый ранний следующий раз |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `chat_id` → `chats.id` | |
| `invariant` | `draft_id` | Скрипт не объявляет `REFERENCES`. SQLite не умеет объявить оба конца цикла с `drafts.current_outbox_id` в одном скрипте. Приложение всё равно хранит id черновика |
| `UNIQUE` | `chat_id`, `sent_telegram_message_id` где идентификатор отправки задан | Одна принятая отправка не записывается дважды. Пустые `sent_telegram_message_id` друг друга не занимают |
| `CHECK` | `kind` | `notify` |

### ops_events

Наблюдаемость, не журнал домохозяйства. Сырой текст, секрет и значение личного факта сюда не пишутся. Отказ в секрете хранит только факт отказа.

| Столбец | Пусто | Описание |
|---|---|---|
| `id` | нет | Целый ключ строки. Прежний абзац называл вид и `detail_json`, сам ключ не называл |
| `kind` | нет | `secret_refusal`, `draft_cancelled`, `draft_expired`. В этой версии нет строки `clarification` и нет строки `search` |
| `detail_json` | нет | Коды, счётчики и длительности |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `CHECK` | `kind` | Три значения выше |
| `invariant` | `detail_json` | Нет сырого текста, секрета и значения личного факта. Это держит приложение |

### Каталог

Справочные строки, отражение словаря для будущего агента. Не факты домохозяйства. Рабочие столбцы повторяют те же коды своим `CHECK` и на эти таблицы внешним ключом не ссылаются. Почему так, и закрытый тип в приложении — [ADR-0035](../../adr/ru/0035-closed-lists-by-check.md). Слайс 1 создаёт пять таблиц и вставляет посев. Слайсы 1–7 не читают таблицы, чтобы узнать код. Слайс 8 читает `writes_event` и `in_router_schema` из `catalog_commands`.

| Столбец | Пусто | Описание |
|---|---|---|
| `code` | нет | Одно значение справочника. Есть во всех пяти таблицах |

У `catalog_commands` ещё два столбца:

| Столбец | Пусто | Описание |
|---|---|---|
| `writes_event` | нет | `0` у `find` и `cancel`. У остальных command онтологии `1` |
| `in_router_schema` | нет | `0` у `expire`: в схему routing AI model он не входит. У остальных command `1` |

| Вид | Столбцы | Описание |
|---|---|---|
| `PRIMARY KEY` | `code` | В каждой из пяти таблиц свой |
| `CHECK` | строки `catalog_node_kinds` | `place`, `thing`, `digital`, `person` |
| `CHECK` | строки `catalog_relations` | `placed-in` |
| `CHECK` | строки `catalog_event_types` | Семь типов event, включая `alias_added` |
| `CHECK` | строки `catalog_sensitivity` | `ordinary`, `personal`. Секрета нет |
| `CHECK` | строки `catalog_commands` | Command онтологии. Признаки `writes_event` и `in_router_schema` как в таблице столбцов |

### schema_meta

Одна строка на файл базы.

| Столбец | Пусто | Описание |
|---|---|---|
| `ontology_revision` | нет | Сейчас `2026-11-23`. Слайс 1 вставляет строку только с этим столбцом |
| `embedding_ai_model` | да | Нет, пока слайс 6 не добавит столбец на новом файле. Тогда здесь имя embedding AI model, с которой посчитаны векторы этого файла |
| `embedding_dimensions` | да | Нет, пока слайс 6 не добавит столбец. Размерность вшита в виртуальные таблицы векторов в момент их создания. Что происходит с projection при смене имени, не решено ([открытые вопросы](open-questions.md)) |

| Вид | Столбцы | Описание |
|---|---|---|
| `invariant` | вся таблица | Одна строка. Отдельного столбца-ключа нет. `CHECK` не умеет считать строки таблицы |

## Индексы и полнотекст

Первичные ключи, `UNIQUE` и `CHECK` записаны у таблиц. Ниже только дополнительные индексы чтения:

- `events (correlation_id)`, `events (node_id)`, `events (cause_event_id)`;
- частичный `events (valid_until)` где срок задан;
- `edges (parent_node_id)`, `closure (descendant_id)`;
- частичный `outbox (id)` где `delivered_at` пуст;
- `drafts (expires_at)` где `status = 'open'`.

Полнотекст — модуль FTS5 из поставки SQLite, не отдельный пакет. Токенизатор `trigram`: бытовые формы по-русски должны находиться без стеммера. В индекс попадают только принятые имена, alias и принятые утверждения. Перед записью в индекс и перед запросом покрытия приложение приводит текст к одному регистру (Unicode casefold). В столбцах журнала и projection регистр остаётся тем, который вернула AI model.

- `node_fts` — canonical name и alias актуального или, во втором проходе, выбывшего узла;
- `statement_fts` — предикат и значение.

`sqlite-vec`, косинус, размерность из `schema_meta`:

- `node_vec`: ключ `node_id`, столбец `embedding`;
- `statement_vec`: ключ — пара `subject_node_id`, `predicate`, та же, что `PRIMARY KEY` таблицы `statements`; столбец `embedding`.

В вектор кладётся принятый текст. Для семейства E5 приложение добавляет prefix `passage:` при записи и `query:` при поиске; prefix в таблицах не хранится. Сырая фраза в индекс не кладётся.

Покрытие слов ([ADR-0019](../../adr/ru/0019-word-coverage.md)) собирает набор записи. Слово из одного знака ограничением не является. Слово из двух знаков — ограничение, если его нет в закрытом списке служебных слов: сверка — равенство целого слова после casefold с целым словом имени, alias или неистёкшего утверждения. Слово из трёх и больше знаков — один триграммный запрос к `node_fts` и к `statement_fts`. Набор — пересечение. Попадание утверждения относится к его субъекту и только к неистёкшей строке. Предки сужают набор через `closure`. `find` объединяет прозвучавшую фразу, каждый синоним запроса и, когда порог есть, близкие векторы этих фраз ([ADR-0037](../../adr/ru/0037-find-expands-the-set.md)).

`find` по непустому набору перечисляет каждый путь и черновик не открывает. Порядок внутри набора — два гибридных прохода, узлы и утверждения; внутри прохода списки FTS5 и векторов сливаются через RRF. Параметр `:rrf_k` схема не назначает. У записи ранг узел вне набора не добавляет. У `find` ранг только упорядочивает объединение.

Слово неизвестно, если его нет ни у актуального, ни у выбывшего. У `find` при известных и неизвестных словах точный набор пуст, а похожий — пересечение известных слов. Ответ называет неизвестные слова и говорит, что точного совпадения нет. Command записи остаётся на пути пустого пересечения. Пустой точный набор без неизвестных слов повторяет полное покрытие по `retired`. След выбытия не смешивается с актуальными узлами. Если ни одно слово никого не нашло, членство решает прежний гибридный проход и неназначенные пороги уверенности.

Журнал защищён от правки:

```sql
CREATE TRIGGER events_append_only_update
BEFORE UPDATE ON events
BEGIN
  SELECT RAISE(ABORT, 'events are append-only');
END;

CREATE TRIGGER events_append_only_delete
BEFORE DELETE ON events
BEGIN
  SELECT RAISE(ABORT, 'events are append-only');
END;
```

## Что делает одна transaction

Общее для любой входящей доставки: вставить `inbound_messages`. Конфликт уникальности — останов без новой работы.

Секретная command: не создавать узлы, event и черновик. В той же transaction — `ops_events.secret_refusal` и `outbox` с текстом отказа без значения. Остальные command фразы обрабатываются дальше.

Однозначная command без иждивенцев: event, projection (`nodes`, `node_aliases`, `edges`, `closure`, `statements`), при необходимости `outbox`. Тот же родитель и тот же тип связи — пустая запись в журнал.

Новая цепочка, спор родителя, несколько кандидатов, личный класс: `drafts` со статусом `open` и уже исполненный однозначный префикс не откатывается. Этот префикс был своей transaction.

`retire` при актуальных детях (`edges.parent_node_id = узел` и `nodes.status = 'active'`): event нет, черновик `retire_children`. Ответ «вместе» — одна transaction, выбытие родителя и по event `node_retired` на каждого ребёнка с `cause_event_id`.

`restore`: если последнее ребро ведёт к актуальному родителю, `node_restored` и статус `active`. Если родитель выбыл, черновик `restore_parent`, без event.

`expire` по сроку на ребре листа: `node_retired`, актор-планировщик, `cause_event_id` на `edge_set`, уведомление в `chat_id` того event. Если у узла есть актуальные дети, планировщик не каскадирует: открывает `retire_children` и уведомляет чат. Истечение утверждения: `statement_expired`, статус projection `expired`.

Reply на ещё открытый вопрос в пределах `expires_at` продолжает этот черновик. Сообщение без reply вставляет `inbound_messages` и разбирается само, черновики не закрывая. Секреты отклоняются шаблоном, текст никуда не кладётся. Планировщик по `expires_at` ставит `expired` и `ops_events.draft_expired`, без строки `outbox`. Reply на `expired` пишет `outbox` с отказом треда и command не исполняет.

## Прогон диска одной цепочкой строк

После согласия на фразу про диск Samsung 870 EVO в пустой базе, одна correlation, класс `ordinary`:

| Event | Тип | Дальше в projection |
|---|---|---|
| дом в Минске | `node_introduced` | `nodes.status = active`, вид `place` |
| кабинет | `node_introduced` | вид `place` |
| системный блок | `node_introduced` | вид `thing` |
| диск | `node_introduced` | вид `thing` |
| кабинет → дом | `edge_set`, `placed-in` | строка `edges` |
| блок → кабинет | `edge_set`, `placed-in` | строка `edges` |
| диск → блок | `edge_set`, `placed-in` | строка `edges`; родитель — блок |

`closure` содержит предков диска: блок, кабинет, дом. Подъём по `edges` даёт тот же путь.

Пароль из четвёртой фразы не даёт ни одной из этих строк. День рождения после «да» даёт `node_introduced` вида `person` с классом `personal` и `statement_set` без строки в `edges`.

## Схема сознательно не фиксирует

Пороги похожести согласуют позже ([ADR-0022](../../adr/ru/0022-similarity-thresholds-later.md)). Число `:rrf_k` и потолок command во фразе схема не назначает: имена и стартовые значения лежат в [каталоге настроек](settings.md). Слова отмены — [ADR-0023](../../adr/ru/0023-cancel-command.md). Тексты ответов бота — [ADR-0021](../../adr/ru/0021-interface-language.md); секрет по-прежнему не цитируется. Покрытие слов назначено в [ADR-0019](../../adr/ru/0019-word-coverage.md) и порогом не является. Ритм локальных копий — [ADR-0015](../../adr/ru/0015-runtime-and-stack.md). Проверки кода и сканеры — [ADR-0016](../../adr/ru/0016-agent-workspace.md). Способ хранения ключей процесса — [ADR-0013](../../adr/ru/0013-process-secrets.md). В таблицах базы этих ключей нет.
