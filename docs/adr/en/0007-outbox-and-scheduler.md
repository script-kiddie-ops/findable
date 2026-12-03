# ADR-0007. Outbox and a validity scheduler

- Status: accepted
- Date: 2026-11-22

## Context

A fact can have a validity time: a badge on the nightstand until Sunday, a note until a date. Something has to notice the expiry and write in the chat even when nobody is writing to the bot.

Telegram should be one entry, not the only way something happens in the domain. A separate message bus for one family file is excess, and it demonstrates the product rather than the practice.

## Decision

`valid_until` sits on the event that introduces the fact. A scheduler in the same application finds expired facts and runs the system command `expire` through the same log: node retirement, or `statement_expired`. The actor of these events is the system.

The instruction to notify the chat is written to a SQLite outbox in the same transaction as the event (transactional outbox). Delivery to Telegram is an adapter of that queue. The same adapter carries notifications born from ordinary commands, when those appear.

Where an expiry is sent: the chat where the fact was recorded.

A separate broker, Kafka, and the like are not in Compose. A later consumer reads the same queue or the log.

## Consequences

The bot has time-driven behavior, and it uses domain commands rather than a reminder that bypasses the database.

An undelivered notification survives a restart with the database file. The inbound queue is Telegram's: the boundary between the two queues is [ADR-0014](0014-telegram-channel.md).

A secret never reaches the queue: [ADR-0005](0005-sensitivity-classes.md) forbids storing one with a validity time.

How often the scheduler polls is an implementation parameter. How many times a failed send is tried, and how long it waits, is [ADR-0042](0042-outbox-retry-limit.md).
