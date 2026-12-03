# Findable — project documentation

Decision record. Application code lives in `app/` at the repository root and is empty until a specification is accepted ([ADR-0034](adr/en/0034-one-repository.md)). The repository is written as if it were already public: no keys, passwords, live addresses, or a real household inventory. Examples are fictitious.

An agent's conversation with the product owner is in Russian. Agents and programmers code from the English copy; it is the precise one. The Russian copy is secondary. A glossary term marked `en` is written in English inside Russian prose ([ADR-0026](adr/en/0026-english-terms-and-coding-copy.md)). A clash of behavior is fixed in both languages; while the copies disagree, code follows the English sentence.

## How people read

1. [Snapshot](snapshot/en/README.md) — the complex at the last fixation. Stubs for now, [ADR-0031](adr/en/0031-snapshot.md)
2. [Context](general/ru/context.md) (Russian) or [context](general/en/context.md)
3. [Architecture](general/en/architecture.md)
4. [Ontology](general/en/ontology.md)
5. [Schema](general/en/schema.md)
6. [Safe use](general/en/security.md)
7. [ADRs](adr/en/README.md)
8. [Glossary](general/en/glossary.md)
9. [Industry words](general/en/industry-words.md) — where an industry word is easy to take for a glossary term. The glossary chooses the word. An agent does not execute a task from this list, [ADR-0041](adr/en/0041-industry-words.md)
10. [Open questions](general/en/open-questions.md) — not decisions
11. [Operator guide contents](general/en/operator-guide-plan.md) — chapters the installer guide must contain
12. [Stack](general/en/stack.md) — accepted process and libraries, [ADR-0015](adr/en/0015-runtime-and-stack.md)
13. [Settings](general/en/settings.md) — identifiers, secret file names, and initial values, [ADR-0024](adr/en/0024-settings-catalog.md)
14. [Product owner instruction](general/en/product-owner.md) — that person reads it. An agent does not execute a task from it, [ADR-0040](adr/en/0040-product-owner-instruction.md)

Agents start at [AGENTS.md](AGENTS.md) and the English [reading packet](general/en/reading-packets.md) for the task. The ADR index is grouped; numbers stay one sequence ([ADR-0027](adr/en/0027-adr-groups-and-reading-packets.md)).

## Where things are

| Path | In git | What |
|---|---|---|
| `general/ru/`, `general/en/` | yes | Both languages |
| `adr/ru/`, `adr/en/` | yes | One decision per number, both languages |
| `conversations/` | no | Transcripts, the whole directory, including the local scheme. The public scheme is [ADR-0034](adr/en/0034-one-repository.md) |
| `AGENTS.md` | yes | How an agent reads the project documentation |
| `specs/ru/`, `specs/en/` | yes | Coding specifications. Slices 1 through 8 are accepted |
| `snapshot/ru/`, `snapshot/en/` | yes | Snapshot of the complex at the last fixation. Stubs for now, [ADR-0031](adr/en/0031-snapshot.md) |

"AI model" means a neural network. "Routing AI model" parses an utterance. "Embedding AI model" computes vectors. Bare "model" is reserved for a data model or a document.

## Where we are

2026-12-02. The ontology is accepted and laid out as tables. Process secrets reach the container as `/run/secrets` files ([ADR-0013](adr/en/0013-process-secrets.md)). Telegram carries the inbound queue, identity, delivery, and the visible dialogue ([ADR-0014](adr/en/0014-telegram-channel.md)). The process, the libraries, the copy rhythm, and the restore order are accepted ([ADR-0015](adr/en/0015-runtime-and-stack.md)). The secrets chapter and the Telegram queue limit are already listed in the [operator guide contents](general/en/operator-guide-plan.md); the guide text does not exist yet.

The agent workspace is accepted ([ADR-0016](adr/en/0016-agent-workspace.md)): the local command is `ruff`, `mypy`, `pytest`, `bandit`, `gitleaks`, local Semgrep, and Snyk. OWASP ZAP is not in that set. The application does not encrypt copies on disk. S3 SSE-C is off and is turned on by the person when the provider accepts a customer key ([ADR-0017](adr/en/0017-archive-encryption.md)). Code writes the chat reply, and the routing AI model answers only to a schema ([ADR-0018](adr/en/0018-replies-and-router-boundary.md)). Word coverage decides which nodes are in the answer ([ADR-0019](adr/en/0019-word-coverage.md)). A draft continues only by a reply to its question and lives for `draft_ttl`, starting at 24 hours ([ADR-0020](adr/en/0020-draft-reply-thread.md)). The interface language, `ru` or `en`, changes only reply templates ([ADR-0021](adr/en/0021-interface-language.md)). Similarity thresholds are agreed during development against a database of events and nodes ([ADR-0022](adr/en/0022-similarity-thresholds-later.md)). The command `cancel` is in the AI model schema; code recognizes short cancel words itself ([ADR-0023](adr/en/0023-cancel-command.md)). Settings identifiers and secret file names are collected in the [catalog](general/en/settings.md) ([ADR-0024](adr/en/0024-settings-catalog.md)). A preferred routing AI model has Structured Outputs, reasoning that can be turned off, and an accepted temperature; that is a recommendation, not a condition of startup ([ADR-0025](adr/en/0025-routing-model-preference.md)). The first specification, one `locate`, is accepted in [specs/en/0001-one-locate.md](specs/en/0001-one-locate.md).

The ADR index is split into four groups. An agent on a task reads the reading packet, not the whole tree ([ADR-0027](adr/en/0027-adr-groups-and-reading-packets.md)). There is no thesaurus in the project documentation or in the bot: the glossary and the ontology are enough ([ADR-0029](adr/en/0029-no-thesaurus.md)). The industry-word list for a person does not choose the word ([ADR-0041](adr/en/0041-industry-words.md)). These documents are called the project documentation ([ADR-0030](adr/en/0030-project-documentation.md)). The snapshot of the complex is in `snapshot/` and is stubs for now ([ADR-0031](adr/en/0031-snapshot.md)). The orchestrator starts executors after a specification is accepted and does not itself accept an ADR. An executor may be a person or an agent. The orchestrator is the dispatcher ([ADR-0032](adr/en/0032-orchestrator.md), [ADR-0038](adr/en/0038-dispatcher.md)). When a gate tool cannot be run, the orchestrator stops and asks the product owner ([ADR-0039](adr/en/0039-missing-gate-tool.md)). The product owner reads that role's instruction; an agent does not execute a task from it ([ADR-0040](adr/en/0040-product-owner-instruction.md)). The slice cycle and its gates are [ADR-0033](adr/en/0033-sequential-slice-development.md). One public repository holds the project documentation in `docs/` and the application tree in `app/`; `docs/conversations/` is not published ([ADR-0034](adr/en/0034-one-repository.md)). A closed list is a CHECK on the working column, and the same identifiers are one closed type in the application ([ADR-0035](adr/en/0035-closed-lists-by-check.md)). A statement selects a node and does not walk to other facts ([ADR-0036](adr/en/0036-statements-select-nodes.md)). `find` unions query synonyms and, once a threshold exists, near nodes; a write stays on the spoken words ([ADR-0037](adr/en/0037-find-expands-the-set.md)). There is no calendar pass: the project documentation is updated on a revision trigger.

The next substantive step is the slice 1 executor, started by the orchestrator from the accepted [first specification](specs/en/0001-one-locate.md). [Slice 2](specs/en/0002-assert-and-batch.md) is accepted; its executor waits until slice 1 is done. [Slice 3](specs/en/0003-coverage-and-find.md) is accepted; its executor waits until slice 2 is done. [Slice 4](specs/en/0004-drafts.md) is accepted; its executor waits until slice 3 is done. [Slice 5](specs/en/0005-retire-restore-validity.md) is accepted; its executor waits until slice 4 is done. [Slice 6](specs/en/0006-vectors.md) is accepted; its executor waits until slice 5 is done. [Slice 7](specs/en/0007-telegram.md) is accepted; its executor waits until slice 6 is done. [Slice 8](specs/en/0008-routing-ai-model.md) is accepted; its executor waits until slice 7 is done. [Slice 9](specs/en/0009-composition-and-runtime.md) is accepted; its executor waits until slice 8 is done. After slice 8 the container is not assembled. This acceptance does not fill `app/`. Do not redraw tables without a dictionary change.
