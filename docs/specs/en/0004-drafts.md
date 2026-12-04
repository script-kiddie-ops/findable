# Slice 4. Drafts

- Status: accepted, 2026-11-30. This acceptance does not fill `app/`. The executor waits until slice 3 is done. The orchestrator starts it.
- Revision: 2026-12-02. A move of one resolved subject writes `edge_set` with no draft. `parent_conflict` is an ancestor's place. Closure rebuilds the subtree. `heard_alias` is written here when the chosen node did not cover every word.
- Revision: 2026-12-04. `heard_alias` sits on the event the choice already writes. `outbox.draft_id` has no `REFERENCES` in this script.
- Sources: the reply thread [ADR-0020](../../adr/en/0020-draft-reply-thread.md), cancel words [ADR-0023](../../adr/en/0023-cancel-command.md), forks in the [ontology](../../general/en/ontology.md) and the [schema](../../general/en/schema.md), reply catalog [ADR-0021](../../adr/en/0021-interface-language.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

Commands arrive as a structure. Nothing in this slice polls Telegram or calls an AI model. The database is a temporary SQLite file. One connection writes it. Tests supply message ids. `draft_ttl` arrives as a number of hours. The initial value is 24. The function does not read a settings file.

Where slice 3 returned `not_in_slice` for several candidates, an empty intersection, or an ancestor name that is not exactly one node, this slice opens a draft instead. The no-hit confidence path stays `not_in_slice`. `find` still lists paths and does not open a draft.

## In this slice

1. A chat may hold several open drafts, one per question. A message that is not a reply does not close them and runs as its own command.
2. The first write fork stops the list. Commands already committed stay. The fork and the tail sit in `payload_json`. That JSON has no raw utterance and no secret value.
3. The question text is the catalog rows for the fork, then the note. The note's `{срок}` / `{lifetime}` for the initial 24 hours is `24 часа` / `24 hours`.
4. Continuation is a reply to the delivered question. Code applies a closed choice and does not call an AI model. Any other reply text is `not_in_slice` and leaves the draft `open`. That text waits for the routing AI model in slice 8.
5. Short cancel words and the command `cancel`, as a reply to the open question, cancel the draft. Events already written stay. The tail is forgotten.
6. `expire_drafts(now)` expires an open draft whose `expires_at` has passed. It writes `ops_events` `draft_expired` and sends nothing.

## Not in this slice

- Applying `retire` or `restore`, including the answer "together" and a new parent for restore. This slice opens `retire_children` and `restore_parent`. A closed answer for those two leaves the draft `open` and returns `not_in_slice`. Slice 5 writes the household events.
- `valid_until`, the household time zone, and `expire` of a fact.
- Vectors, thresholds, and the confidence bands.
- Long polling. `mark_question_delivered` is the seam slice 7 will call from the Bot API. This slice does not open a socket.
- A second question invented by an AI model. Replacing the waiting message is in this slice only when the reply itself is a new fork this slice already knows.

`not_in_slice` wins when the call matches this list, even if a precondition is also broken.

## Opening a draft

The batch inserts `inbound_messages` as slice 2 does. A secret command is still removed first and is not copied into the payload. Its refusal line is part of the reply.

On the first fork the call inserts `drafts` and `outbox` in the same transaction as that decision:

- `drafts.status = open`. `question_kind` is one of the six schema values. `correlation_id` is the batch correlation, inserted now if the prefix wrote nothing. `payload_json` is the unapplied commands, the spoken subject name, and, for `which_node`, the candidate ids. `current_outbox_id` is the new outbox row in this same transaction. `sent_telegram_message_id` and `delivered_at` stay null until `mark_question_delivered`. `created_at` is the caller's `recorded_at`. `expires_at` is `created_at` plus `draft_ttl`. `closed_at` is null.
- `outbox.kind = notify`. `body` is the question text. `chat_id` is the caller's. `draft_id` is the draft. `reply_to_telegram_message_id` is the opening message. `sent_telegram_message_id` and `delivered_at` are null. `attempt_count` is 0.

The returned text is that body. No household event is written for the fork itself.

`mark_question_delivered(outbox_id, sent_telegram_message_id, delivered_at)` sets the sent id and `delivered_at`, and sets `expires_at` to `delivered_at` plus the `draft_ttl` already used for that draft. A second call leaves the row unchanged. Changing the argument later does not rewrite a stored `expires_at`.

## Move of the subject

Where slice 3 returned `not_in_slice` because the resolved subject already has a different parent, and the new parent is one active node, this slice writes one `edge_set` `placed-in` and does not open a draft. The previous edge stays in `events`. Closure for that node and for every descendant is rebuilt in the same transaction. The new parent must not be the subject and must not be a descendant in `closure`. That case is `rejected` with `cycle` and writes nothing. The reply is how the name was read, then the recorded-place row.

## Forks

| `question_kind` | When | Question, then the note |
|---|---|---|
| `which_node` | Lookup found several nodes, or words that do not meet on one node | `Какая из этих? {имя}: {путь}. {чем отличается}.` / `Which of these? {name}: {path}. {what differs}.` Once per candidate, ascending `nodes.id`. `{чем отличается}` is each statement `predicate — value` that is not on every candidate, joined by `", "`. Empty when they share them all. The empty-intersection fork also offers `new` |
| `confirm_chain` | Every ancestor and the leaf are new | `Завести {цепочка} и записать {вещь}?` / `Create {chain} and record {thing}?` `{цепочка}` joins the new ancestor names with ` → ` |
| `parent_conflict` | A named ancestor resolves to one active node, and the utterance names a different parent for that ancestor. The subject is not written yet | `«{родитель}» уже в {старое место}. Перенести в {новое} или завести другой?` / `"{parent}" is already in {old place}. Move it to {new}, or create another?` `{родитель}` / `{parent}` is that ancestor's `canonical_name`. `{старое место}` / `{old place}` is its current parent's name. `{новое}` / `{new}` is the named place |
| `confirm_personal` | `sensitivity` is `personal` | `Записать личное: {суть}?` / `Record this personal fact: {gist}?` `{суть}` is `predicate — value` |
| `retire_children` | `retire` of a node that has active children | The catalog row. `{дети}` joins the children's canonical names with `", "` |
| `restore_parent` | `restore` whose previous parent is retired or missing | The catalog row |

If a prefix committed, the body starts with `Уже записал: {что сделано}.` / `Already recorded: {what was done}.` `{что сделано}` is those commands' catalog sentences joined by a space. The question lines follow. The note is the last line.

The note is `Ответьте reply на это сообщение в течение {срок}.` / `Reply to this message within {lifetime}.`

## Continuation

`continue_draft` inserts the reply as `inbound_messages` with `reply_to_telegram_message_id`. The same message id is `duplicate` and writes nothing.

A reply matches the open draft whose outbox `sent_telegram_message_id` equals that id. Before delivery there is no match.

- Status `expired`: the reply is not executed. The draft stays `expired`. The text is `Этот вопрос уже закрыт: срок ответа вышел.` / `This question is already closed: the time to answer has passed.`
- Status `resolved` or `cancelled`, or a bot message that asked nothing: the reply is an independent command.
- A reply to an earlier sent id of the same draft, after a later question replaced it: nothing is executed. The text is `На это сообщение уже не жду ответа. Ответьте на более позднее.` / `I'm not waiting on this message anymore. Reply to the later one.`

The actor on events written from the reply is the sender of the reply.

Closed choices, applied without an AI model:

| Choice | How it is recognized | What it does |
|---|---|---|
| `cancel` | The command `cancel`, or the whole reply text after trimming edge whitespace and punctuation and after Unicode casefold equals `отмена`, `забудь`, `проехали`, `cancel`, `forget it`, or `never mind` | Status `cancelled`, `closed_at` set, tail dropped, no household rollback. `ops_events` `draft_cancelled` with `detail_json` `{"draft_id": <id>}`. Reply `Вопрос снял, ничего по нему не записал.` / `Dropped the question and recorded nothing for it.` |
| `yes` | Choice `yes`, or the whole reply equals `да` or `yes` under that same normalization | `confirm_chain` writes each new ancestor and the leaf, `placed-in`, ordinary, one correlation. `confirm_personal` writes `node_introduced` when the node is new, then `statement_set`, `sensitivity = personal`, and no edge when no parent was given. Status `resolved` |
| `candidate` | Choice `candidate` with a candidate `node_id`, or the whole reply equals exactly one candidate's `canonical_name` under casefold | The pending command runs on that node as in slices 1 and 2. Status `resolved` |
| `new` | Choice `new`, and the payload offers it | A new node under the spoken name and the already resolved parent. On `parent_conflict` this introduces another ancestor under the spoken ancestor name, then runs the pending leaf. Status `resolved` |
| `move` | Choice `move` on `parent_conflict` | One new `edge_set` `placed-in` for that ancestor to the named place. The previous edge stays in `events`. Closure for the ancestor and every descendant is rebuilt. The pending leaf then runs in the same transaction. Status `resolved` |

When a choice applies a command to an existing node, and that node did not cover every constraint word of the spoken subject name in the payload, the event the command writes gets `heard_alias` set to that spoken name. `node_aliases` gains a row `source = heard` in the same transaction. When the command writes no other event, the event type is `alias_added`. A new node is introduced under the spoken name and does not store that same name again as `heard`.

A `cancel` that is not a reply to an open question cancels nothing. The reply is `Отменять нечего.` / `There is nothing to cancel.` Other commands in that utterance still run.

A match inside a longer sentence is not a cancel and not a `yes`. Both languages are recognized regardless of `interface_language`.

`together` (`вместе` or `together` as the whole reply) and a restore parent choice are closed answers this slice does not apply. The draft stays `open`. The outcome is `not_in_slice`.

A reply to the open question that is itself a fork replaces the waiting outbox, keeps status `open`, and counts `draft_ttl` from that question's own delivery. The previous sent id then answers with the replaced-question row.

## Expiry

`expire_drafts(now)` selects `open` drafts with `expires_at` less than or equal to `now`. Each becomes `expired`, `closed_at = now`. One `ops_events` row `draft_expired`, `detail_json` `{"draft_id": <id>}`. No `outbox` row and no catalog sentence. Household events stay.

`detail_json` has no raw text, no secret, and no personal value.

## Database shape in this slice

The script gains `drafts`, `outbox`, and `ops_events`. Later slices edit that same script. This slice writes `ops_events` only for `draft_cancelled` and `draft_expired`. `drafts.current_outbox_id` references `outbox.id`. `outbox.draft_id` is a nullable integer and this script does not declare `REFERENCES` from it: SQLite cannot declare both ends of that cycle in one script. The application still stores the draft id there.

`PRAGMA foreign_keys = ON` and WAL. `events` stays append-only.

## Forbidden

- Polling Telegram, opening a socket, or calling an AI model.
- Putting the reply text, an earlier utterance, or a secret value into `payload_json` or `detail_json`.
- Rolling back a committed prefix.
- Closing a draft from a message that is not a reply to its question.
- Sending a chat message when a draft expires.
- Writing `node_retired` or `node_restored`.
- A second writer connection, the `asyncio` loop, Litestream, or a settings file.
- A chat reply whose wording is not the catalog row.

## How to check

Pytest, temporary file, no network. `draft_ttl` is 24. `command_cap` is 5.

1. Two active nodes named `красная монтировка` under different parents. A `lookup` `assert` opens `which_node`, writes no `statement_set`, and returns both candidates, the note `24 часа`, and the English note `24 hours`. The shared name does not select a candidate. After `mark_question_delivered`, choice `candidate` with one id writes one `statement_set`, status `resolved`, and the recorded reply. The sender of the reply is `actor_id` on that event.
2. A wholly new chain `участок` → `сарай` and leaf `лопата` opens `confirm_chain` and writes no node. The word `да` as the whole reply writes the three nodes and two edges. `нет` leaves the draft `open` and is `not_in_slice`.
3. `personal` assert for a new `тётя Лена`, predicate `день рождения`, value `3 марта`, opens `confirm_personal`. Choice `yes` writes the person and the statement, no edge. A secret in the same opening utterance is absent from `payload_json` and from the question.
4. A node with an active child: `retire` opens `retire_children` and writes no `node_retired`. The whole reply `вместе` leaves the draft `open` and is `not_in_slice`. Slice 5 applies that reply.
5. A message that is not a reply runs on its own and leaves the draft `open`.
6. The whole reply `отмена`, and a separate reply that is the command `cancel`, each set `cancelled`, write `draft_cancelled`, and do not remove the prefix events. A `cancel` that is not a reply returns `Отменять нечего.` and does not change a draft.
7. `expire_drafts` after `expires_at` sets `expired`, writes `draft_expired`, and returns no sentence. A later reply to that question returns the stale-thread row and writes no household event.
8. A second fork reply replaces the waiting message. A reply to the first sent id returns the replaced-question row and executes nothing.
9. Update and delete on `events` abort.
10. One active `красная монтировка` in `погреб`, and its child `насадка`. A `lookup` `locate` onto one node `гараж` writes one `edge_set`, opens no draft, and the closure of `насадка` includes `гараж`. The same locate with the new parent `насадка` is `rejected` with `cycle` and writes nothing.
11. Active `корпус` whose parent is `кладовка`, and active place `кабинет`. A `lookup` `locate` of a new `диск` whose parent is `корпус`, with `кабинет` named as the parent's place, opens `parent_conflict`, writes no event, and the question names `корпус`. Choice `move` writes the chassis edge and the disk in one transaction.
12. Two active nodes named `красная монтировка`. A `lookup` `assert` whose spoken name is `красная фомка` opens `which_node`. Choice `candidate` with one id writes one `statement_set` whose `heard_alias` is `красная фомка`, and one `node_aliases` row `source = heard`. That call writes no `alias_added`.
13. Those two nodes sit in `погреб` and `гараж`. Active place `дача`. A `lookup` `locate` of `красная фомка` into `дача` opens `which_node`. Choice `candidate` of the node in `погреб` writes one `edge_set` whose `heard_alias` is `красная фомка`, and one `node_aliases` row `source = heard`. That call writes no `alias_added`.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model.
