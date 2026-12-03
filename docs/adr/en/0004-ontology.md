# ADR-0004. Nodes, two relations, statements, event log

- Status: superseded by [ADR-0028](0028-one-placed-in.md)
- Date: 2026-11-22

## Context

Places in a household vary in depth: several houses and dachas, outbuildings, rooms, cabinets, shelves, boxes, compartments. Some things are composite: a disk in a system chassis. Files and facts with no shelf, such as birthdays, may land in the same memory. A fixed ladder of levels and a single "place path" string do not fit.

A trace is required: who placed, who moved, who threw out, and a way to bring a retired thing back into the conversation. Restore must not become a separate undo subsystem.

The dictionary after the utterance walk is the [ontology](../../general/en/ontology.md). This ADR records the model choice and does not retell every example.

## Decision

Household memory is nodes with a kind label (`place`, `thing`, `digital`, `person`). An active node has at most one parent. The sentence that the relation is either `placed-in` or `part-of`, and that a part inherits its address by a separate rule, is withdrawn. [ADR-0028](0028-one-placed-in.md) leaves only `placed-in`.

A statement about a node (subject, predicate, value) is stored with no place. A paper carrier, when wanted, is introduced as an ordinary thing and is not sewn to the statement.

A write is an event in an append-only log. A command from an utterance becomes events only after it is accepted. Current "where", "what is inside", and "what retired" are projections updated in the same transaction. A retired node's last edge stays as the last known place.

`restore` is an ordinary command on the same log: the node is active again and receives a parent.

## Consequences

Renaming the middle of a path does not rewrite children: the parent is an edge, not a path string.

"Everything inside the house" is served by a closure table derived from the edges.

Retiring a node that has children does not cascade silently: the command waits for a decision on each child and is written as one piece.

A new domain agreement is edited in the ontology first. [ADR-0028](0028-one-placed-in.md) superseded this ADR when the second relation was dropped. Nodes, statements, and the log are carried forward there.

Which nodes a multi-word phrase covers, and the `alias_added` event for a newly heard form, are [ADR-0019](0019-word-coverage.md).
