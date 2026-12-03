# ADR-0005. Ordinary, personal, secret

- Status: accepted
- Date: 2026-11-22

## Context

The same database is an easy place to start keeping passwords, document numbers, sums, precise addresses, and relatives' names. The SQLite file is copied locally and may leave for S3. A person's confirmation does not turn that file into a secret manager.

Place names such as "house in Minsk" or "dacha" are the product itself. They cannot be declared forbidden addresses.

## Decision

Three classes.

- Ordinary is written immediately.
- Personal (relatives' names, birthdays, a precise postal address) is written after an explicit confirmation and stores the class.
- Secret (passwords, document and card numbers, payment data, account balances) is not written. The command is removed before the draft, the log, application logs, and the vector index. The reply names the kind of secret and does not repeat the value. A node with no remaining storable command is not created.

A household toponym is an ordinary place name. A postal address is a personal statement about a place already named.

Parsing and indexing see only accepted text. The raw utterance is not placed in a projection.

## Consequences

Refusing to store a secret does not stop a remote routing AI model from seeing the request text when configuration points at an external provider. A local AI model does not cross that boundary. Configuration still allows both.

Operational logs that keep the prompt body contradict this ADR for messages that contain a secret command. Either those logs do not exist, or they are redacted before they are written.

The class on a card later lets an export and a future agent skip personal data. This decision does not introduce a separate secret store.
