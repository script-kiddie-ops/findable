# Slice 5. Retire, restore, and validity

- Status: accepted, 2026-11-30. This acceptance does not fill `app/`. The executor waits until slice 4 is done. The orchestrator starts it.
- Revision: 2026-12-04. `expire_due(now)` writes its notice and its `retire_children` question in `ru`. Slice 9 passes the household `interface_language`.
- Sources: the box walk in the [ontology](../../general/en/ontology.md), one transaction in the [schema](../../general/en/schema.md), the scheduler [ADR-0007](../../adr/en/0007-outbox-and-scheduler.md), the household time zone [ADR-0018](../../adr/en/0018-replies-and-router-boundary.md), reply catalog [ADR-0021](../../adr/en/0021-interface-language.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

Commands arrive as a structure. Nothing in this slice polls Telegram or calls an AI model. The database is a temporary SQLite file. One connection writes it. `household_timezone` arrives as an IANA name. The function does not read a settings file and does not start the `asyncio` loop. The test calls `expire_due(now)`.

Slice 4 opened `retire_children` and `restore_parent` and left their answers unapplied. This slice applies them.

## In this slice

1. `retire` of a node with no active children writes one `node_retired`. The last edge stays. The node leaves the active full-text index and enters the retired index.
2. `retire` of a node with active children still opens `retire_children` and writes no retirement yet. The answer `together`, or a complete decision for every active child, is one transaction. An active node is not left without a parent.
3. `restore` onto an active parent writes `node_restored` and, when the command names that parent, `edge_set` `placed-in`. A retired or missing previous parent stays the slice-4 question until the reply names one active parent.
4. A civil date on `locate` or `assert` is stored as `valid_until` in UTC. Code computes it. The caller does not pass a finished UTC instant.
5. `expire_due(now)` runs the system command `expire` for a fact whose `valid_until` has passed. The actor is the scheduler row. A leaf placement retires the node. A statement becomes `statement_expired`. A placement with active children opens `retire_children` once and does not cascade.

## Not in this slice

- Long polling, sockets, and the routing AI model.
- Vectors, similarity thresholds, and the confidence path.
- Parsing words such as "Sunday". Slice 8 turns a spoken hint into the civil date. This slice accepts `YYYY-MM-DD`.
- A second validity question in the chat. One zone for the household. No per-actor zone.

## Validity

`household_timezone` must be an IANA name the runtime understands. Otherwise a command that carries a date is `rejected` with `bad_timezone` and writes nothing. `expire_due` does not need the zone: the stored instant is already UTC.

The command field `valid_until` in this slice is a civil date `YYYY-MM-DD`. The stored column is the UTC instant of 00:00:00 on the next calendar day in `household_timezone`, written as ISO-8601 with `Z`. The named day is still current. The scheduler acts when `now` is greater than or equal to that instant. A full timestamp in the field is `rejected` with `bad_validity`.

The instant is copied onto the introducing event and onto the projection. `node_introduced` does not carry it. A new leaf stores it on `edge_set`. An `assert` stores it on `statement_set` and on `statements.valid_until`. An "already there" locate writes no event, so a date on that command is `rejected` with `validity_without_write` and writes nothing. A secret is still removed first. Its date is not stored.

Worked conversion: zone `Europe/Moscow`, date `2026-12-06`. Stored `valid_until` is `2026-12-06T21:00:00Z`.

## Retire

The node must be `active`. An already retired node is `rejected` with `already_retired`.

No active children: one `events` row `node_retired`, `command` `retire`, `cause_event_id` null. `nodes.status` becomes `retired`. `status_event_id` is this event. The `edges` row stays. Reply: `Выбыла: {имя}. Вместе с ней: {дети}.` / `Retired: {name}. With it: {children}.` `{дети}` and `{children}` are empty.

Active children: the slice-4 draft stays the question. No `node_retired` yet.

The continuation is one transaction:

- `together` (`вместе` or `together` as the whole reply, or choice `together`): `node_retired` for the parent, then one `node_retired` per active child with `cause_event_id` pointing at the parent's retirement. The same human actor is on every row. Last edges stay.
- A complete map, choice `children`: every active child is either `retire` or `move` to one `active` parent id. Moves are `edge_set` `placed-in` first. Each move rebuilds closure for that child and every descendant. A move under the child itself or under its descendant is `rejected` with `cycle` and writes nothing for this reply. Then the parent is retired. Then each child marked `retire` is retired with `cause_event_id`. A child that moved is not retired. A missing child, or a parent that is not `active`, leaves the draft `open` and writes nothing for this reply.

The draft then becomes `resolved`. The reply is the Retired-done row. `{дети}` joins the retired children's canonical names with `", "`. Moved children are not in that slot.

## Restore

The node must be `retired`. An active node is `rejected` with `already_active`.

The last edge's parent is `active`, and the command names no other parent: `node_restored`, `command` `restore`, `nodes.status = active`, `status_event_id` this event. The edge stays. The name returns to the active full-text index.

The command names an `active` parent: `node_restored` and `edge_set` `placed-in` that parent, same correlation. The previous edge stays in `events`. Closure for that node and for every descendant is rebuilt in the same transaction. The new parent must not be the node and must not be a descendant. That case is `rejected` with `cycle` and writes nothing.

The last parent is `retired` or missing: the slice-4 `restore_parent` draft stays open until choice `parent` carries an `active` node id. That reply writes `node_restored` and `edge_set`, then `resolved`. A parent that is not `active` leaves the draft `open` and writes nothing.

Reply: `Снова актуальна: {имя}. Путь: {путь}.` / `Active again: {name}. Path: {path}.` The path is the slice-3 where-path.

## Expire

`expire_due(now)` selects introducing events whose `valid_until` is less than or equal to `now` and whose projection is still current. Each fact is its own transaction. The actor is the single `kind = system` row. `command` is `expire`. `cause_event_id` is the event that carried `valid_until`. `chat_id` is that event's chat. `parser_ai_model` is null.

A placement whose node has no active children: `node_retired`. The edge stays. The node moves to the retired full-text index.

A placement whose node has active children: open one `retire_children` draft, as slice 4 does, and write no `node_retired`. The outbox body is that question, `reply_to_telegram_message_id` the opening message when it is known. A later pass does not open a second draft for the same cause event and does not retire the node. Expiry of that draft does not retire anyone.

A statement: `statement_expired`, `statement_predicate` set, `statement_value` null. The projection becomes `expired`, `expired_event_id` is this event, and the statement leaves the active statement index. The subject node stays `active`.

The notice is an `outbox` row `notify`, with no draft note. It replies to the opening message when that id is known. Bodies:

| `interface_language` | Placement |
|---|---|
| `ru` | `Срок вышел: {имя}, {путь}.` |
| `en` | `The time is up: {name}, {path}.` |

| `interface_language` | Statement |
|---|---|
| `ru` | `Срок вышел: у «{имя}» больше не действует «{предикат}».` |
| `en` | `The time is up: "{predicate}" on "{name}" no longer holds.` |

There is no chat sentence when the opening message is unknown. The events are still written.

`expire_due(now)` has no language argument. This slice does not read the settings file, and `chats` has no language column. The notice and the `retire_children` question it opens use `ru`, the initial `interface_language`. Slice 9 reads that setting and passes it into the scheduler.

On `find`, the retirement trace from slice 3 fills `{след}` / `{trace}` with `вместе с «{причина}»` / `with "{cause}"` when `cause_event_id` points at another node's `node_retired`. Otherwise that slot stays empty. `{кто}` / `{who}` and `{когда}` / `{when}` stay the retiring event's actor `display_name` and `recorded_at`.

## Worked example

`гараж` is an active root. `ящик с инструментами` is `placed-in` `гараж`. `монтировка` and `набор ключей` are `placed-in` the box. `верстак` is another active root.

`retire` of the box writes nothing and asks the children question. The whole reply `вместе` writes three `node_retired` rows. The children's `cause_event_id` is the box retirement. Edges remain. `find` for `монтировка` returns the Retired row with trace `вместе с «ящик с инструментами»`, path `гараж`, and does not mix the box into an active answer.

A later `restore` of `набор ключей` onto `верстак` writes `node_restored` and `edge_set`. The reply path is `верстак`.

A new leaf `гостевой бейдж` `placed-in` `тумбочка`, civil date `2026-12-06`, zone `Europe/Moscow`, stores `valid_until` `2026-12-06T21:00:00Z` on the `edge_set` only. `expire_due` at that instant writes `node_retired`, `command` `expire`, actor `scheduler`, `cause_event_id` the `edge_set`, and the fact-expired notice.

## Forbidden

- Polling Telegram, opening a socket, or calling an AI model.
- Retiring a parent while an active child still has no new parent and no retirement in the same transaction.
- Cascading `expire` through children.
- Storing a caller-supplied UTC instant, or a validity on a secret, or a validity without an introducing event.
- Deleting or updating `events`. The last edge of a retired node stays.
- Starting the `asyncio` loop, Litestream, or a settings file.
- A chat reply whose wording is not the catalog row.

## How to check

Pytest, temporary file, no network. Zone `Europe/Moscow` unless a test says otherwise.

1. The worked box. Before `вместе`, the retirement count is 0. After it, three `node_retired` rows, edges unchanged, and `find` for `монтировка` matches the trace and the path `гараж`. An active `find` for another thing does not include the box.
2. `restore` of `набор ключей` onto an active `верстак` writes `node_restored` and `edge_set`. The reply is the Active-again row with path `верстак`.
3. Retire `верстак` first. `restore` of the keys opens `restore_parent` and writes nothing. Choice `parent` with an active id then writes both events.
4. A map that moves `монтировка` to `верстак` and retires `набор ключей` retires the box and the keys only. The crowbar stays `active` under `верстак`. A map that omits one child writes nothing and leaves the draft `open`.
5. The guest-badge date stores `2026-12-06T21:00:00Z` on `edge_set` and not on `node_introduced`. `expire_due` at that instant retires the badge, sends the fact-expired notice, and a second call does not add an event.
6. An `assert` with the same civil date expires to `statement_expired`, `statement_value` null, projection `expired`. The subject stays `active`. The statement is no longer an active coverage hit.
7. A dated locate of a node that already has that parent is `validity_without_write` and writes nothing. A full timestamp is `bad_validity`. An unknown zone name is `bad_timezone`.
8. `expire_due` on a dated node with an active child opens one `retire_children` draft and no `node_retired`. A second pass does not open another draft.
9. Update and delete on `events` abort.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model.
