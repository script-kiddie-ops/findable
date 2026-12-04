# Slice 2. Ordinary `assert` and a batch

- Status: accepted, 2026-11-30. This acceptance does not fill `app/`. The executor waits until slice 1 is done. The orchestrator starts it.
- Revision: 2026-12-03. This slice adds `inbound_messages` and the two foreign keys slice 1 left off.
- Sources: [ontology](../../general/en/ontology.md) commands, sensitivity, and several commands; [schema](../../general/en/schema.md) `statements`, `inbound_messages`, and one transaction; reply catalog [ADR-0021](../../adr/en/0021-interface-language.md); secrets [ADR-0005](../../adr/en/0005-sensitivity-classes.md); the list cap [ADR-0006](../../adr/en/0006-multi-command-hitl.md); a statement stays text [ADR-0036](../../adr/en/0036-statements-select-nodes.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

The commands arrive as a structure. Nothing in this slice reads Telegram or calls an AI model. The database is a temporary SQLite file. One connection writes it. Slice 1's `apply_locate` stays as specified. This slice adds `apply_commands`.

## In this slice

1. An ordinary `assert` on an active node the caller already names by id. The value is text. The object does not become a node.
2. A list of independent `locate` and `assert` commands, one correlation, one inbound message. `command_cap` is 5. The function receives that number as an argument and does not read a settings file.
3. The same `chat_id` and `telegram_message_id` again. No second batch.
4. A secret command is removed before any database row of that command. The reply names the kind and does not contain the value. Later commands in the list still run.
5. The same active statement again. No new event.

A `locate` in the list follows slice 1 for the new leaf and for the same place, including those replies. It shares this batch's correlation and inbound message. It does not open a second correlation.

## Not in this slice

A later slice specifies these. The command writes nothing for them. Commands already committed in this call stay committed. The tail after the stopping command is not run and is not stored.

- `find`, `retire`, `restore`, `cancel`, `expire`, and `synonyms`.
- `sensitivity` `personal`. A secret is in this slice; personal confirmation is not.
- `valid_until`. Household time zone and the scheduler are later.
- A new node on `assert` (`node.id` null), a new ancestor, a parent-place clash, several candidates, word coverage, vectors, FTS.
- `outbox`, `drafts`, `ops_events`. The secret refusal in this slice is the returned sentence only. The schema's `ops_events` and `outbox` rows for that refusal wait for the Telegram slice.
- `heard_alias`, the routing AI model, long polling.
- Similarity thresholds and settings edited from the chat.

`not_in_slice` wins when the command matches this list, even if a precondition is also broken.

## Caller input

The test inserts `actors` and `chats` first and passes their ids. `interface_language` is `ru` or `en`. `observed_at` and `recorded_at` are ISO-8601 UTC text supplied by the caller. `telegram_message_id` is supplied by the caller. This slice does not fix the SQLite type of a Telegram identifier beyond the schema column.

`command_cap` is 5. A list longer than that is `rejected` with `over_cap` and writes nothing, including no `inbound_messages` row. This slice's caller has not accepted a channel update. Slice 8, after the update is accepted, keeps the inbound row, writes no household event, and sends the catalog sentence for too many commands. An empty list is `rejected` with `empty_batch` and writes nothing. Slice 8 sends the catalog sentence for an empty command list and keeps the inbound row.

Each command is `locate` or `assert`. `sensitivity` is `ordinary`, or `secret` on a command this slice removes. There is no `valid_until` and no `synonyms`.

A `locate` carries `relation = placed-in`, a `parent` id, and `ancestors` as a list of ids. The list may be empty. Slice 1's node rules apply.

An `assert` carries `node.id` of an existing node, `statement.predicate`, and `statement.value`. Both strings are non-empty. They are stored as supplied. This slice does not trim them and does not fold case. `ancestors` may be empty. A non-empty list is a check: each id exists and is an ancestor of the subject in `closure` with `depth > 0`. `parent` and `relation` are absent. The reply name is the stored `canonical_name`.

A secret command carries `sensitivity = secret`, `secret_kind` one of `password`, `document_or_card`, `payment`, `account_balance`, and the value only so the test can show it was not stored. The result does not echo the value.

## What the function returns

`store` is the only module that touches `sqlite3`. `apply_commands` runs the writes and returns one outcome per command, in the caller's order, plus a batch outcome. `render_command_replies` joins the catalog sentences with one newline. aiogram translation catalogs are not used.

| Outcome | When | Reply situation |
|---|---|---|
| `recorded` | `assert` committed, or a slice-1 new leaf committed | Statement, or the slice-1 new-thing block |
| `unchanged` | The same active statement, or slice 1's same place | Prefix already recorded, or Already there |
| `refused` | Secret removed | Secret refusal |
| `not_in_slice` | Listed above | No catalog sentence |
| `rejected` | A broken precondition, `over_cap`, or `empty_batch` | No catalog sentence |
| `duplicate` | The same chat and `telegram_message_id` already has an `inbound_messages` row | No catalog sentence |

`rejected` reasons for an in-slice command: `actor_missing`, `chat_missing`, `bad_language`, `empty_predicate`, `empty_value`, `bad_secret_kind`, `node_missing`, `node_inactive`, `ancestor_missing`, `ancestor_not_held`, `bad_command`, `bad_relation`, plus the slice-1 locate reasons. `bad_command` includes `attach`. `bad_relation` includes `part-of` on a `locate`.

A `rejected` or `not_in_slice` command writes nothing for itself. When an in-slice command breaks several preconditions, any one of those reasons may be reported.

## Order of one call

1. `over_cap` and `empty_batch` return before any insert.
2. Insert `inbound_messages` for this chat and `telegram_message_id`. `reply_to_telegram_message_id` is null. `observed_at` and `received_at` are the caller's `observed_at` and `recorded_at`. A unique conflict on `(chat_id, telegram_message_id)` returns `duplicate` and leaves every table unchanged.
3. Walk the list in order. A secret is dropped here. It does not insert `correlations`, `events`, `nodes`, `statements`, or any other row. Its outcome is `refused`.
4. The first command that still needs a household row inserts `correlations`. `opening_message_id` is the inbound row. `opened_at` is `recorded_at`. Further commands in the call reuse that correlation.
5. Each remaining `locate` or `assert` runs after the previous one has committed. A `rejected` or `not_in_slice` command stops the walk. The tail is not applied and is not stored. Committed commands stay.

A call whose every command is `refused` inserts `inbound_messages` and no correlation.

## Assert

Preconditions, all of them, or the command is `rejected` and writes nothing for itself:

- `actor_id` and `chat_id` exist.
- `interface_language` is `ru` or `en`.
- `node.id` exists and that node is `active`.
- `statement.predicate` and `statement.value` are non-empty.
- Every ancestor id exists and is an ancestor of the subject in `closure` with `depth > 0`.

If an `active` `statements` row already has this subject, this predicate, and this value, the outcome is `unchanged`. No `events` row. The projection stays byte-for-byte.

Otherwise, in the command's transaction:

1. Insert `events` `statement_set`. `command` is `assert`. `node_id` is the subject. `statement_predicate`, `statement_value`, and `sensitivity = ordinary` are set. `parent_node_id`, `relation`, `valid_until`, `heard_alias`, `parser_ai_model`, and `cause_event_id` are null. `actor_id`, `chat_id`, `inbound_message_id`, `observed_at`, and `recorded_at` are the caller's. `correlation_id` is the batch correlation.
2. Insert or replace the `statements` projection for `(subject_node_id, predicate)`. One row. `value` is the new text. `sensitivity = ordinary`, `status = active`, `valid_until` null, `expired_event_id` null, `event_id` is this event. A new value does not add a second row. The previous `statement_set` stays in `events`.

The predicate and the value are not nodes. This slice does not write an edge.

## Replies

`render_command_replies` uses the catalog rows and no other wording. A slice-1 new leaf is still two catalog sentences. A secret line uses `{kind}` from the closed list, never the value and never a word from the utterance.

| `secret_kind` | `ru` `{вид}` | `en` `{kind}` |
|---|---|---|
| `password` | пароль | password |
| `document_or_card` | номер документа или карты | document or card number |
| `payment` | платёжные данные | payment data |
| `account_balance` | суммы на счетах | account balances |

| `interface_language` | `recorded` assert |
|---|---|
| `ru` | `Записал: у «{имя}» {предикат} — {значение}.` |
| `en` | `Recorded: "{name}", {predicate} — {value}.` |

| `interface_language` | `unchanged` assert |
|---|---|
| `ru` | `Уже записал: у «{имя}» {предикат} — {значение}.` |
| `en` | `Already recorded: "{name}", {predicate} — {value}.` |

| `interface_language` | `refused` |
|---|---|
| `ru` | `{вид} не сохраняю.` |
| `en` | `I don't keep a {kind}.` |

`{имя}` and `{name}` are `canonical_name`. `{предикат}` and `{predicate}` are the stored predicate. `{значение}` and `{value}` are the stored value. A `refused` line has no value slot.

Worked example. Stored names `дача` (a root), `погреб` placed in `дача`, `красная монтировка` placed in `погреб`. One call, three commands: `assert` predicate `производитель`, value `Milwaukee`, ancestor `дача`; `locate` a new `изолента` of kind `thing` in `погреб` with ancestor `дача`; a secret `password` whose value is `<secret-value>`. The reply is four lines for `ru`:

- `Записал: у «красная монтировка» производитель — Milwaukee.`
- `Завёл «изолента».`
- `Записал: изолента лежит в погреб. Путь: погреб, дача.`
- `пароль не сохраняю.`

The `en` reply uses the catalog's English sentences and the same stored names. `<secret-value>` is not among them. The nightstand example of slice 1 is unchanged.

## Database shape in this slice

The single SQL script gains the tables this slice writes. Later slices edit that same script. This slice does not load `sqlite-vec` and does not create FTS or vector tables.

Tables added to the slice-1 set: `inbound_messages`, `statements`.

`inbound_messages` matches the logical schema: its columns, the unique pair `(chat_id, telegram_message_id)`, and foreign keys to `chats` and `actors`. The same edit declares `FOREIGN KEY` from `correlations.opening_message_id` and from `events.inbound_message_id` to `inbound_messages(id)`. Slice 1 left those columns nullable and without the reference. This slice points both at the inbound row it inserted.

`schema_meta` stays the slice-1 row.

`PRAGMA foreign_keys = ON` and WAL on the writer connection. `events` keeps the append-only triggers. An update or a delete of `events` aborts.

`statements.sensitivity` is only `ordinary` or `personal`. This slice writes only `ordinary`. A secret has no column.

## Forbidden

- Calling Telegram, the network, or an AI model from this slice's tests or from `apply_commands`.
- Storing utterance text, a secret value, or a token. A test may pass `<secret-value>` and then fail if any table or any reply contains it.
- Writing `outbox`, `drafts`, `ops_events`, FTS, or vector tables.
- Deleting or updating `events`. Replacing a statement updates the projection only.
- Introducing a node from `assert`, or making the value a node.
- Collapsing two nodes because the canonical name matches.
- A second writer connection.
- Starting the `asyncio` loop, Litestream, or a settings file.
- A chat reply whose wording is not the catalog row.
- Running the tail after `not_in_slice` or `rejected`.

## How to check

Pytest, temporary file, no network. One test module may open the file, apply the script, and call the functions. `command_cap` is 5.

1. Fixture: active `дача` with no edge, active `погреб` `placed-in` `дача`, active `красная монтировка` `placed-in` `погреб`. Closure matches those edges.
2. The worked call. Expect one `inbound_messages` row, one correlation, one `statement_set` and the slice-1 introduce plus `edge_set` for `изолента`, one `statements` row `active` with value `Milwaukee`. No row contains `<secret-value>`. Both languages match the worked reply. The crowbar's edge count stays 1.
3. A new message id with the same predicate and value. Expect `unchanged`, the same event count, and the "Already recorded" lines.
4. A new message id with the same predicate and value `Bosch`. Expect a second `statement_set`, still one `statements` row, value `Bosch`.
5. The same `telegram_message_id` as the worked call. Expect `duplicate` and the same row counts.
6. Six commands, and an empty list, each write nothing.
7. `personal`, `valid_until`, `find`, `assert` with a null id, and `attach` stop at that command. A previous ordinary `assert` in that call stays committed. `attach` is `rejected` with `bad_command`. The others are `not_in_slice`. Slice 5 rejects a full timestamp with `bad_validity`.
8. An ancestor that is not above the subject is `rejected` with `ancestor_not_held` and writes nothing for that command.
9. Update and delete on `events` abort.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model.
