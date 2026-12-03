# ADR-0029. No thesaurus

- Status: accepted, partially superseded by [ADR-0041](0041-industry-words.md)
- Date: 2026-11-24

## Context

The glossary lists the words the project documentation writes. The ontology states what household memory stores: nodes, one parent, statements, the log. A thesaurus, in the usual sense, sits between a word list and a formal model: a preferred term, a synonym, a broader term, a narrower term.

Nothing in Findable is indexed by such a shared subject list. The project documentation's wording is the glossary. The household's things are nodes the household names.

## Decision

There is no thesaurus in the project documentation, and the bot does not keep one for the household.

The glossary and the ontology are the two documents for this. The glossary chooses the word. The ontology states the stored meaning. A third vocabulary is not added between them. [ADR-0041](0041-industry-words.md) names a human list of industry words that are easy to take for a glossary term. That list does not choose the word, and the bot does not keep it.

A synonym of one node stays an alias of that node. Word coverage and the later similarity thresholds do not become a thesaurus.

## Consequences

The glossary and the ontology each name this decision. The operator guide does not gain a thesaurus chapter and does not ask the household to maintain one. The schema has no thesaurus table. Query synonyms on `find` are not stored and are not this list ([ADR-0037](0037-find-expands-the-set.md)).
