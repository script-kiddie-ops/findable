# Specifications for executors

Coding specifications live here. Slice 1 is accepted: [0001](0001-one-locate.md). The files for that task are the `slice-1` reading packet in [general/en/reading-packets.md](../../general/en/reading-packets.md). Slice 2 is accepted: [0002](0002-assert-and-batch.md). Its packet is `slice-2`. Its executor waits until slice 1 is done. Later slices stay closed until their specification is accepted. Slice 3 is accepted: [0003](0003-coverage-and-find.md). Its packet is `slice-3`. Its executor waits until slice 2 is done. Slice 4 is accepted: [0004](0004-drafts.md). Its packet is `slice-4`. Its executor waits until slice 3 is done. Slice 5 is accepted: [0005](0005-retire-restore-validity.md). Its packet is `slice-5`. Its executor waits until slice 4 is done. Slice 6 is accepted: [0006](0006-vectors.md). Its packet is `slice-6`. Its executor waits until slice 5 is done. Slice 7 is accepted: [0007](0007-telegram.md). Its packet is `slice-7`. Its executor waits until slice 6 is done. Slice 8 is accepted: [0008](0008-routing-ai-model.md). Its packet is `slice-8`. Its executor waits until slice 7 is done. Slice 9 is accepted: [0009](0009-composition-and-runtime.md). Its packet is `slice-9`. Its executor waits until slice 8 is done. After slice 8 the container is not assembled.

For tables and columns this slice does not name under `Database shape in this slice`, the specification wins over the full picture in the schema. The executor does not create a later slice's tables so that the file matches the schema early.

A specification is written after the architecture and the stack for that slice are accepted. Before that it invents behavior the ADRs do not contain. Writing one early, so it is not forgotten, forgets the boundary instead, and an agent starts coding from a draft.

What must not be forgotten without a specification lives elsewhere:

- the guide for the person who installs the bot — [operator guide contents](../../general/en/operator-guide-plan.md);
- decisions — in `adr/`;
- what is still open — in [open questions](../../general/en/open-questions.md).

When a specification is written, it exists in both languages, identifiers are English, and it states behavior, inputs and outputs, what is forbidden, how to check, and which safety plane to run. It does not silently close an open question.

The agent workspace, the MCP list, and the checks required after a change are not a coding specification. They are accepted in [ADR-0016](../../adr/en/0016-agent-workspace.md). A specification for a slice may be written now. It does not name a different scanner and does not change [ADR-0017](../../adr/en/0017-archive-encryption.md).

The orchestrator starts the executor after the specification is accepted ([ADR-0032](../../adr/en/0032-orchestrator.md)). An executor may be a person or an agent. The executor model and the scanner brands are not repeated in the slice specification. The specification names the cases to check and points at the ADR-0016 plane.

## Slice order

One at a time. The next does not start until the previous is accepted. This list does not fill the application tree `app/`. Open questions — changing settings from the chat, and rebuilding vectors when the embedding AI model changes — are outside these slices. Similarity thresholds are not set as numbers ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)).

1. **One `locate`.** Accepted in [0001](0001-one-locate.md). A temporary SQLite file and one writer. The command arrives as a structure, not from Telegram and not from the AI model. Parents are already in the database and unambiguous: a new leaf, `node_introduced` and `edge_set`, projections of the node, the edge, the closure, and the canonical alias. The reply comes from the [ADR-0021](../../adr/en/0021-interface-language.md) catalog for `ru` and `en`. The same parent and relation write no event.
2. **The other unambiguous writes.** Accepted in [0002](0002-assert-and-batch.md). An ordinary `assert`. Several independent commands in one correlation. The same message does not create a second batch. A secret is removed before any database row, and the reply does not contain the value. There is no `attach` ([ADR-0028](../../adr/en/0028-one-placed-in.md)). `command_cap` is 5. The executor waits until slice 1 is done.
3. **Word coverage and `find`.** Accepted in [0003](0003-coverage-and-find.md). The executor waits until slice 2 is done. Full text over names and statements. `find` lists paths of the union in [ADR-0037](../../adr/en/0037-find-expands-the-set.md) and does not open a draft. Query synonyms expand that union without a threshold. `synonym_cap` is 4. An unknown word on the spoken phrase yields the similar set and the caveat. The vector arm does not guess a threshold in this slice: it adds no node until the numbers are agreed.
4. **Drafts.** Accepted in [0004](0004-drafts.md). The executor waits until slice 3 is done. The forks `which_node`, `confirm_chain`, `parent_conflict`, `confirm_personal`, `retire_children`, `restore_parent`. Tests supply message ids. Continuation is only a reply to the open question. Short cancel words and the `cancel` command ([ADR-0023](../../adr/en/0023-cancel-command.md)). `draft_ttl` expires the draft with no chat message. Applying `retire` and `restore` stays slice 5.
5. **Retire, restore, validity.** Accepted in [0005](0005-retire-restore-validity.md). The executor waits until slice 4 is done. Children on `retire`, a parent on `restore`, `expire` from the scheduler, the household time zone, expiry replies.
6. **Vectors.** Accepted in [0006](0006-vectors.md). The executor waits until slice 5 is done. `fastembed`, `schema_meta`, E5 prefixes, order of an already chosen set by RRF with the starting `:rrf_k` of 60. This slice does not describe a rebuild when the embedding AI model changes.
7. **Telegram.** Accepted in [0007](0007-telegram.md). The executor waits until slice 6 is done. Long polling, a non-empty chat list, idempotency, the `outbox` until the Bot API accepts, a reply to the person's message, the note on a question, a late thread, interface language.
8. **The routing AI model.** Accepted in [0008](0008-routing-ai-model.md). The executor waits until slice 7 is done. English system text, the utterance as spoken, the schema including `cancel`, a Pydantic check, one retry on broken JSON. The test talks to a stand-in server, not to a live AI model.

9. **Composition and runtime.** Accepted in [0009](0009-composition-and-runtime.md). The executor waits until slice 8 is done. `main`, the three tasks, `/run/secrets`, the writer queue, `health`, `Dockerfile`, and `docker-compose.yml`. Slices 1–8 keep their ban on the loop, the settings file, and a socket.

Outside the slices, after slice 9 is accepted: snapshots and restore from [ADR-0015](../../adr/en/0015-runtime-and-stack.md). The installer guide is on the later-version list in [open questions](../../general/en/open-questions.md), not the next task after slice 9. The command-list cap is the setting `command_cap`. Slice 2 names it as 5 ([0002](0002-assert-and-batch.md), [ADR-0006](../../adr/en/0006-multi-command-hitl.md)).
