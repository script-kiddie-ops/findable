# ADR-0012. The logical schema fits the ontology

- Status: accepted
- Date: 2026-11-22

## Context

The ontology dictionary is accepted. The next step was tables, with no new agreements along the way. Identifiers that will land in SQLite must be English, or agents and code drift from the canonical names.

## Decision

The logical schema in [general/en/schema.md](../../general/en/schema.md) and [general/ru/schema.md](../../general/ru/schema.md) is accepted. The English text is the working copy.

`events` is append-only. Current nodes, edges, closure, aliases, and statements are projections of the same transaction. Inbound utterance text is not stored. The class `secret` is absent from column checks.

Full text is FTS5 with the `trigram` tokenizer. Vectors are `sqlite-vec`, with the dimension in `schema_meta` matching the chosen embedding AI model.

If a table is tight against a rule, change the ontology first, then both schema copies, and this ADR only if the choice "log plus synchronous projections" itself changes.

## Consequences

The SQLite implementation follows the schema, not a spoken retelling. The schema does not set similarity thresholds, `:rrf_k`, the command cap, or reply wording.

The scheduler does not cascade `expire` onto a node that has active children: that is the existing retire rule, expressed as a draft transaction, not a new behavior.

A closed list stays a `CHECK` on the working column. The same identifiers are one closed type in the application ([ADR-0035](0035-closed-lists-by-check.md)).
