# Database schema

- Status: accepted, 2026-11-23
- Revision: 2026-12-02. An `invariant` is not a SQLite `CHECK`. Embedding columns arrive with slice 6. `source` has no `synonym`.
- Decision: [ADR-0012](../../adr/en/0012-logical-schema.md)
- Domain rules this schema fits: [ontology](ontology.md)

Table, column, command, and relation identifiers are English. They are the canonical names. If a table cannot express an ontology rule, change the ontology first.

Household names in examples are fictitious. The raw utterance and secret values have no column.

Timestamps are ISO-8601 UTC text. `PRAGMA foreign_keys = ON` is part of the schema. Internal primary keys are integers. The SQLite type of a Telegram identifier is not fixed here.

Each table lists one column per row. A key of several columns is one row of the key list, not one cell of the column list. `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, and `invariant` are the key kind. A `CHECK` is a SQLite constraint on one row. An `invariant` is a rule the application keeps. It is not a `CHECK`: a row constraint cannot see another row and cannot read the meaning of a text. In the Null column, `yes` means the value may be absent.

## Log and projections

`events` is append-only. Current whereabouts, status, and statements are projections rewritten in the same transaction as the new events.

`chats` and `inbound_messages` are Telegram channel keys, not household nodes.

A line on the picture is labeled with the column that references. The picture does not show when that column is null: that is in the key list and in the column description. The catalog tables and `schema_meta` are on the picture and reference nothing: a `CHECK` on the working column repeats the code, and there is no foreign key to the catalog. Full-text and vector virtual tables are not on the picture; their keys are in the search section.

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

`outbox` does not store `event_id`. The row is written in the same transaction as a household event or a refusal. A secret refusal has no household event.

## Tables

### actors

An actor. Exactly one system row: `kind = 'system'`, `display_name = 'scheduler'`, `telegram_user_id` null. Humans are `kind = 'human'`.

| Column | Null | Description |
|---|---|---|
| `id` | no | Internal key |
| `kind` | no | `human` or `system` |
| `telegram_user_id` | yes | Telegram user. Null only for the scheduler |
| `display_name` | yes | Display name. The scheduler's is `scheduler`. An empty human name becomes «участник» in the bot's reply |
| `introduced_at` | no | When the row appeared |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `telegram_user_id` | A human identifier does not repeat. SQLite allows several nulls in this key; the only null here is the scheduler |
| `UNIQUE` | `kind` where `kind = 'system'` | Exactly one scheduler row |
| `CHECK` | `kind` | Only `human` and `system` |

### chats

| Column | Null | Description |
|---|---|---|
| `id` | no | Internal key |
| `telegram_chat_id` | no | Telegram chat |
| `title` | yes | Label, when Telegram sent one |
| `introduced_at` | no | When the row appeared |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `telegram_chat_id` | One chat, one row |

### inbound_messages

Delivery idempotency. Message text is not stored.

| Column | Null | Description |
|---|---|---|
| `id` | no | Internal key |
| `chat_id` | no | Chat |
| `telegram_message_id` | no | Message in this chat |
| `reply_to_telegram_message_id` | yes | Telegram identifier of the message this one replies to. Not `inbound_messages.id`. Empty when there is no link |
| `actor_id` | no | Sender |
| `observed_at` | no | Utterance time |
| `received_at` | no | Process receive time |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `chat_id`, `telegram_message_id` | The same message in the same chat creates no further work |
| `FOREIGN KEY` | `chat_id` → `chats.id` | |
| `FOREIGN KEY` | `actor_id` → `actors.id` | |

### correlations

One bundle for one opening utterance. Commands from that utterance, including those completed after a draft answer, share `correlation_id`.

| Column | Null | Description |
|---|---|---|
| `id` | no | Bundle id |
| `opening_message_id` | yes | First message of the utterance. Null on a scheduler bundle |
| `opened_at` | no | When the bundle opened |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `opening_message_id` → `inbound_messages.id` | |
| `UNIQUE` | `opening_message_id` where set | For a human, one opening message is one correlation. Null scheduler rows do not collide |

### events

`find` writes no rows here. `command` in this table is `locate`, `retire`, `restore`, `assert`, or `expire`.

| Column | Null | Description |
|---|---|---|
| `id` | no | Event key |
| `correlation_id` | no | Utterance bundle |
| `cause_event_id` | yes | Causing event. Set when this row is a consequence: `expire`, or a child retired with its box. The directly chosen node carries no cause |
| `actor_id` | no | Actor |
| `chat_id` | no | Chat to notify. For a human, the utterance chat |
| `inbound_message_id` | yes | Message that accepted the event. After a clarification this is the reply, not necessarily the opening message. A scheduler event may leave it null |
| `command` | no | Command that produced the event |
| `event_type` | no | One of the seven types. Which columns are then set is the row-shape `CHECK` |
| `parser_ai_model` | yes | Routing AI model name, when that AI model built the command. Otherwise null |
| `observed_at` | no | Utterance time |
| `recorded_at` | no | Write time |
| `valid_until` | yes | Fact validity in UTC. Only on `edge_set` and `statement_set`. Code computes it from the household time zone |
| `node_id` | yes | Node the event is about. Null on `node_introduced`: the `nodes` row points at this event, not the other way |
| `parent_node_id` | yes | Parent. Required on `edge_set`. Not equal to `node_id` |
| `relation` | yes | Required on `edge_set`. Only `placed-in` |
| `node_kind` | yes | Node kind. Required on `node_introduced` |
| `canonical_name` | yes | Name. Required on `node_introduced` |
| `sensitivity` | yes | `ordinary` or `personal`. Required on `node_introduced` and on `statement_set`. `secret` is not in the check, so a secret cannot be stored by mistake |
| `statement_predicate` | yes | Required on `statement_set` and on `statement_expired` |
| `statement_value` | yes | Required on `statement_set`. Null on `statement_expired` |
| `heard_alias` | yes | The new heard form, whole. Set on `alias_added`. On another event, set only when that command also accepted a form the node did not yet cover |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `correlation_id` → `correlations.id` | |
| `FOREIGN KEY` | `cause_event_id` → `events.id` | |
| `FOREIGN KEY` | `actor_id` → `actors.id` | |
| `FOREIGN KEY` | `chat_id` → `chats.id` | |
| `FOREIGN KEY` | `inbound_message_id` → `inbound_messages.id` | |
| `FOREIGN KEY` | `node_id` → `nodes.id` | Null until the node exists |
| `FOREIGN KEY` | `parent_node_id` → `nodes.id` | |
| `CHECK` | `command` | `locate`, `retire`, `restore`, `assert`, `expire` |
| `CHECK` | `event_type` | `node_introduced`, `edge_set`, `node_retired`, `node_restored`, `statement_set`, `statement_expired`, `alias_added` |
| `CHECK` | `sensitivity` | Null, `ordinary`, or `personal` |
| `CHECK` | row shape | `node_introduced`: null `node_id`; name, kind, and class set. `edge_set`: `node_id`, `parent_node_id`, `relation` set. `node_retired` and `node_restored`: `node_id` set. `statement_set`: `node_id`, predicate, value, and class set. `statement_expired`: `node_id` and predicate set. `alias_added`: `node_id` and `heard_alias` set; no parent, relation, or statement |
| `CHECK` | `expire` | When `command` is `expire`, `event_type` is `node_retired` or `statement_expired` |
| `invariant` | expire cause | `cause_event_id` is the event that carried `valid_until`. The application checks the other row |

When a node is introduced, insert `node_introduced` first, then the `nodes` row. The log is not updated afterwards, so `events.node_id` on that introduction stays null.

### nodes

Same canonical names are allowed: two crowbars are two rows.

| Column | Null | Description |
|---|---|---|
| `id` | no | Node key |
| `kind` | no | `place`, `thing`, `digital`, `person` |
| `canonical_name` | no | Nominative name |
| `sensitivity` | no | `ordinary` or `personal` |
| `status` | no | `active` or `retired` |
| `introduced_event_id` | no | The `node_introduced` event |
| `status_event_id` | no | Latest introduce, retire, or restore |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `UNIQUE` | `introduced_event_id` | One introduction, one node |
| `FOREIGN KEY` | `introduced_event_id` → `events.id` | |
| `FOREIGN KEY` | `status_event_id` → `events.id` | |
| `CHECK` | `kind` | The four kinds |
| `CHECK` | `sensitivity` | `ordinary` or `personal` |
| `CHECK` | `status` | `active` or `retired` |

### node_aliases

A projection of names. Written in the same transaction as the event that accepted the name. The canonical name is copied here with `source = 'canonical'`. A new heard form is taken from that event's `heard_alias`, with `source = 'heard'`. When the command writes no other event, the event type is `alias_added`.

| Column | Null | Description |
|---|---|---|
| `node_id` | no | Node |
| `alias` | no | Name form |
| `source` | no | `canonical` or `heard`. A query synonym is not stored ([ADR-0037](../../adr/en/0037-find-expands-the-set.md)) |
| `created_event_id` | no | Event that fixed the name |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `node_id`, `alias` | The same form is not stored twice for one node. Two nodes may share a form |
| `FOREIGN KEY` | `node_id` → `nodes.id` | |
| `FOREIGN KEY` | `created_event_id` → `events.id` | |
| `CHECK` | `source` | `canonical`, `heard` |

### edges

The single current parent. One row per child. `relation` is `placed-in`, which also covers "is part of" ([ADR-0028](../../adr/en/0028-one-placed-in.md)).

Retire does not delete the row. It is the last known place. Setting the same parent and the same relation writes no new `edge_set`. A household root is a node with no `edges` row.

| Column | Null | Description |
|---|---|---|
| `child_node_id` | no | Child. It is also the primary key: a second row for the same child cannot exist |
| `parent_node_id` | no | Parent |
| `relation` | no | Only `placed-in` |
| `event_id` | no | The `edge_set` that placed the current edge |
| `valid_until` | yes | Copy of that event's validity, when present |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `child_node_id` | One child, one current edge |
| `FOREIGN KEY` | `child_node_id` → `nodes.id` | |
| `FOREIGN KEY` | `parent_node_id` → `nodes.id` | |
| `FOREIGN KEY` | `event_id` → `events.id` | |
| `CHECK` | `parent_node_id` | Not equal to `child_node_id` |
| `CHECK` | `relation` | Only `placed-in` |

### closure

Ancestors through `placed-in`, including disk → chassis → room. "Everything inside the house" is descendants with `depth > 0`. The ordered answer "where" walks `edges` upward. Rebuild the affected subtree in the same transaction as `edge_set`.

| Column | Null | Description |
|---|---|---|
| `ancestor_id` | no | Ancestor |
| `descendant_id` | no | Descendant |
| `depth` | no | Step count. The self-row has depth 0 |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `ancestor_id`, `descendant_id` | One ancestor–descendant pair. Depth is not part of the key |
| `FOREIGN KEY` | `ancestor_id` → `nodes.id` | |
| `FOREIGN KEY` | `descendant_id` → `nodes.id` | |
| `CHECK` | `depth` | `depth >= 0`. When `ancestor_id = descendant_id`, depth is 0 |

### statements

One current statement per subject and predicate. No place column. Value history stays in `events`.

| Column | Null | Description |
|---|---|---|
| `subject_node_id` | no | Subject node |
| `predicate` | no | Predicate, as it was named |
| `value` | no | Value as text, not a node |
| `sensitivity` | no | `ordinary` or `personal` |
| `status` | no | `active` or `expired` |
| `valid_until` | yes | Validity, when set |
| `event_id` | no | Latest `statement_set` |
| `expired_event_id` | yes | `statement_expired`, when expired |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `subject_node_id`, `predicate` | One pair, one current row. A new value replaces the projection and does not add a second row |
| `FOREIGN KEY` | `subject_node_id` → `nodes.id` | |
| `FOREIGN KEY` | `event_id` → `events.id` | |
| `FOREIGN KEY` | `expired_event_id` → `events.id` | |
| `CHECK` | `sensitivity` | `ordinary` or `personal` |
| `CHECK` | `status` | `active` or `expired`. When `expired`, `expired_event_id` is set |

### drafts

A chat may hold several open drafts, one per question ([ADR-0020](../../adr/en/0020-draft-reply-thread.md)). `payload_json` holds commands not yet applied, and the tail. Raw text and secret values are forbidden in that JSON. Command class is only `ordinary` or `personal`.

One command object: `command`, `sensitivity`, `valid_until`, `node` (`id` or null, `name`, `kind`), `parent` when present, `ancestors`, `relation`. `assert` also carries `statement` with `predicate` and `value`. Other commands omit `statement`. `find` also carries `synonyms`, a list of phrases ([ADR-0037](../../adr/en/0037-find-expands-the-set.md)). Other commands omit `synonyms`. Similarity thresholds are not stored here.

| Column | Null | Description |
|---|---|---|
| `id` | no | Internal key. `outbox.draft_id` references it. The previous paragraph did not list the column on its own |
| `status` | no | `open`, `resolved`, `cancelled`, `expired` |
| `question_kind` | no | Which question is waiting |
| `correlation_id` | no | Opening utterance bundle |
| `payload_json` | no | Commands with no secrets |
| `current_outbox_id` | yes | The outbox row of the waiting question. Set in the same transaction as the draft, once that outbox row exists. `sent_telegram_message_id` and `delivered_at` stay empty until Telegram accepts the send |
| `expires_at` | no | Deadline in UTC. From Telegram's acceptance of the question plus `draft_ttl`. From `created_at` when the question is never accepted |
| `created_at` | no | When the draft opened |
| `closed_at` | yes | When the status became `resolved`, `cancelled`, or `expired` |

`question_kind`:

| Value | When |
|---|---|
| `which_node` | Several candidates, or medium confidence. Creating a new node, when offered, is a payload option |
| `confirm_chain` | A wholly new ancestor chain |
| `parent_conflict` | An ancestor named in the utterance already has a different parent. Moving the subject itself, when that subject is one node, writes `edge_set` and does not open this question |
| `confirm_personal` | Class `personal` |
| `retire_children` | Retire of a node that has active children |
| `restore_parent` | Restore whose previous parent is retired or missing |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `correlation_id` → `correlations.id` | |
| `FOREIGN KEY` | `current_outbox_id` → `outbox.id` | A cycle with `outbox.draft_id`: both columns may be null, so an insert does not wait for a row that does not exist yet |
| `CHECK` | `status` | `open`, `resolved`, `cancelled`, `expired` |
| `CHECK` | `question_kind` | The six values in the table above |
| `invariant` | `payload_json` | No raw utterance text and no secret value. The application keeps this. A `CHECK` cannot read that meaning |

### outbox

A notify instruction, committed with the event or the refusal. There is no column pointing at the event.

| Column | Null | Description |
|---|---|---|
| `id` | no | Internal key. The partial index of undelivered rows names it |
| `kind` | no | Only `notify` for now |
| `body` | no | Ready text from code, with no secret value and no AI-model text. A secret refusal uses a fixed sentence and does not quote the value |
| `chat_id` | no | Where it is sent |
| `draft_id` | yes | Set on a question that waits for a reply. Null on a result, a refusal, a search, and a validity notice |
| `reply_to_telegram_message_id` | yes | Telegram message being answered. Empty only for a notice that has no opening message. Not `inbound_messages.id` |
| `sent_telegram_message_id` | yes | Empty until Telegram accepts the send and returns an identifier |
| `delivered_at` | yes | Null until Telegram accepts the message |
| `attempt_count` | no | The sender increments it. At 8 the row is no longer sent ([ADR-0042](../../adr/en/0042-outbox-retry-limit.md)) |
| `next_attempt_at` | yes | Null means the row may be sent now. After a failure, the earliest next send |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `FOREIGN KEY` | `chat_id` → `chats.id` | |
| `invariant` | `draft_id` | The script does not declare `REFERENCES`. SQLite cannot declare both ends of the cycle with `drafts.current_outbox_id` in one script. The application still stores the draft id |
| `UNIQUE` | `chat_id`, `sent_telegram_message_id` where the sent identifier is set | One accepted send is not recorded twice. Null `sent_telegram_message_id` values do not occupy each other |
| `CHECK` | `kind` | `notify` |

### ops_events

Observability, not the household log. No raw text, no secret, no personal value. A secret refusal records only that a refusal happened.

| Column | Null | Description |
|---|---|---|
| `id` | no | Integer key of the row. The previous paragraph named the kind and `detail_json` and did not name the key |
| `kind` | no | `secret_refusal`, `draft_cancelled`, `draft_expired`. This version has no `clarification` or `search` row |
| `detail_json` | no | Codes, counts, and durations |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `id` | |
| `CHECK` | `kind` | The three values above |
| `invariant` | `detail_json` | No raw text, no secret, and no personal value. The application keeps this |

### Catalog

Seed rows, a machine reading of the dictionary. Not household facts. Working columns repeat the same codes with their own `CHECK` and do not reference these tables with a foreign key. The reason, and the closed type in the application, are [ADR-0035](../../adr/en/0035-closed-lists-by-check.md). Slice 1 creates the five tables and inserts the seed. Slices 1–7 do not read the tables to learn a code. Slice 8 reads `writes_event` and `in_router_schema` from `catalog_commands`.

| Column | Null | Description |
|---|---|---|
| `code` | no | One catalog value. Present in all five tables |

`catalog_commands` has two further columns:

| Column | Null | Description |
|---|---|---|
| `writes_event` | no | `0` for `find` and `cancel`. `1` for the other ontology commands |
| `in_router_schema` | no | `0` for `expire`: it is not in the routing AI model schema. `1` for the other commands |

| Kind | Columns | Description |
|---|---|---|
| `PRIMARY KEY` | `code` | One per catalog table |
| `CHECK` | `catalog_node_kinds` rows | `place`, `thing`, `digital`, `person` |
| `CHECK` | `catalog_relations` rows | `placed-in` |
| `CHECK` | `catalog_event_types` rows | The seven event types, including `alias_added` |
| `CHECK` | `catalog_sensitivity` rows | `ordinary`, `personal`. No secret row |
| `CHECK` | `catalog_commands` rows | The ontology commands. `writes_event` and `in_router_schema` are as in the column table |

### schema_meta

One row per database file.

| Column | Null | Description |
|---|---|---|
| `ontology_revision` | no | Currently `2026-11-23`. Slice 1 inserts the row with this column only |
| `embedding_ai_model` | yes | Absent until slice 6 adds the column on a new file, then set to the name of the embedding AI model that computed that file's vectors |
| `embedding_dimensions` | yes | Absent until slice 6 adds the column. The dimension is baked into the vector virtual tables when those tables are created. What happens to the projection when the name changes is not decided ([open questions](open-questions.md)) |

| Kind | Columns | Description |
|---|---|---|
| `invariant` | the whole table | One row. There is no separate key column. A `CHECK` cannot count the rows of the table |

## Indexes and text search

Primary keys, `UNIQUE`, and `CHECK` are on each table. Below are only extra read indexes:

- `events (correlation_id)`, `events (node_id)`, `events (cause_event_id)`;
- partial `events (valid_until)` where set;
- `edges (parent_node_id)`, `closure (descendant_id)`;
- partial `outbox (id)` where `delivered_at` is null;
- `drafts (expires_at)` where `status = 'open'`.

Full text is the FTS5 module shipped with SQLite, not a separate package. The tokenizer is `trigram`, so Russian surface forms match without a stemmer. The index receives only accepted names, aliases, and accepted statements. Before writing the index and before a coverage query, the application brings the text to one case (Unicode casefold). Columns in the log and the projections keep the case the AI model returned.

- `node_fts` — canonical name and aliases of an active node, or, on the second pass, a retired node;
- `statement_fts` — predicate and value.

`sqlite-vec`, cosine, dimension from `schema_meta`:

- `node_vec`: key `node_id`, column `embedding`;
- `statement_vec`: key is the pair `subject_node_id`, `predicate`, the same pair as the `PRIMARY KEY` of `statements`; column `embedding`.

Vectors are built from accepted text. For the E5 family the application adds `passage:` on write and `query:` on search; the prefix is not stored. The raw utterance is not indexed.

Word coverage ([ADR-0019](../../adr/en/0019-word-coverage.md)) builds a write's set. A word of one character is not a constraint. A word of two characters is a constraint when it is not in the closed function-word list: the match is equality of the whole casefolded word against a whole word of a name, an alias, or an unexpired statement. A word of three or more characters is one trigram query against `node_fts` and `statement_fts`. The set is the intersection. A statement hit belongs to its subject, and only to an unexpired row. Ancestors narrow the set through `closure`. `find` unions the spoken phrase, each query synonym, and, once a threshold exists, the near vectors of those phrases ([ADR-0037](../../adr/en/0037-find-expands-the-set.md)).

On a non-empty set, `find` lists every path and does not open a draft. Order inside the set is two hybrid passes, nodes and statements; inside a pass, FTS5 and vector lists merge by RRF. `:rrf_k` is not fixed here. On a write, rank does not add a node from outside the set. On `find`, rank only orders the union.

A word is unknown when neither an active nor a retired node carries it. On `find`, when some words are known and some are unknown, the exact set is empty and the similar set is the intersection of the known words. The reply names the unknown words and says there is no exact match. A write stays on the empty-intersection path. An empty exact set with no unknown words repeats full coverage on `retired`. The retirement trace is not mixed with active nodes. When no word hits anything, membership falls to the previous hybrid pass and the unset confidence thresholds.

The log rejects mutation:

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

## What one transaction does

Every inbound delivery inserts `inbound_messages`. A unique conflict stops with no further work.

A secret command creates no node, event, or draft. The same transaction writes `ops_events.secret_refusal` and an `outbox` row whose body does not contain the value. Other commands in the utterance continue.

An unambiguous command with no dependents writes events and projections (`nodes`, `node_aliases`, `edges`, `closure`, `statements`) and, when needed, `outbox`. The same parent and relation write nothing.

A new chain, a parent conflict, several candidates, or class `personal` opens a `drafts` row. An unambiguous prefix already committed is not rolled back. That prefix was its own transaction.

`retire` of a node with active children (`edges.parent_node_id` and `nodes.status = 'active'`) writes no events and opens `retire_children`. The answer "together" is one transaction: retire the parent, then one `node_retired` per child with `cause_event_id`.

`restore` when the last edge points at an active parent writes `node_restored` and sets `active`. When the parent is retired, open `restore_parent` and write no events.

`expire` on a leaf edge: `node_retired`, scheduler actor, `cause_event_id` to the `edge_set`, notify that event's `chat_id`. If the node has active children, the scheduler does not cascade: it opens `retire_children` and notifies. An expired statement writes `statement_expired` and sets the projection to `expired`.

A reply to a still-open question within `expires_at` continues that draft. A message that is not a reply inserts `inbound_messages` and is parsed on its own, leaving drafts open. Secrets are refused with a template, and the text is not stored. At `expires_at` the scheduler sets `expired` and `ops_events.draft_expired`, with no `outbox` row. A reply to an `expired` draft writes an `outbox` refusal of the thread and executes no command.

## Disk phrase as rows

After consent for a Samsung 870 EVO disk in an empty database, one correlation, class `ordinary`:

| Event | Type | Projection |
|---|---|---|
| house in Minsk | `node_introduced` | `nodes.status = active`, kind `place` |
| office | `node_introduced` | kind `place` |
| system chassis | `node_introduced` | kind `thing` |
| disk | `node_introduced` | kind `thing` |
| office → house | `edge_set`, `placed-in` | one `edges` row |
| chassis → office | `edge_set`, `placed-in` | one `edges` row |
| disk → chassis | `edge_set`, `placed-in` | one `edges` row; the parent is the chassis |

`closure` lists the disk's ancestors: chassis, office, house. Walking `edges` yields the same path.

The password in the fourth walk produces none of these rows. After "yes", the birthday produces a `person` `node_introduced` with class `personal` and a `statement_set` with no `edges` row.

## Left unset

Similarity thresholds are agreed later ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)). `:rrf_k` and the command-list cap are not set here: names and initial values live in the [settings catalog](settings.md). Cancel words are [ADR-0023](../../adr/en/0023-cancel-command.md). Reply wording is [ADR-0021](../../adr/en/0021-interface-language.md); a secret is still not quoted. Word coverage is [ADR-0019](../../adr/en/0019-word-coverage.md) and is not a threshold. The local copy rhythm is [ADR-0015](../../adr/en/0015-runtime-and-stack.md). Code checks and scanners are [ADR-0016](../../adr/en/0016-agent-workspace.md). Where process secrets live is [ADR-0013](../../adr/en/0013-process-secrets.md). Those keys are not columns in this database.
