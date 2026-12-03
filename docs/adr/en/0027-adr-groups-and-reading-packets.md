# ADR-0027. ADR groups, reading packets, and revision triggers

- Status: accepted
- Date: 2026-11-23

## Context

The ADR index was one sequence of twenty-six decisions. A person can scan that. An agent or a programmer given a task cannot: the useful files are a few, and the rest of `docs` pulls later slices and unrelated delivery rules into the same context.

The project documentation is the source the code, the tests, and the operator guide are written from. It goes stale when a decision changes and the narrative does not, and when the application tree changes and the project documentation does not. A calendar pass over the whole tree is not a check.

## Decision

Numbers stay one sequence. A number is not reused and is not restarted inside a group. Each ADR sits in exactly one group. Both indexes, `adr/en/README.md` and `adr/ru/README.md`, show the same groups. The groups are:

- **Household memory.** What is stored and how current state is held.
- **Dialogue.** How an utterance becomes a write or a reply.
- **Delivery.** How an instance runs and what it connects to.
- **Project documentation and execution.** How this repository is written and how code is produced from it. The group name is [ADR-0030](0030-project-documentation.md).

A new ADR is filed in one of these groups in the same change. If none fits, both indexes gain one new group in that same change. A group is not created for a single adjective of an existing group.

A reading packet is the set of files for one task. The registry is one table in [general/en/reading-packets.md](../../general/en/reading-packets.md) and [general/ru/reading-packets.md](../../general/ru/reading-packets.md): a file, and the packets that include it. One file may sit in several packets. The text is not copied into the packet. A coding packet is English. The agent or the programmer reads that packet and does not read the rest of the tree for that task. Open questions are not decisions. A coding packet does not include `general/en/open-questions.md`. If the task would touch an open question, the packet says so in one line and does not decide it.

The human reading list stays the section in `README.md`. It is not a coding packet.

There is no calendar. The project documentation is brought up to date when one of these revision triggers happens:

1. An ADR is added or its decision text changes.
2. A specification is accepted or its text changes.
3. A slice is implemented in the application tree, or that behavior changes.
4. A clash between the Russian sentence and the English sentence is noticed.
5. The published state of the main line is fixed, and that change alters a picture kept in the snapshot: C4 Context, C4 Container, deployment, or the physical schema ([ADR-0031](0031-snapshot.md)). A wording fix does not redraw the snapshot.

On a revision trigger, the files the change touches are updated, in both languages, and the registry rows for those files are updated. The rest of the tree is not reread. While the copies disagree, code follows the English sentence, as in [ADR-0026](0026-english-terms-and-coding-copy.md).

A coding packet for a later slice is added in the same change that accepts that slice's specification. Until then the packet stays closed. Slice 2 does not open because slice 1 has a packet.

## Consequences

`AGENTS.md` points at the packet for the task. The long reading list is no longer the way to start a coding task.

The operator guide and a security pass have packets now, because their source files already exist. The guide text itself is still unwritten.

The snapshot has the packet `snapshot`. That packet is read when the picture is brought up to a new fixation.

The orchestrator has the packet `orchestrator`. An executor reads the slice packet, not that one.
