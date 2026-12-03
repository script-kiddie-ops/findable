# ADR-0015. Runtime and stack

- Status: accepted, partially superseded by [ADR-0021](0021-interface-language.md), [ADR-0034](0034-one-repository.md)
- Date: 2026-11-22

## Context

The architecture sketch left the process, the libraries, the snapshot rhythm, and the restore order as a proposal in the [stack](../../general/en/stack.md). The proposal is accepted, with the corrections: local snapshots are not capped at once a day, full text is the FTS5 module shipped with SQLite, and the Telegram channel carries the duties in [ADR-0014](0014-telegram-channel.md).

## Decision

The text of `general/ru/stack.md` and `general/en/stack.md` is the accepted description of the process and the libraries. The description has to match the points below.

One application container, one OS process, an `asyncio` loop, three long-running tasks: long polling, `outbox` delivery, the `expire` scheduler. One thread writes SQLite; the loop hands it work through a queue and does not call `sqlite3` itself. WAL and `foreign_keys` are on. No ports are published. Liveness is a command inside the container: the database opens and the schema version matches. The routing AI model being down does not fail that check.

Litestream is a second service, profile `s3`. Without the profile it does not start. It builds its configuration from the non-secret endpoint and `/run/secrets`. The S3 key is not placed in the environment, and the application does not receive that key.

A local snapshot uses the SQLite backup API and is an ordinary database file. If there have been writes since the previous snapshot, a new file no more often than every 15 minutes; keep 48 of those. Separately, one file a day for 14 days.

The Litestream replica keeps snapshots for 720 hours and fine increments for 24 hours. The sync interval stays on the order of a second.

A person starts a restore. A dead file: stop the application and Litestream, rename the file, restore the latest replica to a new path after a dry run, then check `integrity_check`, the schema version, and foreign keys. If that fails, walk local-snapshot timestamps from newest to oldest. If there is no replica, take the newest local snapshot that passes the same checks. A person confirms one known fact, and only then does the file become the working database. A live file with wrong contents: the person names a moment, `restore -timestamp` writes a separate file, the same checks run, the person looks, then the swap. The walk does not declare a winner by itself. A down routing AI model, a broken S3 link, and a container restart are not reasons.

The code is one package, with the modules listed in the stack. aiogram conversation state is not used. The reply language is set in [ADR-0021](0021-interface-language.md). The allowlist of chats is non-empty.

Lines, not eternal patch pins: Python 3.13, image `python:3.13-slim-bookworm`, non-root user; `uv` and a lockfile; aiogram 3.33 and the 3.x line as a Bot API adapter only; Pydantic 2; the `openai` package; `fastembed` 0.9.x on CPU; `sqlite3` and `sqlite-vec` 0.1.9; FTS5 from the SQLite distribution, checked at startup; Litestream on the 0.5 line, known point 0.5.18; stdlib `logging` as one JSON line; `pytest`, `pytest-asyncio`, `ruff`; one SQL script for the first version, no Alembic until the schema changes between deliveries.

The starting embedding AI model is `intfloat/multilingual-e5-small`, 384 dimensions. If a number is required on day one, the starting `:rrf_k` is 60. This decision does not freeze similarity thresholds: they are agreed later ([ADR-0022](0022-similarity-thresholds-later.md)).

The process has no Redis, Postgres, separate queue, HTTP API, web UI, broker, metrics collector, second Telegram client, `aiosqlite`, published port, or storage of inbound utterance text.

Application code lives in `app/` of the same repository ([ADR-0034](0034-one-repository.md)). The sentence that kept it out of this repository is withdrawn. This ADR does not fill `app/`.

## Consequences

Settings identifiers, secret file names, and initial values are the settings catalog, [ADR-0024](0024-settings-catalog.md). The copy-rhythm numbers in this ADR stay the same. Similarity thresholds stay unset. Cancel words are set in [ADR-0023](0023-cancel-command.md). Reply wording is set in [ADR-0021](0021-interface-language.md). Encryption of copies is named in [ADR-0017](0017-archive-encryption.md). The agent workspace and the check brands are named in [ADR-0016](0016-agent-workspace.md). This ADR-0015 does not choose them.

The operator guide describes the copy rhythm and the restore order from this decision. How to speak about encryption of copies is decided in [ADR-0017](0017-archive-encryption.md).

The agent-workspace conversation has happened: [ADR-0016](0016-agent-workspace.md). A coding specification may be written now. This ADR does not fill the application tree. The repository layout is [ADR-0034](0034-one-repository.md).
