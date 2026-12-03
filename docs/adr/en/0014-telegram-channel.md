# ADR-0014. The Telegram channel: inbound queue and the duties beside it

- Status: accepted
- Date: 2026-11-22

## Context

The instance has no separate bus, no Redis, and no web UI of its own. While that lived as a list of absences, it stayed implicit which channel duties sit on Telegram itself. Two other queues run beside the channel and are easy to mix up with it: the single SQLite writer queue inside the process, and the `outbox`.

## Decision

Telegram, through the Bot API, carries the following channel duties. The application does not repeat them.

1. The inbound queue. Updates wait on Telegram's side until long polling confirms them with `offset`. The application has no second inbound queue. Telegram keeps an unconfirmed update for at most 24 hours; after that the utterance is gone. A downtime longer than that loses utterances that were never pulled. No separate bus is added to cover that gap.

2. Identity and the account. Telegram runs registration, the session, the password, and the proof that this is that Telegram user. There is no login and no account directory of our own. `telegram_user_id` and `telegram_chat_id` arrive from there. Who may write to this instance is our non-empty chat allowlist: that is chat admission, not an account subsystem.

3. The idempotency key of an inbound utterance is the chat's `message_id` ([ADR-0001](0001-self-hosted-single-tenant-bot.md)). Intake order is `update_id` order.

4. Delivery to the person and the visible dialogue. After the Bot API accepts a send, delivery to devices, retries for a phone that is off, and the chat the family re-reads stay with Telegram. We do not store the raw utterance. The outbox ([ADR-0007](0007-outbox-and-scheduler.md)) ends at the moment the send is accepted: it is the instruction to hand text to the Bot API. The single-writer queue only lines up SQLite writes.

The validity scheduler remains a second entry into the domain. A fact can appear without a new utterance in Telegram.

## Consequences

The outbox does not track whether a phone displayed the message. The attempt is finished when the Bot API accepts the send.

The operator guide says the 24-hour limit in plain language: a longer downtime does not keep not-yet-pulled utterances in our database.

The single-writer queue and the `outbox` are labeled in process diagrams so they are not read as Telegram's queue.
