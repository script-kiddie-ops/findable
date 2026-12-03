# ADR-0028. One parent relation

- Status: accepted
- Date: 2026-11-24

## Context

[ADR-0004](0004-ontology.md) gave an active node one parent and two relation types. `placed-in` meant the node rests in a place. `part-of` meant it is a part of a whole, and `attach` wrote that edge. The dictionary said a part inherits its address from the whole.

A parent's `locate` rewrites that parent's edge only. Any child's path changes because `closure` rebuilds the subtree from parent edges. The relation column is not read for that rebuild. A crowbar `placed-in` a box follows the box the same way a disk `part-of` a chassis follows the chassis. Taking the disk out onto a shelf is already `locate`. Retire asks about each child either way.

The extra type stored a label, selected a second reply line, and forced the routing AI model to choose a command. It did not change where the node is.

## Decision

[ADR-0004](0004-ontology.md) is superseded. This ADR carries forward what still holds there: nodes with a kind label (`place`, `thing`, `digital`, `person`); at most one current parent; a statement stored with no place; an append-only event log; write-time projections of where, inside, and retired; a retired node's last edge kept as the last known place; `restore` as an ordinary command on that log. Retiring a node with children still waits for a decision on each child. "Everything inside" is still the closure. A new domain agreement is still edited in the ontology first.

The two relations are not carried forward. The only parent relation is `placed-in`. It covers both "is located in" and "is part of". A disk in a chassis and a crowbar in a box are the same kind of edge. There is no `part-of` relation and no `attach` command. `locate` sets `placed-in` and clears the previous parent. There is no separate "take out" command.

The person who installs the bot is told this in the operator guide: one relation is enough for both meanings, and the reply says the node is in its parent. The guide text does not exist yet. The chapter is required in [the operator guide contents](../../general/en/operator-guide-plan.md).

## Consequences

The reply catalog no longer has a "part of" line. Placement uses "Recorded a place" in [ADR-0021](0021-interface-language.md).

The routing AI model schema no longer includes `attach`, as [ADR-0023](0023-cancel-command.md) lists the enum. Slice 2 does not specify `attach`. A caller that still sends `attach` or `part-of` is rejected. It is not left for a later slice.

[ADR-0019](0019-word-coverage.md) keeps nodes and the log. It does not keep two relations.
