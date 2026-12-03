# ADR-0021. Interface language applies only to reply templates

- Status: accepted, partially superseded by [ADR-0028](0028-one-placed-in.md)
- Revision: 2026-12-02. Four catalog rows for a failed read, a long list, an empty list, and an unreachable routing AI model.
- Date: 2026-11-23

## Context

[ADR-0015](0015-runtime-and-stack.md) left the family's replies in Russian for the first delivery and did not add a switch. [ADR-0018](0018-replies-and-router-boundary.md) did not fix template wording. The system text for the routing AI model is already English, and names enter a command as they were spoken.

A household may speak any language. Translating the database and the request to the AI model is unnecessary. Only the wrapper that code assembles around a reply changes.

## Decision

Non-secret configuration has one field, `interface_language`. Allowed values are `ru` and `en`. The starting value is `ru`. The field is one per instance, not per actor. It chooses the language of reply templates and nothing else.

The person's utterance goes to the routing AI model as spoken, with no translation. The system text for that AI model stays English, as in [ADR-0018](0018-replies-and-router-boundary.md) and the additions in [ADR-0019](0019-word-coverage.md). Names, aliases, predicates, values, paths, and the log are stored in the language of the utterance. Full text and vectors receive that same text. aiogram translation catalogs are not wired in.

Template slots are not translated. Only the fixed text around them is. A path is the names from the immediate parent up to the root, joined by ", ", in the spelling stored in the database. `{when}` is the date and time in the household zone, `YYYY-MM-DD HH:MM`. For a person, `{who}` is `display_name` when it is set, otherwise `участник` at `ru` and `a member` at `en`. For the system it is `планировщик` at `ru` and `scheduler` at `en`. A `telegram_user_id` is not substituted into a reply.

A secret refusal takes `{kind}` from a closed list, not from the utterance: пароль / password, номер документа или карты / document or card number, платёжные данные / payment data, суммы на счетах / account balances.

The catalog. A line that names a node repeats once per node. The reply note is added only to a question that waits for an answer.

| Situation | `ru` | `en` |
|---|---|---|
| Note on a question | Ответьте reply на это сообщение в течение {срок}. | Reply to this message within {lifetime}. |
| Secret refusal | {вид} не сохраняю. | I don't keep a {kind}. |
| Found one | {имя}: {путь}. | {name}: {path}. |
| Found several | Нашёл несколько. {имя}: {путь}. | Found several. {name}: {path}. |
| No exact match, similars exist | Точного совпадения нет: нет «{слова}». Похожие: {имя}: {путь}. | No exact match: no "{words}". Similar: {name}: {path}. |
| Nothing | Такой вещи нет. | There is no such thing. |
| Retired | {имя} выбыла {след}. Последнее место: {путь}. {кто}, {когда}. | {name} retired {trace}. Last place: {path}. {who}, {when}. |
| How the name was read | Понял как «{каноническое имя}». | Read this as "{canonical name}". |
| Recorded a place | Записал: {имя} лежит в {родитель}. Путь: {путь}. | Recorded: {name} is in {parent}. Path: {path}. |
| Already there | {имя} уже там: {путь}. | {name} is already there: {path}. |
| New thing | Завёл «{имя}». | Added "{name}". |
| Statement | Записал: у «{имя}» {предикат} — {значение}. | Recorded: "{name}", {predicate} — {value}. |
| Prefix already recorded | Уже записал: {что сделано}. | Already recorded: {what was done}. |
| Which node | Какая из этих? {имя}: {путь}. {чем отличается}. | Which of these? {name}: {path}. {what differs}. |
| New chain | Завести {цепочка} и записать {вещь}? | Create {chain} and record {thing}? |
| Place clash | «{родитель}» уже в {старое место}. Перенести в {новое} или завести другой? | "{parent}" is already in {old place}. Move it to {new}, or create another? |
| Personal | Записать личное: {суть}? | Record this personal fact: {gist}? |
| Children on retire | В «{имя}» ещё есть: {дети}. Выбросить вместе или напишите, куда деть каждую? | "{name}" still holds: {children}. Throw them out together, or say where each one goes? |
| Where to restore | «{имя}» раньше была в «{родитель}», его уже нет. Куда вернуть? | "{name}" used to be in "{parent}", which is gone. Where should it go back? |
| Retired, done | Выбыла: {имя}. Вместе с ней: {дети}. | Retired: {name}. With it: {children}. |
| Active again | Снова актуальна: {имя}. Путь: {путь}. | Active again: {name}. Path: {path}. |
| Fact expired | Срок вышел: {имя}, {путь}. | The time is up: {name}, {path}. |
| Statement expired | Срок вышел: у «{имя}» больше не действует «{предикат}». | The time is up: "{predicate}" on "{name}" no longer holds. |
| Question dropped | Вопрос снял, ничего по нему не записал. | Dropped the question and recorded nothing for it. |
| Thread stale | Этот вопрос уже закрыт: срок ответа вышел. | This question is already closed: the time to answer has passed. |
| Question replaced | На это сообщение уже не жду ответа. Ответьте на более позднее. | I'm not waiting on this message anymore. Reply to the later one. |
| Nothing to cancel | Отменять нечего. | There is nothing to cancel. |
| Could not read | Не разобрал фразу. Повторите другими словами. | I could not read that. Say it again in other words. |
| Too many commands | В одной фразе не больше пяти команд. Разбейте её. | One utterance holds at most five commands. Split it. |
| Empty utterance | В фразе не было команды. | That utterance had no command. |
| Routing AI model down | Сейчас не могу разобрать фразу. Повторите позже. | I cannot read that utterance right now. Try again later. |

A further interface language is a new pair of strings in this catalog. It does not translate the database.

The words that recognize a cancel are set in [ADR-0023](0023-cancel-command.md). The "question dropped" reply is chosen only after a cancel has been recognized. A `cancel` with no open question uses the "Nothing to cancel" row.

## Consequences

The sentence in [ADR-0015](0015-runtime-and-stack.md) that the first delivery replies in Russian is superseded by this decision. So is the sentence in [ADR-0018](0018-replies-and-router-boundary.md) that template wording is not fixed. Similarity thresholds stay unset. Cancel words are set in [ADR-0023](0023-cancel-command.md). The "Recorded a part" row is withdrawn by [ADR-0028](0028-one-placed-in.md). Placement uses "Recorded a place" for a part as well as for a place.
