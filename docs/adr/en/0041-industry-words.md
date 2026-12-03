# ADR-0041. Industry words for a person

- Status: accepted
- Date: 2026-12-01

## Context

[ADR-0029](0029-no-thesaurus.md) says the glossary chooses the word, the ontology states the stored meaning, and a third vocabulary is not added between them. A person reading the corpus still meets industry words that are easy to take for a glossary term. One of those words, semantic search, is easy to take for the vector arm. The documents use that arm for something else.

[ADR-0040](0040-product-owner-instruction.md) already keeps one instruction on the human reading list and out of the reading-packet registry.

## Decision

The industry-word list is [general/en/industry-words.md](../../general/en/industry-words.md) and [general/ru/industry-words.md](../../general/ru/industry-words.md). A person reads it. An agent does not execute a task from it. It is not a reading packet and not a row in the reading-packet registry. The human reading list names it.

The list holds an industry word only where that word is easy to take for a term the glossary already has. It does not translate the glossary. It does not choose the word. Where the list and a glossary row disagree, the glossary row wins.

The bot does not keep this list. The operator guide does not gain a chapter from it. The schema does not gain a table from it. Query synonyms stay query text for one `find`.

## Consequences

[ADR-0029](0029-no-thesaurus.md) still forbids a thesaurus in the project documentation and in the bot. The sentence that a third vocabulary is not added later is narrowed to this list, and only in the way this decision states.

The glossary and the ontology name this list and still say it does not choose the word.
