# ADR-0006. Several commands per utterance, and a human in the loop

- Status: accepted, partially superseded by [ADR-0020](0020-draft-reply-thread.md)
- Date: 2026-11-22

## Context

An ordinary sentence often places two things at once. Keeping only the first action would train people to speak in forms, against the point of natural language.

The same sentence can be incomplete: two crowbars, a box with contents, a new place, personal data. Guessing a write costs more than asking.

The question draft has to survive a container restart and must not carry a secret from a neighboring part of the sentence.

## Decision

The router returns a command list. The length cap is a parameter around five; the number is set at implementation.

One thing's path, with ancestors, is one command. Different things are different commands.

After secret commands are removed, unambiguous independent commands run one by one and become events immediately. The first fork stops the list. The tail is a draft in SQLite. A command with dependents (children of a retiring node) is written only as a whole, together with the decision for them.

The paragraph "one open draft per actor, and a new utterance is not executed while it is open" is withdrawn. [ADR-0020](0020-draft-reply-thread.md) holds instead. A secret in a new utterance is still refused under [ADR-0005](0005-sensitivity-classes.md).

Forks that stop a write: several node candidates, medium recognition confidence, a wholly new ancestor chain, a clash with an already known place, personal class, retire or restore without a decision on children and parent. A new leaf under parents that already exist is written without a question, and the reply says so.

Recognition rules and examples are in the [ontology](../../general/en/ontology.md).

## Consequences

A partly completed utterance is a normal outcome. The reply lists what was recorded and which question is open.

There is no single transaction for the whole utterance: a question may sit for minutes, while accepted commands are already in the log.

The words that cancel a draft, and numeric similarity thresholds, are outside this ADR.

What a new utterance does while a draft is open is [ADR-0020](0020-draft-reply-thread.md): only a reply to the open question continues it, a self-contained utterance does not close it, and the deadline expires it with no chat message. Events already written are not rolled back.
