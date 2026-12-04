# Slice 7. Telegram

- Status: accepted, 2026-11-30. This acceptance does not fill `app/`. The executor waits until slice 6 is done. The orchestrator starts it.
- Revision: 2026-12-02. `flush_outbox` waits and stops after eight failures ([ADR-0042](../../adr/en/0042-outbox-retry-limit.md)). An empty list here still waits for slice 8.
- Revision: 2026-12-03. Slice 2 already added `inbound_messages` and the references. This slice inserts rows and does not add the table.
- Revision: 2026-12-03. If slice 6 did not add `import-linter`, this slice does ([ADR-0043](../../adr/en/0043-gates-that-join-later.md)).
- Sources: the channel [ADR-0014](../../adr/en/0014-telegram-channel.md), the outbox [ADR-0007](../../adr/en/0007-outbox-and-scheduler.md), secrets [ADR-0005](../../adr/en/0005-sensitivity-classes.md), the reply thread [ADR-0020](../../adr/en/0020-draft-reply-thread.md), the reply catalog [ADR-0021](../../adr/en/0021-interface-language.md), `chats`, `inbound_messages`, and `outbox` in the [schema](../../general/en/schema.md), the long-polling task in the [stack](../../general/en/stack.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

Slice 2 already added `inbound_messages`. `correlations.opening_message_id` and `events.inbound_message_id` already reference `inbound_messages(id)`. This slice inserts rows. It does not add the table.

The test drives a stand-in transport. `get_updates(offset)` returns updates. `send_message(chat_id, text, reply_to_message_id)` returns a sent message id or fails. Nothing in the test opens a socket, starts the `asyncio` loop, reads a settings file, or calls a routing AI model. `allowed_chat_ids` and `interface_language` arrive as arguments. One connection writes the database.

The production adapter is aiogram 3.x, long polling only. Building it needs the bot-token file. This slice's tests never build it.

## In this slice

1. `poll_once(offset)` takes updates in `update_id` order and returns the next offset. The offset moves after that update's transaction commits. A failed send does not move it back.
2. An empty allowlist does not start. A chat outside the list is not stored and gets no reply. The offset still moves.
3. The same `telegram_chat_id` and `telegram_message_id` do no further work. The utterance text is not stored.
4. A supplied command list runs through the earlier slices. The reply is one `outbox` row. `flush_outbox` hands that body to the stand-in and finishes the row when the send is accepted.
5. A secret refusal now also writes `ops_events`. The value stays out of the body.
6. A question body already carries the note. A late reply to an expired draft sends the stale-thread row and runs no command.

## Not in this slice

- The routing AI model. A message that is not a reply, and whose command list is empty, inserts `inbound_messages` and writes no `outbox` and no household event. Slice 8 fills that list. This slice does not guess a command from the text.
- Delivery to a phone, a read receipt, or a retry after the Bot API has accepted the send.
- A second inbound queue, a broker, or an offset column. The running poll remembers the next offset. After a new process starts, a redelivered `message_id` does no further work.
- Rebuilding vectors when the embedding AI model changes. Similarity thresholds stay unset.
- aiogram dialog state, scenes, and its translation catalogs.

## Intake

An update carries `update_id`, `telegram_chat_id`, an optional chat title, `telegram_user_id`, an optional display name, `telegram_message_id`, an optional `reply_to`, the utterance text, and an optional command list. The text is for the closed-choice path and for the test's proof that it was not stored. It is not a column.

`interface_language` is `ru` or `en`. Anything else is `bad_language`, and the poll writes nothing. An empty `allowed_chat_ids` is `empty_allowlist`, and the poll writes nothing.

A chat outside the list creates no `chats` row, no `actors` row, no `inbound_messages` row, and no `outbox` row.

An allowed chat, the first time, inserts `chats` with that `telegram_chat_id` and the title when the update has one. The sender, the first time, inserts `actors` with `kind = human`, that `telegram_user_id`, and the display name when the update has one. Then the call inserts `inbound_messages` with no text. `observed_at` and `received_at` are the caller's UTC timestamps.

The same pair of chat and message id commits nothing more. The offset still becomes `update_id + 1`. Two updates in one poll run in `update_id` order, even when the stand-in returns the higher one first.

A reply to a delivered question uses the slice-4 and slice-5 continuation. The reply text is not stored. A reply that is not a closed choice leaves the draft `open`, writes no `outbox`, and waits for slice 8.

## Sending

One result of an update is one `outbox` row. `body` is the catalog text already defined, lines joined by a newline. `reply_to_telegram_message_id` is the person's `telegram_message_id`. `draft_id` is set only on a question. `attempt_count` starts at 0. A question body is the one slice 4 stored, note included. A result and a validity notice have no note.

The script gains nullable `outbox.next_attempt_at`. Null means the row may be sent now.

`flush_outbox(now)` reads undelivered rows in `id` order. It skips a row whose `attempt_count` is 8 or more. It skips a row whose `next_attempt_at` is set and is later than `now`. Each attempt that it starts adds 1 to `attempt_count` first.

- The stand-in accepts: set `sent_telegram_message_id` and `delivered_at` to the returned id and the caller's timestamp. Clear `next_attempt_at`. A row with `draft_id` then follows `mark_question_delivered`. A second flush does not send it again.
- The stand-in fails and `attempt_count` is still below 8: `delivered_at` stays null, the sent id stays null, and `next_attempt_at` becomes `now` plus `2^(attempt_count - 1)` seconds, and not more than 900 seconds. A flush before that time does not send. A flush at that time sends the same body.
- The stand-in fails and `attempt_count` reaches 8: the row stays undelivered and later flushes do not send it. No new outbox row is written. The decision is [ADR-0042](../../adr/en/0042-outbox-retry-limit.md).

The row does not record whether a phone displayed it.

A secret command is still removed before its own rows. The same transaction writes one `ops_events` row, `kind = secret_refusal`. `detail_json` has one key, `secret_kind`, and the closed code. It has no value and no utterance. The refusal line in the outbox body is the catalog sentence. Other commands in the list still run and share that one body. A secret-only update inserts `inbound_messages` and no correlation.

| `secret_kind` | `ru` body | `en` body |
|---|---|---|
| `password` | `пароль не сохраняю.` | `I don't keep a password.` |
| `document_or_card` | `номер документа или карты не сохраняю.` | `I don't keep a document or card number.` |
| `payment` | `платёжные данные не сохраняю.` | `I don't keep a payment data.` |
| `account_balance` | `суммы на счетах не сохраняю.` | `I don't keep a account balances.` |

Each body is the catalog sentence with `{вид}` or `{kind}` from slice 2.

A reply to an expired draft inserts the inbound row and one outbox row whose body is `Этот вопрос уже закрыт: срок ответа вышел.` / `This question is already closed: the time to answer has passed.` No command runs. A reply to a replaced question uses that catalog row the same way.

`open_transport` without the token file returns `token_missing` and does not open a socket. The test does not call it.

## Worked example

`погреб` is already an active place. The allowlist is `1001`. `interface_language` is `ru`.

Update `10`: chat `1001`, title `Дом`, user `501`, display name `Аня`, message `7`, text `положил изоленту в погреб`, one `locate` of a new `изолента` in `погреб`. `poll_once(0)` inserts the chat, the human actor, one inbound row, and the slice-1 events. The outbox body is the catalog sentences for a new thing and a recorded place. `reply_to` is `7`. The body has no note. The next offset is `11`. No table contains `положил изоленту в погреб`.

`flush_outbox` calls `send_message(1001, body, 7)`. The stand-in returns `8`. The row then has sent id `8`, `delivered_at` set, and `attempt_count` 1.

Update `11` from chat `2002` with text `чужой` stores nothing. The next offset is `12`. No table contains `чужой`.

## Forbidden

- Storing utterance text, a secret value, or a bot token in any table, log, or reply.
- Opening a socket, starting the `asyncio` loop, or calling a routing AI model from this slice's tests.
- Replying to a chat outside the allowlist, or starting on an empty list.
- Confirming delivery from anything other than the stand-in's accepted send.
- A second inbound queue, or an offset stored in a new column.
- Parsing free text into a command. An empty command list on a non-reply stays silent.
- aiogram dialog state, scenes, or its translation catalogs.
- A chat reply whose wording is not the catalog row.

## How to check

Pytest, temporary file, stand-in transport, no network. `draft_ttl` is 24.

1. The worked poll and flush. The utterance is absent from every table. The sent call uses chat `1001`, the catalog body, and reply id `7`. A second flush does not send again.
2. The stand-in fails once. `attempt_count` is 1, `delivered_at` is null, and `next_attempt_at` is one second later. A flush before that time does not send. A flush at that time sends the same body, sets the sent id, and leaves `attempt_count` at 2. After eight failures the next flush sends nothing.
3. An empty allowlist writes nothing. Chat `2002` writes nothing and the offset moves. A second update with message `7` in chat `1001` adds no inbound row and no outbox row.
4. Two updates returned higher `update_id` first are applied lower first. The next offset is one past the higher id.
5. A secret `password` whose value is `<secret-value>`, beside one ordinary `locate`, writes one `ops_events` row `secret_refusal` with `detail_json` `{"secret_kind":"password"}`. The outbox body contains `пароль не сохраняю.` and the locate lines, and does not contain `<secret-value>`. No table contains that value. The `en` body contains `I don't keep a password.`
6. Two `красная монтировка` nodes and a lookup `assert` open `which_node`. The stored body contains `24 часа`. After a successful flush, `expires_at` is `delivered_at` plus 24 hours. The same question at `en` contains `24 hours`. The sent text equals the stored body.
7. After `expire_drafts`, a reply to that sent id sends the stale-thread row, writes no household event, and does not contain the reply text in any table.
8. A non-reply with an empty command list inserts one inbound row and no outbox row. Slice 8 fills that list or sends the empty-utterance sentence.
9. `open_transport` without a token file returns `token_missing` and the stand-in records no send.
10. Update and delete on `events` abort.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model. If `import-linter` is not in the command yet, this slice adds it and includes `telegram` in the contract from [ADR-0043](../../adr/en/0043-gates-that-join-later.md). `hadolint` is not in this command.
