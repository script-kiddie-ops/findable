# ADR-0036. A statement selects a node and does not walk

- Status: accepted
- Date: 2026-11-30

## Context

A place is already a path: `placed-in` and `closure`. An `assert` stores something else, a fact that needs no shelf. The fields are a subject node, a predicate, and a value. The value is text, not a node. There is no RDF store. The examples are a manufacturer on a crowbar and a birthday on a person ([ontology](../../general/en/ontology.md)).

Search already uses that text. A word in the predicate or the value covers the subject ([ADR-0019](0019-word-coverage.md)). "Where is the red Milwaukee crowbar" keeps the crowbar whose statement value is Milwaukee and answers with that crowbar's place path. The other red crowbar drops out. A `which_node` question shows the statement values the candidates do not share.

The open question of a walk from a fact's object to other facts is still open. Slice 2 is the first specification of an ordinary `assert`. That specification needs a boundary before it is written.

## Decision

An `assert` keeps a text value. The object does not become a node. Slice 2 does not add that walk, and it does not add a reply whose answer is the value.

What a statement already adds, beyond storing another place, is selection and distinction:

- A word in the predicate or the value covers the subject. `find` still answers with that subject's place path, when the subject has one. The fact is how the node was chosen. "Milwaukee" finds the crowbar; the reply is the cellar and the dacha, not the sentence "manufacturer Milwaukee".
- When several nodes share the covered words, the statement values they do not share are part of the `which_node` question. The fact tells the candidates apart.
- A subject with no edge is still a node. The birthday person has no shelf. A hit on that node is not a place path.

What a statement does not answer:

- The value is not read back as the reply. There is no "what is the manufacturer" and no "when is the birthday" in the reply catalog of this decision.
- The value is not a node, so there is no step from Milwaukee to other things with that value, and Milwaukee is not something that can be placed.
- A predicate is the words the person said. There is no fixed list of predicates, no date arithmetic, and no join from one fact to the next.

A later specification may answer with a stored value. That read does not require the object to be a node. A walk from the object does. The walk stays in [open questions](../../general/en/open-questions.md) until its own ADR.

Russian prose says «утверждение» and inflects it. `assert`, `find`, and `which_node` stay as written.

## Consequences

Slice 2 follows the ontology for an ordinary `assert`: subject, predicate, and text value. It does not introduce an object node and does not change the `find` reply into a fact.

The wider graph in open questions stays unchosen. That note points here.

A write's set is still [ADR-0019](0019-word-coverage.md). Who `find` adds beyond the spoken words is [ADR-0037](0037-find-expands-the-set.md). This decision does not move a threshold or add a template.
