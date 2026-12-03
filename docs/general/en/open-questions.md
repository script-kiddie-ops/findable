# Open questions

Items we agreed to discuss and have not discussed. While an item is on this list, it is not a decision, and other documents must not treat it as one. The section "To think about" is the same rule for later functionality that has not been chosen. The section "Later version, preliminary" is a reminder for that planning. It is not a decision, not a slice, and not a reading packet.

## Not decided yet

1. **How to change settings from the chat.** A person may want to change similarity thresholds and other numbers that already live in configuration without editing a file. A free command such as "set the similarity threshold to 0.75" is on the table. Beside it, the product owner's lean: bot menu buttons with a few ready choices, not an arbitrary number in an utterance. The mechanism is not chosen. The settings catalog marks a hot change as not decided yet and does not choose the mechanism. The thresholds themselves are still agreed later ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)).

2. **Replacing the embedding AI model.** The name is the non-secret field `embedding_ai_model`, and `fastembed` inside the process computes the vectors ([ADR-0002](../../adr/en/0002-sqlite-system-of-record.md), [settings catalog](settings.md)). The dimension is baked into the vector tables when slice 6 creates them. The schema does not decide a rebuild. The architecture calls a name change a recomputation of the vectors. What happens to the projection is not decided: which tables are recomputed, whether nodes, edges, and statements stay, what search answers while vectors are stale or empty, and what happens when the new AI model has a different dimension. Whether this is only a file edit and a restart, or something else as well, is also not decided.

Already taken off it: process secrets — [ADR-0013](../../adr/en/0013-process-secrets.md), the agent workspace — [ADR-0016](../../adr/en/0016-agent-workspace.md), encryption of copies and SSE-C — [ADR-0017](../../adr/en/0017-archive-encryption.md).

## To think about

Not a decision. Nothing here moves into a slice or into the schema until an ADR exists.

1. **A wider search over a graph.** The place graph already exists: `placed-in` and `closure`. A scenario of several steps across places and things would read that projection. A recursive query at search time is not needed for it: closure is built at write time. A graph of statements does not fall out the same way. A statement value is text, not a node, and recursion over `statements` does not create the other end of an edge. [ADR-0036](../../adr/en/0036-statements-select-nodes.md) names what a statement already adds to search and does not take this walk. If a walk over facts is wanted, the end of the edge has to be a node, and that is a separate ADR. Until then there is no walk over facts. A `find` set is the union in [ADR-0037](../../adr/en/0037-find-expands-the-set.md); ancestors still narrow it through `closure`.

2. **Search by a statement predicate.** `find` collects nodes and answers with a place path. A question about a property ("how much do they weigh", "which have a rubber handle") names a predicate. The missing reply would show that predicate's value for each node in the set, or a dash, and would treat predicates of the same meaning ("weight" and "mass") as one. That is not a graph walk: the value stays text, and the object does not become a node. The way is not chosen. Query synonyms in ADR-0037 name the sought object, not the predicate.

## Later version, preliminary

Not a decision. Written 2026-12-02 so the next planning pass can find it. Nothing here enters a slice until an ADR accepts it. Slices 1–9 do not close these items. The two items under "Not decided yet" stay there; this list does not choose them.

1. **Schema migration.** The first delivery is one SQL script and does not upgrade a file created by an earlier script ([ADR-0015](../../adr/en/0015-runtime-and-stack.md), [ontology](ontology.md)). Alembic stays out until the schema changes between deliveries. A later change to a `CHECK` cannot use `ALTER TABLE` in place: SQLite requires a new table, a copy of the rows, and, for `events`, the append-only triggers off for that copy and back on afterwards. The procedure is not chosen.
2. **Similarity thresholds and the vector arm.** Numbers stay unset ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)). After slices 1–9, accepted text has vectors, and RRF with `:rrf_k` 60 only orders the set that word coverage and query synonyms already chose. The arm that adds a near node stays off. A phrase whose words hit nothing, and that might still be the same card, stays `not_in_slice` on a write and "there is no such thing" on `find`, unless a query synonym already hit. Query synonyms themselves are in this version and are not this item. The numbers are agreed later against a fictitious database of events and nodes.
3. **Rename a node.** `canonical_name` and `kind` are set on `node_introduced`.
4. **Merge two nodes.**
5. **Erase a personal fact** from the log and from an archive of the log. The log is append-only.
6. **A `find` reply whose content is a statement value.** This version answers with a place path. The predicate question in "To think about" is the same gap, still without a chosen way.
7. **A walk over facts.** "To think about" already says the other end of the edge would have to be a node. That ADR does not exist.
8. **The installer guide.** The chapter list is [operator guide contents](operator-guide-plan.md). The text for the person who installs the bot and turns it on in a chat is not written in slices 1–9. Slice 9 builds the container and does not write that text.
9. **Telegram serverless.** Research what Telegram announced as a free cloud for bots and mini-apps, and whether this self-hosted instance can use it. The announcement is not a decision. This version keeps long polling and does not take an inbound public address ([ADR-0014](../../adr/en/0014-telegram-channel.md)).
