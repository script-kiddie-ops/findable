# ADR

Architecture Decision Record. One file, one decision. A number in the name is never reused: a withdrawn decision is marked `superseded` and points at the new one.

Statuses: `accepted`, `proposed`, `superseded`. A `superseded` number in this index is struck through. `accepted, partially superseded by …` means the decision still holds and the named provisions do not. The number is not struck through.

English identifiers in these decisions are canonical. The Russian mirror is `adr/ru/`.

## Index

Numbers stay in one sequence. A number is not restarted inside a group. Each ADR sits in one group. Groups and the rule for a new group are [ADR-0027](0027-adr-groups-and-reading-packets.md).

### Household memory

| ADR | Status | Decision |
|---|---|---|
| [0002](0002-sqlite-system-of-record.md) | accepted | SQLite is the system of record; S3 archives the log |
| ~~[0004](0004-ontology.md)~~ | superseded by [0028](0028-one-placed-in.md) | Nodes, two relations, statements, event log. The two relations are withdrawn |
| [0005](0005-sensitivity-classes.md) | accepted | Ordinary, personal, secret |
| [0008](0008-lineage-in-database.md) | accepted | Lineage and catalog inside the same database |
| [0012](0012-logical-schema.md) | accepted | Logical schema that fits the ontology |
| [0019](0019-word-coverage.md) | accepted, partially superseded by [0037](0037-find-expands-the-set.md) | Word coverage decides which nodes are in the set. On `find`, the set may grow |
| [0022](0022-similarity-thresholds-later.md) | accepted, partially superseded by [0037](0037-find-expands-the-set.md) | Similarity thresholds are agreed in development against a database of events and nodes. On `find` they also add near nodes |
| [0028](0028-one-placed-in.md) | accepted | One parent relation, `placed-in`. It covers "located in" and "part of". No `attach` |
| [0035](0035-closed-lists-by-check.md) | accepted | A closed list is a CHECK on the working column. The same identifiers are one closed type in the application |
| [0036](0036-statements-select-nodes.md) | accepted | A statement selects and distinguishes a node. The value stays text. Find still answers with a place path |
| [0037](0037-find-expands-the-set.md) | accepted | `find` unions query synonyms and, once a threshold exists, near nodes. A write stays on the spoken words |

### Dialogue

| ADR | Status | Decision |
|---|---|---|
| [0003](0003-deterministic-pipeline.md) | accepted | Straight pipeline, two AI models, closed command list |
| [0006](0006-multi-command-hitl.md) | accepted, partially superseded by [0020](0020-draft-reply-thread.md) | Several commands per utterance, and a human in the loop. The one-draft paragraph is withdrawn |
| [0007](0007-outbox-and-scheduler.md) | accepted | Outbox and a validity scheduler |
| [0018](0018-replies-and-router-boundary.md) | accepted, partially superseded by [0020](0020-draft-reply-thread.md), [0021](0021-interface-language.md), [0037](0037-find-expands-the-set.md) | Code writes replies; the AI model answers to a schema only; household time zone. The draft-closing paragraph is withdrawn. The template catalog is fixed. On `find` the AI model may add synonyms |
| [0020](0020-draft-reply-thread.md) | accepted | A draft continues only by a reply to its question |
| [0021](0021-interface-language.md) | accepted, partially superseded by [0028](0028-one-placed-in.md) | Interface language changes only reply templates: `ru` or `en`. The "Recorded a part" row is withdrawn |
| [0023](0023-cancel-command.md) | accepted | The AI model schema includes `cancel`; code recognizes short cancel words itself |

### Delivery

| ADR | Status | Decision |
|---|---|---|
| [0001](0001-self-hosted-single-tenant-bot.md) | accepted | Self-hosted bot, one household per instance |
| [0013](0013-process-secrets.md) | accepted | Process secrets: host `.env`, container sees only `/run/secrets` |
| [0014](0014-telegram-channel.md) | accepted | Telegram channel: inbound queue, identity, delivery, visible dialogue |
| [0015](0015-runtime-and-stack.md) | accepted, partially superseded by [0021](0021-interface-language.md), [0034](0034-one-repository.md) | Runtime, libraries, copy rhythm, and restore order. The Russian-only reply sentence is withdrawn. Application code lives in `app/` |
| [0017](0017-archive-encryption.md) | accepted | Disk copies stay plaintext; S3 SSE-C is off and optional |
| [0024](0024-settings-catalog.md) | accepted | Catalog of settings identifiers, secret file names, and initial values |
| [0025](0025-routing-model-preference.md) | accepted | Routing AI model preference: schema, reasoning off, temperature. Not a condition of startup |
| [0042](0042-outbox-retry-limit.md) | accepted | A failed outbox send waits, then stops after 8 attempts |

### Project documentation and execution

| ADR | Status | Decision |
|---|---|---|
| [0009](0009-languages-and-readers.md) | accepted, partially superseded by [0026](0026-english-terms-and-coding-copy.md) | Two copies, English identifiers. The "Russian is the first reading" sentence is withdrawn |
| [0010](0010-public-safe-docs.md) | accepted, partially superseded by [0034](0034-one-repository.md) | One public-safe tree; transcripts stay local. The `conversations/private/` path is withdrawn |
| [0011](0011-security-baseline.md) | accepted | Safe use is mandatory across four planes |
| [0016](0016-agent-workspace.md) | accepted | Agent workspace: local command, Semgrep, Snyk, no ZAP |
| [0026](0026-english-terms-and-coding-copy.md) | accepted | English copy for coding; English terms in Russian prose; Russian stays the talk with the person |
| [0027](0027-adr-groups-and-reading-packets.md) | accepted | ADR groups, reading packets for a task, revision triggers |
| [0029](0029-no-thesaurus.md) | accepted, partially superseded by [0041](0041-industry-words.md) | No thesaurus. The glossary and the ontology are enough, for the project documentation and for the bot. The human industry-word list is [0041](0041-industry-words.md) |
| [0030](0030-project-documentation.md) | accepted | These documents are the project documentation. "Plan" is not their name |
| [0031](0031-snapshot.md) | accepted | `snapshot/` is the picture of the complex at the last fixation. It starts as stubs |
| [0032](0032-orchestrator.md) | accepted, partially superseded by [0038](0038-dispatcher.md) | The orchestrator starts executors after a specification is accepted. An executor may be a person or an agent. The orchestrator does not accept ADRs or specifications. Which way it is built is [0038](0038-dispatcher.md) |
| [0033](0033-sequential-slice-development.md) | accepted | Sequential slice development: one slice cycle, gates decided by artifacts |
| [0034](0034-one-repository.md) | accepted | One repository: project documentation in `docs/`, application tree in `app/`, `docs/conversations/` unpublished, sensitive-data check before commit and push |
| [0038](0038-dispatcher.md) | accepted | The orchestrator is the dispatcher: a local chat, one slice at a time, no `/multitask`. The coordinator is not used |
| [0039](0039-missing-gate-tool.md) | accepted | A gate tool that cannot be run stops the orchestrator. It does not implement or install that tool. The MCP example is `.cursor/mcp.json.example` |
| [0040](0040-product-owner-instruction.md) | accepted | The product owner instruction is for that person. An agent does not execute a task from it. It is not a reading packet |
| [0041](0041-industry-words.md) | accepted | A human list of industry words that are easy to take for a glossary term. The list does not choose the word. It is not a reading packet |
| [0043](0043-gates-that-join-later.md) | accepted | `import-linter` joins with the first module after `store`, no later than slice 7. `hadolint` joins in slice 9. The other proposed tools stay out |

The Russian mirror of this index is `adr/ru/`. A new number is opened in both languages, and the new ADR is placed in one group in both indexes, in the same change.

## Template

```markdown
# ADR-NNNN. Title

- Status: accepted
- Date: YYYY-MM-DD

## Context

## Decision

## Consequences
```
