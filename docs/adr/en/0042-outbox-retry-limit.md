# ADR-0042. Outbox retry limit

- Status: accepted
- Date: 2026-12-02

## Context

[ADR-0007](0007-outbox-and-scheduler.md) stores a notify instruction until Telegram accepts the send. Slice 7 incremented `attempt_count` and sent the same body on the next flush. A chat that blocked the bot, or a message Telegram will never accept, would be sent on every flush.

## Decision

`flush_outbox(now)` skips a row whose `attempt_count` is 8 or more. It skips a row whose `next_attempt_at` is later than `now`. Null `next_attempt_at` means the row may be sent now.

A failed attempt leaves `delivered_at` and `sent_telegram_message_id` empty. While `attempt_count` is below 8, `next_attempt_at` becomes `now` plus `2^(attempt_count - 1)` seconds, and not more than 900 seconds. When `attempt_count` reaches 8, later flushes do not send the row. The body stays. No second outbox row is written, and no chat message is added to say the send stopped.

An accepted send clears `next_attempt_at`.

## Consequences

[ADR-0007](0007-outbox-and-scheduler.md) still holds: the outbox is the notify queue, and delivery is an adapter. Slice 7 names the checks. A row left at 8 attempts is visible in the table. This decision does not add a dead-letter table.
