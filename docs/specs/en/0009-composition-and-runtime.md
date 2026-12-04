# Slice 9. Composition and runtime

- Status: accepted, 2026-12-02. This acceptance does not fill `app/`. The executor waits until slice 8 is done. The orchestrator starts it.
- Revision: 2026-12-03. This slice adds `hadolint` on `Dockerfile` ([ADR-0043](../../adr/en/0043-gates-that-join-later.md)).
- Revision: 2026-12-04. `hadolint` is `uv run hadolint app/Dockerfile`. Two named Snyk findings do not fail this slice ([ADR-0016](../../adr/en/0016-agent-workspace.md)).
- Sources: the process in the [stack](../../general/en/stack.md), secrets [ADR-0013](../../adr/en/0013-process-secrets.md), the channel [ADR-0014](../../adr/en/0014-telegram-channel.md), runtime [ADR-0015](../../adr/en/0015-runtime-and-stack.md), one repository [ADR-0034](../../adr/en/0034-one-repository.md), the outbox limit [ADR-0042](../../adr/en/0042-outbox-retry-limit.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

Slices 1–8 forbid the `asyncio` loop, a settings file, `/run/secrets`, and a socket. This slice is where those are allowed. It wires the functions those slices already specified. It does not change their command rules.

The test does not open a socket to Telegram or to a routing AI model. Transport and the routing client are stand-ins. The database is a temporary SQLite file.

## In this slice

1. `main` is the composition root from the stack. It reads the non-secret YAML through `config` and the secret files from `/run/secrets`. It starts three tasks: long polling, outbox delivery, and the validity scheduler. It stops them on shutdown. The scheduler receives the household `interface_language`. Slice 5's `expire_due(now)` used `ru` because this setting was not loaded yet.
2. One queue hands work to the writer. The loop does not call `sqlite3`. One thread writes the file. `foreign_keys` and WAL are on.
3. `health` opens the database file and checks that `schema_meta.ontology_revision` equals the revision this build expects. It does not call Telegram and does not call a routing AI model. A routing AI model that is down does not fail the check.
4. The file names are `Dockerfile` and `docker-compose.yml` at the application tree. The Compose file has the application service and the Litestream service under profile `s3`, as the stack describes. The application publishes no ports.
5. A secret present only in the process environment is rejected at startup. A missing required non-secret field is rejected before the database is opened. A missing bot-token file does not start polling.

## Not in this slice

- Similarity thresholds, a rebuild when the embedding AI model changes, and settings edited from the chat.
- The operator-guide text. It is on the later-version list in [open questions](../../general/en/open-questions.md). A restore drill beyond the order already in ADR-0015.
- A second writer, a broker, or an inbound queue beside Telegram.

## Database shape in this slice

No new household table. The script is the script after slice 8, including `outbox.next_attempt_at`. This slice does not add a column.

## Forbidden

- Guessing a command the earlier slices did not specify.
- Publishing a port, or treating a down routing AI model as an unhealthy container.
- Accepting a secret from the environment.
- Editing slices 1–8 to allow the loop, the settings file, or a socket inside those slices. Those stay forbidden there.

## How to check

Pytest, temporary file, stand-ins, no external host.

1. A YAML missing a required field exits before the database file is opened.
2. A secret placed only in the environment is rejected.
3. A missing token file does not call the stand-in transport.
4. The health command succeeds when `ontology_revision` matches and fails when it does not. It does not require the routing stand-in to be up.
5. Two writes submitted together run one after the other on the single writer.
6. The tree contains `Dockerfile` and `docker-compose.yml`. The Compose file names the application service and a Litestream service with profile `s3`.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model. This slice adds `hadolint` on `Dockerfile`, run as `uv run hadolint app/Dockerfile` from the dev dependency `hadolint-py` ([ADR-0043](../../adr/en/0043-gates-that-join-later.md)). New modules from this slice join the `import-linter` contract.
