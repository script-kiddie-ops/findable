# Concrete architecture and stack

- Status: accepted, 2026-11-22. The decision is [ADR-0015](../../adr/en/0015-runtime-and-stack.md). Channel duties are [ADR-0014](../../adr/en/0014-telegram-channel.md).
- Does not replace the [ontology](ontology.md), the [schema](schema.md), or [ADR-0013](../../adr/en/0013-process-secrets.md).

Application code lives in `app/` at the repository root ([ADR-0034](../../adr/en/0034-one-repository.md)).

## Process

One application container, one OS process, an `asyncio` loop. Three long-running tasks:

1. Telegram intake, long polling.
2. `outbox` delivery.
3. The `expire` scheduler.

Only one thread writes SQLite. The loop hands it work through a queue and does not call `sqlite3` itself. The connection that has loaded `sqlite-vec` then cannot hop across a thread pool. WAL is on: otherwise Litestream has nothing to read. `foreign_keys` are on.

The container publishes no ports. Liveness is a command inside the container: the database opens and the schema version matches. The routing AI model being down does not make the container unhealthy: search over accepted records must keep working.

Litestream is a second Compose service, profile `s3`. Without the profile it does not start. Before it runs it builds its configuration file from the non-secret endpoint and the `/run/secrets` files, then execs the binary. The S3 key is not placed in Litestream's environment. The application does not receive the S3 key.

```mermaid
flowchart TB
  tg["Telegram"] --> poll["Task: long polling"]
  poll --> pipe["Pipeline"]
  clock["Task: validity"] --> pipe
  pipe --> queue["SQLite writer queue"]
  queue --> db[("SQLite WAL")]
  db --> box["Task: outbox"]
  box --> tg
  db --> snaps["Snapshots on the same volume"]
  db -.-> side["Litestream, profile s3"]
```

The queue in the diagram is the in-process SQLite writer queue. Telegram holds the inbound utterance queue: updates wait there until long polling confirms `offset`, and for at most 24 hours. Identity, `message_id`, `update_id` order, and delivery to devices after the Bot API accepts a send sit with Telegram as well. The `outbox` ends at that accept.

## Copies and restore

Two different reserves, not one.

A local snapshot is taken by the application through the SQLite backup API. The result is an ordinary database file, opened without Litestream. It exists when S3 is absent. The rhythm: if there have been writes since the previous snapshot, a new file no more often than every 15 minutes; keep 48 of those. Separately keep one file per day for 14 days. An inventory day falls inside the quarter-hour copies; last week remains in the daily copies, without the quarters.

Litestream writes a replica to S3: a full snapshot plus a chain of increments, from which `restore` builds one file. It does not leave a stack of databases ready to open, and it does not overwrite an existing file. On the 0.5 line the defaults are a full snapshot every 24 hours, snapshot retention of 24 hours, and fine increments kept for about 5 minutes. That is too little for a household: by evening an inventory day can no longer be rewound precisely. The configuration keeps snapshots for 720 hours and fine increments for 24 hours. The sync interval stays short, on the order of a second.

A person starts a restore. It does not start itself.

Reason to replace the working file: the file is missing, will not open, `integrity_check` is not clean, or the schema version does not match. A down routing AI model, a broken S3 link, and a container restart are not reasons.

Reason to go back in time while the file is alive and intact: a person says the contents are wrong. The latest replica contains that mistake and must not be installed silently.

Order when the file is dead:

1. Stop the application and Litestream. Rename the broken file and do not delete it.
2. If a replica exists, `restore` the latest point to a new path. Dry-run first.
3. Checks: `integrity_check`, schema version, foreign keys.
4. If the checks fail, the next attempt uses local-snapshot timestamps, newest first, each into its own new file.
5. If there is no replica or it cannot be assembled, take the newest local snapshot that passes the same checks.
6. A person checks one known fact. Only then does the file become the working database, and replication starts again.

Order when the file is alive and the contents are wrong: the person names a moment. `restore -timestamp` into a separate file, the same checks, the person looks, then the swap. The walk does not declare a winner by itself.

## How the code is laid out

One package. There is no layer framework for an agent to multiply.

| Module | Job |
|---|---|
| `main` | Composition root: reads configuration and secrets, starts the three tasks |
| `config` | Validates the non-secret YAML with a Pydantic model. Environment variables override only an explicit key list. A secret sitting in the environment is not accepted as configuration |
| `telegram` | Send and receive adapter. Drops other chats before any text is stored |
| `pipeline` | The architecture's step order, with no guessed branches |
| `router_ai` | OpenAI-compatible client. Callers receive already validated commands |
| `store` | The only module that sees `sqlite3` |
| `embeddings` | `fastembed`; E5 prefixes live here |
| `backups` | Snapshot rotation |
| `health` | A check command, not a network port |

aiogram dialog state is not used. The draft is in SQLite. The library's state machine, scenes, and translation catalogs are not wired in.

Reply language is `interface_language`: `ru` or `en`, starting at `ru` ([ADR-0021](../../adr/en/0021-interface-language.md)). Only the templates change. The utterance goes to the routing AI model as spoken, and the system text to it stays English. aiogram translation catalogs are not wired in.

Allowed chats are a non-empty list in configuration. A message from any other chat is not stored and gets no reply.

## Configuration and secrets

Settings identifiers, secret file names, initial values, and what is already known about a change are in the [settings catalog](settings.md) ([ADR-0024](../../adr/en/0024-settings-catalog.md)). This section does not repeat the list.

## Stack

The versions below are a line, not an eternal patch pin. The lockfile pins patches. No prereleases: the stable `sqlite-vec` line is `0.1.9`, not `0.1.10a`.

| Place | Choice |
|---|---|
| Language | Python 3.13. Image `python:3.13-slim-bookworm`, non-root user |
| Dependency build | `uv`, `pyproject.toml`, lockfile |
| Telegram | aiogram 3.33 and the 3.x line after it. Bot API adapter only |
| Command schemas | Pydantic 2, the same major line aiogram already pulls |
| Routing AI model | official `openai` package, own `base_url`. Where the engine can force a schema, that is on; the reply is validated anyway. One retry on broken JSON. Temperature 0. Qwen thinking defaults off. Structured Outputs, reasoning that can be turned off, and an accepted temperature are a recommendation, not a condition of startup ([ADR-0025](../../adr/en/0025-routing-model-preference.md)) |
| Embeddings | `fastembed` 0.9.x, CPU, no `fastembed-gpu` |
| Database | stdlib `sqlite3` plus the `sqlite-vec` 0.1.9 package. Full text is the FTS5 module shipped with SQLite, tokenizer `trigram`; it is not a separate package and is not loaded with `load_extension`. A from-scratch build can omit it via `SQLITE_ENABLE_FTS5`, so startup checks that the module is present. `python:3.13-slim-bookworm` uses Debian `libsqlite3`, which includes FTS5 |
| Archive | Litestream image on the 0.5 line, known point 0.5.18 |
| Process log | stdlib `logging`, one JSON line to stdout. Utterance text and secrets do not go there |
| Code checks | `pytest`, `pytest-asyncio`, `ruff`. Tests use a temporary database file. A pipeline test needs neither the network nor Telegram |
| Schema | one SQL script for the first version and a number in `schema_meta`. No Alembic until the schema starts changing between deliveries |

The scanners are not part of the bot process. The development and CI commands are named in [ADR-0016](../../adr/en/0016-agent-workspace.md).

## Not in the process

Redis, Postgres, a separate queue, an HTTP API, a web UI, a broker, a metrics collector, a second Telegram client beside aiogram, `aiosqlite`. A published port. Storing inbound utterance text.

## Still configuration

Names and initial values are in the [settings catalog](settings.md). Similarity thresholds sit in the catalog with no numbers ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)). Cancel words are the closed list in [ADR-0023](../../adr/en/0023-cancel-command.md), not a settings field. Reply wording is [ADR-0021](../../adr/en/0021-interface-language.md). Word coverage is [ADR-0019](../../adr/en/0019-word-coverage.md). The household time zone is the catalog field `household_timezone`.
