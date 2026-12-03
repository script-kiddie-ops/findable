# ADR-0023. The `cancel` command and short cancel words

- Status: accepted
- Date: 2026-11-23

## Context

The closed command list that the routing AI model returns against its schema has no cancel. An open question can be dropped only if the AI model folds that into some other command, or if code recognizes a word itself. The cancel words exist for the second case: a reply that is only such a word should not be sent to the AI model.

The "question dropped" reply is already in [ADR-0021](0021-interface-language.md).

## Decision

The Pydantic command enum returned by the routing AI model includes `cancel`. Beside it remain `locate`, `retire`, `restore`, `assert`, and `find`. There is no `attach` ([ADR-0028](0028-one-placed-in.md)). `expire` is not in that schema: the scheduler writes it.

`cancel` writes no household event. It does not roll back events already written. The draft tail is forgotten, and the draft status becomes `cancelled`. The chat receives the "Question dropped" catalog row, as a reply to the person's message.

Code recognizes a short list without the AI model. The message is a reply to a still-open question, and the whole text, after trimming edge whitespace and punctuation and after Unicode casefold, equals one of:

- `отмена`, `забудь`, `проехали`;
- `cancel`, `forget it`, `never mind`.

The list does not follow `interface_language`: both languages are recognized always. A match inside a longer utterance is not a cancel; that utterance goes to the AI model. The list can be extended later.

When the model returns `cancel` on a reply to an open question, the outcome is the same, even if the text has none of the listed words. Other commands in that same list are not executed: cancel drops the tail.

A `cancel` that is not a reply to an open question drops nothing. The answer is the "Nothing to cancel" catalog row. Other commands in the same utterance, when present, still run.

The system text for the AI model also says: dropping an open question is the command `cancel`, not a new fact.

## Consequences

The sentence in [ADR-0020](0020-draft-reply-thread.md) that cancel words are not named is superseded by this list. [ADR-0021](0021-interface-language.md) gains a "Nothing to cancel" row.
