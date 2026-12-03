# Industry words

- Status: accepted, 2026-12-01
- Decision: [ADR-0041](../../adr/en/0041-industry-words.md)

A person reads this list. An agent does not execute a task from it. It is not a reading packet.

The [glossary](glossary.md) chooses the word. Where this list and a glossary row disagree, the glossary row wins. A row is here only where an industry word is easy to take for a term the glossary already has. The bot does not keep this list.

## Search

| Industry word | Term the documents write |
|---|---|
| semantic search, dense retrieval | The vector list inside [RRF](glossary.md). It orders a set already chosen. The vector arm is the other term: on `find` it would add a near node, and it adds none until a threshold exists |
| hybrid search as two arms | Hybrid search is full text and vectors. That merge is not an arm. The arms are the synonym arm and the vector arm, and both decide membership of the `find` union |
| RAG | The routing AI model parses an utterance into commands. A reply is text the code sends, not an AI model's answer |
| embedding quantization | Quantization is GPTQ, AWQ, or GGUF weights of the same AI model family |

## Words for things

| Industry word | Term the documents write |
|---|---|
| thesaurus, a stored synonym list | There is no thesaurus. A node's synonym is its alias. Query synonyms are phrases for one `find` and are not stored |
| semantic layer, a BI model | Semantic layer: named projections over the log |
| model | An AI model is a neural network. Bare "model" is a data model or a document. The routing AI model parses commands. The embedding AI model computes vectors. Semantic router is that parsing task, not a second component |
| user, person node | An actor initiates an event. A `person` node is not an actor. A member of an allowed chat is «участник» |
| container, as a place | Container is the application container. A thing resting in a place is placed-in |
| snapshot | Snapshot is one database file taken for backup. The picture of the complex is the Russian «слепок», and its directory is `snapshot/` |

## Copies and time

| Industry word | Term the documents write |
|---|---|
| read replica | Replica is the Litestream copy in S3 |
| automatic failover | Restore is started by a person |
| one backup | Backup rotation is local snapshots of the database file. Continuous archiving is Litestream shipping the log to S3 |
| soft delete as a hidden row | Soft delete: the node leaves the active set, and the trace remains |
| a separate read model | Projection is the stored current "where", in the same transaction as the event |
| TTL of a fact | Valid time is until when a fact counts as true. A draft's lifetime is the draft's |
| webhook | Long polling: the process pulls updates. There is no inbound public address |

## Runtime words

| Industry word | Term the documents write |
|---|---|
| Kubernetes liveness in general | Liveness is the in-container check: the file opens and the schema version matches |
| HTTP idempotency key | Idempotency: a repeated Telegram delivery does not repeat the write |
| IAM roles | Least privilege: the routing AI model proposes a command, and code executes it |
| an enterprise data catalog | Data catalog: kinds, fields, sensitivity, retention, and source, inside this database |
| a workflow engine that fans out | The orchestrator is the dispatcher, a local chat, one slice at a time. The coordinator is not used |
| Compose, the tool | Composer is the model of an agent executor. The household's deployment is Compose |
| a volume knob, any disk | Volume is the database directory, or the embedding AI model cache |
| a statistics correlation | Correlation is one `correlation_id` for the events of one utterance |
| a counter increment | Increment is a fine Litestream delta, kept 24 hours |
| an MCP allowlist | Allowlist is the non-empty chat list |
| an S3 prefix and an E5 prefix as one word | Prefix is the object prefix of the archive. The E5 prefixes `passage: ` and `query: ` belong to the embeddings slice |
| a household setting | Temperature is the value 0 the routing client sends. It is not a settings field. Reasoning is turned off by that client, and the trace does not enter the chat |
| any retry loop | Retry is one more call when JSON is broken |
| a mailbox | Transactional outbox: the event and the notify instruction commit together |
| a broker log | WAL is the SQLite mode Litestream reads |
| a graph database | An adjacency list stores one parent. A closure table holds derived ancestors. The system of record is the SQLite file |
| a CI pipeline, a training pipeline | Pipeline: an utterance is parsed and executed in a fixed step order |
| the whole Twelve-Factor list | Twelve-Factor config: endpoints and secrets in a file and in `/run/secrets`, not in the image |
| a SaaS tenant row | Single-tenant: one bot token and one database per household |
| a consensus leader | Single-writer: one writer connection per database file |

## How the corpus is written

| Industry word | Term the documents write |
|---|---|
| a roadmap, "the plan" | Project documentation. A forecast of work is outside that term |
| Example Mapping | The documents do not build specifications that way. Specification by example is a fictitious utterance and its outcome |
| a work package, a layer of the stack | A slice is one specification from the input through the write and the reply. Vertical slicing is that cut, not a layer of "all of the database, then all of Telegram" |
| a gate the agent declares | A gate is a pass decided by an artifact. The executor's report is not a gate |
| a review after every executor | A reviewer reads a named packet and returns findings, without editing. The orchestrator starts that reading only for `security-pass` and `operator-guide`, and only at the two moments the orchestrator instruction names |
| a calendar reminder, a database trigger | A revision trigger is a reason to edit the project documentation. A trigger, the SQLite one, rejects update and delete of `events` |
| a graph walk, a dry-run of a command | A walk is a fictitious utterance followed through the rules. Dry-run is `restore` tried before the file becomes the working database |
| a software package | A reading packet is the files for one task |
| the architect accepts | The product owner accepts. The architect records. An agent does not execute a task from this file |
