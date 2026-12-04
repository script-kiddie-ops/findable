# Slice 1. One `locate`

- Status: accepted, 2026-11-30. This acceptance does not fill `app/`. The orchestrator starts the executor.
- Revision: 2026-12-02. This slice creates and seeds the five `catalog_*` tables and does not read them.
- Revision: 2026-12-03. The script does not create `inbound_messages` and does not declare references to it.
- Sources: [ontology](../../general/en/ontology.md) walk 2 and judgments 3 and 4, [schema](../../general/en/schema.md), reply catalog [ADR-0021](../../adr/en/0021-interface-language.md), one relation [ADR-0028](../../adr/en/0028-one-placed-in.md), one writer in the [stack](../../general/en/stack.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

This is walk 2: new `саморезы` go into the `тумбочка` that already stands in the `прихожая`.

The command arrives as a structure. Nothing in this slice reads Telegram or calls an AI model. The database is a temporary SQLite file. One connection writes it.

## In this slice

1. A new leaf. The parent is already an active node. The command introduces the node and places it with `placed-in`.
2. The same parent and the same relation. The node is already there. No event is written. The reply says so.
3. Ancestors named on the command are only a check. When each of them is already an ancestor of the parent, the command writes no edge for them. The nightstand stays in the hall without a new event.

Both writes of a new leaf share one transaction and one `correlation_id`.

## Not in this slice

A later slice specifies these. This function writes nothing for them and returns `not_in_slice`. It does not open a draft, does not move a node, and does not guess.

- An existing node and a different parent. The ontology already says that move is a new `edge_set` and that the previous edge stays in the log. This slice does not perform it.
- `assert`, `retire`, `restore`, `find`, `cancel`, `expire`.
- `sensitivity` `personal`, and any secret.
- `valid_until`. Household time zone and the scheduler are later.
- A new ancestor, a parent-place clash, several candidates, word coverage, vectors, FTS.
- Telegram, `inbound_messages`, `outbox`, the routing AI model, `heard_alias`.
- A second command in the same correlation, and idempotency of a repeated message. Those are slice 2.
- Similarity thresholds and settings edited from the chat.

## Caller input

The test inserts `actors` and `chats` first and passes their ids. `interface_language` is `ru` or `en`. `observed_at` and `recorded_at` are ISO-8601 UTC text supplied by the caller, so the test does not read the clock.

The command carries `command = locate`, `sensitivity = ordinary`, `relation = placed-in`, a `parent` id, and `ancestors` as a list of ids. The list may be empty. There is no `valid_until` and no `statement`.

A new leaf has `node.id` null, a non-empty `node.name`, and `node.kind` one of `place`, `thing`, `digital`, `person`. An "already there" call has `node.id` of an existing active node. The stored name is the name already on that row. This slice does not match a node by name: two nodes may share a canonical name, and a null id always introduces another row.

## What the function returns

`store` is the only module that touches `sqlite3`. `apply_locate` runs the transaction on that connection and returns a result. `render_locate_reply` turns the result into the catalog sentence. aiogram translation catalogs are not used.

| Outcome | When | Reply situation |
|---|---|---|
| `recorded` | New leaf committed | New thing, then Recorded a place |
| `unchanged` | Same parent and same relation, ancestors already hold | Already there |
| `not_in_slice` | Listed above | No catalog sentence |
| `rejected` | A broken precondition of an in-slice command | No catalog sentence |

`rejected` reasons: `actor_missing`, `chat_missing`, `bad_language`, `empty_name`, `bad_kind`, `parent_missing`, `parent_inactive`, `parent_is_self`, `node_missing`, `ancestor_missing`, `ancestor_not_held`, `bad_command`, `bad_relation`. `bad_command` is a command other than `locate` and other than the later-slice commands listed above, including `attach`. `bad_relation` is a relation other than `placed-in`, including `part-of`.

A rejection or `not_in_slice` leaves every table as it was.

A call that matches the list under "Not in this slice" returns `not_in_slice` even when a precondition is also broken. When an in-slice call breaks several preconditions, any one of those `rejected` reasons may be reported.

## New leaf

Preconditions, all of them, or the call is `rejected` and writes nothing:

- `actor_id` and `chat_id` exist.
- `interface_language` is `ru` or `en`.
- `node.name` is non-empty, `node.kind` is one of the four kinds, `node.id` is null.
- `parent` exists, `status = active`, and is not the child.
- Every ancestor id exists. Each is an ancestor of the parent in `closure` with `depth > 0`.

One transaction, in this order:

1. Insert `correlations`. `opening_message_id` is null. `opened_at` is `recorded_at`. There is no inbound message in this slice. The actor is the human row the test inserted, not the scheduler.
2. Insert `events` `node_introduced`. `node_id` null. `command` `locate`. `node_kind`, `canonical_name`, and `sensitivity = ordinary` set. `parser_ai_model`, `cause_event_id`, `inbound_message_id`, `valid_until`, `heard_alias`, parent, and relation are null. `actor_id`, `chat_id`, `observed_at`, and `recorded_at` are the caller's.
3. Insert `nodes`. `status = active`. `introduced_event_id` and `status_event_id` are that event. `canonical_name`, `kind`, and `sensitivity` copy the event.
4. Insert `node_aliases`. `alias` is the canonical name, `source = canonical`, `created_event_id` is the introduce event.
5. Insert `events` `edge_set` in the same correlation. `node_id` is the new node. `parent_node_id` and `relation = placed-in` are set. `sensitivity`, name, kind, `valid_until`, and `heard_alias` are null.
6. Insert `edges`. Primary key `child_node_id`. `event_id` is the `edge_set`. `valid_until` null. The parent is a different node.
7. Rebuild `closure` for the new leaf. One self-row, `depth = 0`. The parent is an ancestor at depth 1. Each of the parent's ancestors is copied with depth increased by 1. `(ancestor_id, descendant_id)` stays unique.

The path is the parent's canonical name, then each ancestor toward the root, joined by `", "`, in stored spelling. A root parent produces a path of that one name. Slots are not translated.

## Same place

Preconditions match the new leaf, except `node.id` is set and that node is `active`. Its current `edges` row has the same `parent_node_id` and `relation = placed-in`. Ancestors already hold, by the same closure check.

The function writes no `correlations` row and no `events` row. `nodes`, `node_aliases`, `edges`, and `closure` stay byte-for-byte. The result is `unchanged`. The path is built the same way.

## Replies

`render_locate_reply` uses the catalog rows and no other wording. A new leaf is two catalog sentences joined by one newline. The ontology requires the reply to say that a node was created, and the place row says where it was put.

| `interface_language` | `recorded`, first line |
|---|---|
| `ru` | `Завёл «{имя}».` |
| `en` | `Added "{name}".` |

| `interface_language` | `recorded`, second line |
|---|---|
| `ru` | `Записал: {имя} лежит в {родитель}. Путь: {путь}.` |
| `en` | `Recorded: {name} is in {parent}. Path: {path}.` |

| `interface_language` | `unchanged` |
|---|---|
| `ru` | `{имя} уже там: {путь}.` |
| `en` | `{name} is already there: {path}.` |

`{имя}` and `{name}` are the node's `canonical_name`. `{родитель}` and `{parent}` are the parent node's `canonical_name`. `{путь}` and `{path}` are the path above. This slice does not add the reply-note sentence. No question is open.

Worked example, stored names `саморезы`, `тумбочка`, `прихожая`, with `прихожая` a root and `тумбочка` placed in it. The nightstand's existing edge is not written again. The recorded reply is two lines:

- `ru` recorded: `Завёл «саморезы».` and then `Записал: саморезы лежит в тумбочка. Путь: тумбочка, прихожая.`
- `en` recorded: `Added "саморезы".` and then `Recorded: саморезы is in тумбочка. Path: тумбочка, прихожая.`
- `ru` unchanged: `саморезы уже там: тумбочка, прихожая.`
- `en` unchanged: `саморезы is already there: тумбочка, прихожая.`

## Database shape in this slice

The single SQL script gains the tables this slice writes. Later slices edit that same script. This slice does not load `sqlite-vec` and does not create FTS or vector tables.

Tables: `schema_meta`, `actors`, `chats`, `correlations`, `events`, `nodes`, `node_aliases`, `edges`, `closure`, and the five catalog tables `catalog_commands`, `catalog_node_kinds`, `catalog_relations`, `catalog_event_types`, `catalog_sensitivity`. There is no `inbound_messages`.

`correlations.opening_message_id` and `events.inbound_message_id` are nullable integer columns. This slice leaves both null. The script does not declare `REFERENCES` or a `FOREIGN KEY` from either column to `inbound_messages`. SQLite cannot reference a table this script does not create. The logical schema still has those references. Slice 2 adds the table to this same script and then the references.

`schema_meta` is one row, column `ontology_revision` only, value `2026-11-23`. Embedding columns are not in this slice's script. Slice 6 adds them on a new file.

The catalog seed is the closed lists in the schema. `catalog_commands` rows are `locate`, `retire`, `restore`, `assert`, `find`, `cancel`, `expire`. `writes_event` is `0` for `find` and `cancel`, and `1` for the other five. `in_router_schema` is `0` for `expire` and `1` for the other six. `catalog_node_kinds` is `place`, `thing`, `digital`, `person`. `catalog_relations` is `placed-in`. `catalog_event_types` is the seven event types, including `alias_added`. `catalog_sensitivity` is `ordinary` and `personal`. `apply_locate` does not read these tables. Slice 8 reads `writes_event` and `in_router_schema`.

Seed exactly one actor `kind = system`, `display_name = scheduler`, `telegram_user_id` null. The test adds the human actor and the chat.

`PRAGMA foreign_keys = ON` and WAL on the writer connection. Integer primary keys. `events` has the append-only update and delete triggers from the schema. An update or a delete of `events` aborts.

Column names and the row-shape checks are the schema's. `sensitivity` accepts only `ordinary` and `personal`. This slice writes only `ordinary`.

## Forbidden

- Calling Telegram, the network, or an AI model from this slice's tests or from `apply_locate`.
- Storing utterance text, a secret, or a token.
- Writing `outbox`, `drafts`, `inbound_messages`, `statements`. Creating the table `inbound_messages`.
- Loading allowed codes from a catalog table. The lists in code are the closed types. The seed is for the later read in slice 8.
- Deleting or updating `events`, including to represent "already there".
- Collapsing two nodes because the canonical name matches.
- A second writer connection. Tests call `apply_locate` on the one writer.
- Starting the `asyncio` loop, Litestream, or a settings file. `interface_language` arrives as the argument above.
- A chat reply whose wording is not the catalog row.

## How to check

Pytest, temporary file, no network. One test module may open the file, apply the script, and call the two functions.

1. Fixture: active `прихожая` with no edge, active `тумбочка` `placed-in` `прихожая`. Closure has the self-rows and `прихожая` as ancestor of `тумбочка` at depth 1.
2. Locate `саморезы`, kind `thing`, parent `тумбочка`, ancestor `прихожая`. Expect `recorded`, two events in one correlation (`node_introduced` then `edge_set`), one `nodes` row `active`, one canonical alias, one `edges` row, closure depths 0, 1, and 2. The nightstand's edge count stays 1. Both languages match the worked example.
3. Repeat with `node.id` of `саморезы`. Expect `unchanged`, the same event count, and the unchanged replies.
4. A second new leaf with the same canonical name and a null id inserts a different node.
5. Missing parent, retired parent, empty name, bad kind, bad language, personal sensitivity, `part-of`, command `attach`, a `valid_until`, and an existing node with a different parent each leave the database unchanged. Personal, `valid_until`, and the different parent are `not_in_slice`. `part-of` is `rejected` with `bad_relation`. `attach` is `rejected` with `bad_command`. The others are `rejected` with the reasons above.
6. An ancestor that is not above the parent is `rejected` with `ancestor_not_held` and writes nothing.
7. Update and delete on `events` abort.
8. After the script, `schema_meta` has one row and no embedding column. `catalog_commands` has seven rows: `find` and `cancel` have `writes_event` 0, `expire` has `in_router_schema` 0. `catalog_sensitivity` has no `secret` row.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model.
