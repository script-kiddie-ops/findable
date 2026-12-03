# ADR-0020. A draft lives by a reply to its question

- Status: accepted
- Date: 2026-11-23

## Context

[ADR-0018](0018-replies-and-router-boundary.md) recognizes a short answer by its text: "yes", a candidate choice, "together", a decision about children. That message closes the draft even when it is a new chat message rather than a reply to the bot's question. A self-contained utterance closes the draft as well.

In a shared chat, a "yes" with no link to the question has nothing to answer. The Telegram link is reply.

## Decision

A draft continues when any member of an allowed chat sends a reply to the bot message that asked the still-open question. The actor on the events written afterwards is the sender of that reply. A message that is not a reply does not belong to a draft and runs as its own command. It does not close open drafts.

An actor is no longer limited to one draft. One chat may hold several open questions, one per thread.

A bot message that waits for an answer is a reply to the user message that raised the question. Code adds a note: the answer must be a reply to this message, and the note names the lifetime. The note's text is the "Note on a question" row in [ADR-0021](0021-interface-language.md). The lifetime is the required non-secret setting `draft_ttl`. The starting value is 24 hours. The installer may set another lifetime; that is not forbidden. The note shows the lifetime used to compute that question's deadline.

The deadline is counted from the moment Telegram accepted the question: `expires_at = delivered_at + draft_ttl`. If the question is never accepted, the scheduler closes the draft after the same lifetime from `created_at`. Changing `draft_ttl` does not rewrite an `expires_at` already stored.

The validity scheduler, the same second entry into the domain, sets the draft's status to `expired` at the deadline, fills `closed_at`, and writes an `ops_events` row of kind `draft_expired`. It sends nothing to the chat. Events already written stay.

A reply to a question in status `expired` is not executed. The bot's answer, a reply to that late message, says the thread is stale and closed. The text is the "Thread stale" row in [ADR-0021](0021-interface-language.md). The raw text and household facts do not enter it.

A reply to an earlier question of the same still-open draft, after the bot has asked a later one, is not executed. The answer says the bot is waiting on the later message. The text is the "Question replaced" row in [ADR-0021](0021-interface-language.md).

A reply to a bot message that did not ask for an answer, and a reply to a draft in status `resolved` or `cancelled`, is an independent command. The bot's answer to it is itself a reply to that user message.

While the question is open and the deadline has not passed, code applies a closed option (`confirm_personal`, a candidate choice, "together" or a decision about children, a parent on restore, a cancel word from [ADR-0023](0023-cancel-command.md)) and does not send it to the routing AI model. Any other reply text goes to the AI model together with that draft's `payload_json`, without a database dump and without the raw text of earlier utterances. A new question in the same thread replaces the message that waits for a reply and counts `draft_ttl` again from its own acceptance by Telegram.

A notice that a fact expired is still a reply to the message that recorded the fact, when that `message_id` is still known. It carries no draft note: it does not wait for an answer.

## Status picture

The `status` values are the schema column. The picture does not add a transition. A message that is not a reply leaves every draft as it is. A reply to `expired`, `resolved`, or `cancelled` does not change that status.

```mermaid
stateDiagram-v2
  [*] --> open: a fork asks a question
  open --> open: a later question in the thread replaces the waiting message
  open --> resolved: the answer is applied within the deadline
  open --> cancelled: a cancel word or model cancel, as a reply to this question
  open --> expired: the scheduler at the deadline, with no chat message
```

## Consequences

The sentence in [ADR-0018](0018-replies-and-router-boundary.md) that a self-contained new message closes the draft no longer holds. A draft is closed by an answer within the lifetime or by a cancel. A further question does not close the thread. The deadline closes it with no chat message.

[ADR-0006](0006-multi-command-hitl.md) no longer keeps one open draft per actor and no longer refuses to execute a new utterance while a draft is open. The refusal remains only for a reply to an expired or replaced question: that text does not become a command.
