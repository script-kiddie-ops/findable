# Reading packets

- Status: accepted, 2026-11-23. The decision is [ADR-0027](../../adr/en/0027-adr-groups-and-reading-packets.md).
- One registry. A row is a file and the packets that include it. The text stays in the source file.
- A coding packet is English. For that task, read every row whose packets cell names the task, and do not read the rest of the tree.
- Open questions are not decisions. They are not rows here. `slice-1` does not decide similarity thresholds, chat settings, or a vector rebuild.

There is no calendar. Bring the project documentation up to date on a revision trigger: an ADR is added or its decision text changes; a specification is accepted or its text changes; a slice is implemented or that behavior changes; a clash between the Russian sentence and the English sentence is noticed; the published state of the main line is fixed and that change alters a snapshot picture. Update the files the change touches, in both languages, and the registry rows for those files.

The human reading list is the section «Как читать людям» in [README.md](../../README.md). It is not a coding packet. The product owner instruction is on that list. It is not a row here. An agent does not execute a task from it ([ADR-0040](../../adr/en/0040-product-owner-instruction.md)). The industry-word list is on that human list too. It is not a row here, and it does not choose a glossary word ([ADR-0041](../../adr/en/0041-industry-words.md)).

`slice-1` is open for implementation. [specs/en/0001-one-locate.md](../../specs/en/0001-one-locate.md) is accepted. [specs/en/0002-assert-and-batch.md](../../specs/en/0002-assert-and-batch.md) is accepted. Its packet is `slice-2`. Its executor waits until slice 1 is done. [specs/en/0003-coverage-and-find.md](../../specs/en/0003-coverage-and-find.md) is accepted. Its packet is `slice-3`. Its executor waits until slice 2 is done. [specs/en/0004-drafts.md](../../specs/en/0004-drafts.md) is accepted. Its packet is `slice-4`. Its executor waits until slice 3 is done. [specs/en/0005-retire-restore-validity.md](../../specs/en/0005-retire-restore-validity.md) is accepted. Its packet is `slice-5`. Its executor waits until slice 4 is done. [specs/en/0006-vectors.md](../../specs/en/0006-vectors.md) is accepted. Its packet is `slice-6`. Its executor waits until slice 5 is done. [specs/en/0007-telegram.md](../../specs/en/0007-telegram.md) is accepted. Its packet is `slice-7`. Its executor waits until slice 6 is done. [specs/en/0008-routing-ai-model.md](../../specs/en/0008-routing-ai-model.md) is accepted. Its packet is `slice-8`. Its executor waits until slice 7 is done. [specs/en/0009-composition-and-runtime.md](../../specs/en/0009-composition-and-runtime.md) is accepted. Its packet is `slice-9`. Its executor waits until slice 8 is done.

`operator-guide` is for writing the installer guide. The guide text does not exist yet. It is on the later-version list in [open questions](open-questions.md). Do not start that packet during slices 1–9. `security-pass` is a revision of safe use, not a coding slice. `plan-revision` is for a revision trigger; also read the files that trigger names. `snapshot` is the picture of the complex at the last fixation. It is not a coding packet and not a requirements source. Read it when refreshing that picture. `orchestrator` is the instruction for the role that starts slice executors. An executor may be a person or an agent. It is not a coding packet. The executor of a slice reads that slice's packet.

| File | Packets |
|---|---|
| [specs/en/0001-one-locate.md](../../specs/en/0001-one-locate.md) | slice-1 |
| [specs/en/0002-assert-and-batch.md](../../specs/en/0002-assert-and-batch.md) | slice-2 |
| [specs/en/0003-coverage-and-find.md](../../specs/en/0003-coverage-and-find.md) | slice-3 |
| [specs/en/0004-drafts.md](../../specs/en/0004-drafts.md) | slice-4, slice-5 |
| [specs/en/0005-retire-restore-validity.md](../../specs/en/0005-retire-restore-validity.md) | slice-5 |
| [specs/en/0006-vectors.md](../../specs/en/0006-vectors.md) | slice-6 |
| [specs/en/0007-telegram.md](../../specs/en/0007-telegram.md) | slice-7 |
| [specs/en/0008-routing-ai-model.md](../../specs/en/0008-routing-ai-model.md) | slice-8 |
| [specs/en/0009-composition-and-runtime.md](../../specs/en/0009-composition-and-runtime.md) | slice-9 |
| [general/en/ontology.md](ontology.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-8 |
| [general/en/schema.md](schema.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-6, slice-7, slice-8, slice-9, snapshot |
| [adr/en/0021-interface-language.md](../../adr/en/0021-interface-language.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-7 |
| [adr/en/0028-one-placed-in.md](../../adr/en/0028-one-placed-in.md) | slice-1 |
| [adr/en/0016-agent-workspace.md](../../adr/en/0016-agent-workspace.md) | slice-1, slice-2, slice-3, slice-4, slice-5, slice-6, slice-7, slice-8, slice-9, orchestrator |
| [general/en/operator-guide-plan.md](operator-guide-plan.md) | operator-guide, security-pass |
| [general/en/settings.md](settings.md) | operator-guide, slice-6, slice-9 |
| [general/en/security.md](security.md) | operator-guide, security-pass |
| [adr/en/0013-process-secrets.md](../../adr/en/0013-process-secrets.md) | operator-guide, security-pass, slice-9 |
| [adr/en/0014-telegram-channel.md](../../adr/en/0014-telegram-channel.md) | operator-guide, slice-7, slice-9 |
| [adr/en/0015-runtime-and-stack.md](../../adr/en/0015-runtime-and-stack.md) | operator-guide, slice-6, slice-9 |
| [adr/en/0017-archive-encryption.md](../../adr/en/0017-archive-encryption.md) | operator-guide, security-pass |
| [adr/en/0024-settings-catalog.md](../../adr/en/0024-settings-catalog.md) | operator-guide, slice-9 |
| [adr/en/0025-routing-model-preference.md](../../adr/en/0025-routing-model-preference.md) | operator-guide, slice-8 |
| [adr/en/0011-security-baseline.md](../../adr/en/0011-security-baseline.md) | security-pass |
| [adr/en/0005-sensitivity-classes.md](../../adr/en/0005-sensitivity-classes.md) | security-pass, slice-2, slice-7 |
| [adr/en/0006-multi-command-hitl.md](../../adr/en/0006-multi-command-hitl.md) | slice-2 |
| [adr/en/0018-replies-and-router-boundary.md](../../adr/en/0018-replies-and-router-boundary.md) | security-pass, slice-5, slice-8 |
| [AGENTS.md](../../AGENTS.md) | plan-revision |
| [adr/en/0026-english-terms-and-coding-copy.md](../../adr/en/0026-english-terms-and-coding-copy.md) | plan-revision |
| [adr/en/0027-adr-groups-and-reading-packets.md](../../adr/en/0027-adr-groups-and-reading-packets.md) | plan-revision |
| [adr/en/0029-no-thesaurus.md](../../adr/en/0029-no-thesaurus.md) | plan-revision |
| [adr/en/0030-project-documentation.md](../../adr/en/0030-project-documentation.md) | plan-revision |
| [adr/en/0031-snapshot.md](../../adr/en/0031-snapshot.md) | plan-revision, snapshot |
| this file | plan-revision |
| [general/en/architecture.md](architecture.md) | snapshot |
| [general/en/stack.md](stack.md) | slice-7, slice-8, slice-9, snapshot |
| [snapshot/en/README.md](../../snapshot/en/README.md) | snapshot |
| [snapshot/en/c4-context.md](../../snapshot/en/c4-context.md) | snapshot |
| [snapshot/en/c4-container.md](../../snapshot/en/c4-container.md) | snapshot |
| [snapshot/en/deployment.md](../../snapshot/en/deployment.md) | snapshot |
| [snapshot/en/physical-schema.md](../../snapshot/en/physical-schema.md) | snapshot |
| [adr/en/0032-orchestrator.md](../../adr/en/0032-orchestrator.md) | plan-revision, orchestrator |
| [adr/en/0038-dispatcher.md](../../adr/en/0038-dispatcher.md) | plan-revision, orchestrator |
| [adr/en/0039-missing-gate-tool.md](../../adr/en/0039-missing-gate-tool.md) | plan-revision, orchestrator |
| [adr/en/0040-product-owner-instruction.md](../../adr/en/0040-product-owner-instruction.md) | plan-revision |
| [adr/en/0041-industry-words.md](../../adr/en/0041-industry-words.md) | plan-revision |
| [adr/en/0033-sequential-slice-development.md](../../adr/en/0033-sequential-slice-development.md) | plan-revision |
| [adr/en/0034-one-repository.md](../../adr/en/0034-one-repository.md) | plan-revision, slice-9 |
| [adr/en/0035-closed-lists-by-check.md](../../adr/en/0035-closed-lists-by-check.md) | plan-revision |
| [adr/en/0036-statements-select-nodes.md](../../adr/en/0036-statements-select-nodes.md) | plan-revision, slice-2, slice-3 |
| [adr/en/0037-find-expands-the-set.md](../../adr/en/0037-find-expands-the-set.md) | plan-revision, slice-3, slice-6, slice-8 |
| [adr/en/0019-word-coverage.md](../../adr/en/0019-word-coverage.md) | slice-3, slice-6, slice-8 |
| [adr/en/0002-sqlite-system-of-record.md](../../adr/en/0002-sqlite-system-of-record.md) | slice-6 |
| [adr/en/0022-similarity-thresholds-later.md](../../adr/en/0022-similarity-thresholds-later.md) | slice-6 |
| [adr/en/0020-draft-reply-thread.md](../../adr/en/0020-draft-reply-thread.md) | slice-4, slice-7 |
| [adr/en/0023-cancel-command.md](../../adr/en/0023-cancel-command.md) | slice-4, slice-8 |
| [adr/en/0003-deterministic-pipeline.md](../../adr/en/0003-deterministic-pipeline.md) | slice-8 |
| [adr/en/0007-outbox-and-scheduler.md](../../adr/en/0007-outbox-and-scheduler.md) | slice-5, slice-7 |
| [adr/en/0042-outbox-retry-limit.md](../../adr/en/0042-outbox-retry-limit.md) | plan-revision, slice-7, slice-9 |
| [adr/en/0043-gates-that-join-later.md](../../adr/en/0043-gates-that-join-later.md) | slice-6, slice-7, slice-8, slice-9 |
| [general/en/orchestrator.md](orchestrator.md) | orchestrator |
| [specs/en/README.md](../../specs/en/README.md) | orchestrator |
