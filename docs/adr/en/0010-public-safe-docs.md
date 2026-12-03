# ADR-0010. One public-safe tree

- Status: accepted, partially superseded by [ADR-0034](0034-one-repository.md)
- Date: 2026-11-22

## Context

The project documentation is likely to land on a public GitHub: to resume after a break, and to show the work outside. Design chats pick up household detail and sometimes keys. A scrubbed second copy of the documents drifts from the working one.

## Decision

Tracked files are written as if the repository were already public. They contain no real keys, passwords, tokens, precise addresses, or a real household inventory. Examples are fictitious. A secret in an example is written `<secret-value>`.

There is no second, scrubbed copy of the documentation.

Raw conversations with people and agents stay unpublished. The path in this paragraph is withdrawn by [ADR-0034](0034-one-repository.md): the whole directory `docs/conversations/` is untracked, and the scheme is that decision. A requirement leaves a conversation only by becoming a document or an ADR.

## Consequences

A secret that lands in a tracked file is removed from repository history as its own act, not by a later edit on top.

A clone does not restore local transcripts. `docs/` and `adr/` are enough to resume the work.
