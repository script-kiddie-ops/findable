"""Composition root: config, secrets, writer queue, three asyncio tasks."""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from findable.config import (
    AppSettings,
    ConfigError,
    SecretEnvError,
    ai_api_key_path,
    bot_token_path,
    load_settings,
    read_secret_file,
    reject_secrets_in_environ,
    reject_unsafe_filesystem_path,
)
from findable.embeddings import Embedder
from findable.retire_restore import expire_due
from findable.store import DbConnection, apply_schema
from findable.telegram import (
    OutboundTransport,
    TransportOpenResult,
    flush_outbox,
    open_transport,
    poll_once,
)
from findable.writer import SqliteWriter

log = logging.getLogger(__name__)

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"

TransportFactory = Callable[[Path], OutboundTransport | TransportOpenResult]


@dataclass
class Runtime:
    settings: AppSettings
    writer: SqliteWriter
    secrets_dir: Path
    transport_factory: TransportFactory
    embedder: Embedder | None
    poll_offset: int = 0
    transport: OutboundTransport | None = None


class StartupError(Exception):
    """Process cannot start with the given configuration."""


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def bootstrap_runtime(
    config_path: Path | str,
    *,
    secrets_dir: Path | str = "/run/secrets",
    transport_factory: TransportFactory | None = None,
    embedder: Embedder | None = None,
    skip_secret_env_check: bool = False,
) -> Runtime:
    if not skip_secret_env_check:
        reject_secrets_in_environ()
    safe_config = reject_unsafe_filesystem_path(config_path, label="configuration path")
    settings = load_settings(safe_config)
    db_path = reject_unsafe_filesystem_path(settings.database_path, label="database_path")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    new_database = not db_path.is_file()
    writer = SqliteWriter(db_path)
    if new_database:
        writer.call(lambda conn: apply_schema(conn, SCHEMA_PATH))
    factory = open_transport if transport_factory is None else transport_factory
    token_file = bot_token_path(secrets_dir)
    transport: OutboundTransport | None = None
    if token_file.is_file():
        opened = factory(token_file)
        if opened == "token_missing":
            msg = "transport reported token_missing for an existing token file"
            raise StartupError(msg)
        transport = opened
    return Runtime(
        settings=settings,
        writer=writer,
        secrets_dir=Path(secrets_dir),
        transport_factory=factory,
        embedder=embedder,
        transport=transport,
    )


def try_bootstrap_before_database(
    config_path: Path | str,
    *,
    skip_secret_env_check: bool = False,
) -> AppSettings:
    if not skip_secret_env_check:
        reject_secrets_in_environ()
    safe_config = reject_unsafe_filesystem_path(config_path, label="configuration path")
    return load_settings(safe_config)


def _routing_api_key(secrets_dir: Path) -> str | None:
    return read_secret_file(ai_api_key_path(secrets_dir))


def _poll_work(
    conn: DbConnection,
    runtime: Runtime,
    settings: AppSettings,
    transport: OutboundTransport,
    observed_at: str,
    routing_api_key: str | None,
) -> int:
    result = poll_once(
        conn,
        transport,
        offset=runtime.poll_offset,
        allowed_chat_ids=settings.allowed_chat_ids,
        interface_language=settings.interface_language,
        observed_at=observed_at,
        received_at=observed_at,
        command_cap=settings.command_cap,
        synonym_cap=settings.synonym_cap,
        draft_ttl_hours=settings.draft_ttl_hours,
        household_timezone=settings.household_timezone,
        embedder=runtime.embedder,
        rrf_k=settings.rrf_k,
        routing_ai_model=settings.routing_ai_model,
        routing_base_url=settings.base_url,
        routing_api_key=routing_api_key,
    )
    return result.next_offset


def _flush_work(
    conn: DbConnection,
    transport: OutboundTransport,
    now: str,
) -> None:
    flush_outbox(conn, transport, now=now)


def _scheduler_work(
    conn: DbConnection,
    now: str,
    interface_language: str,
) -> None:
    expire_due(conn, now, interface_language=interface_language)


async def poll_loop(runtime: Runtime, stop: asyncio.Event) -> None:
    settings = runtime.settings
    while not stop.is_set():
        transport = runtime.transport
        if transport is None:
            await asyncio.sleep(settings.poll_interval_seconds)
            continue
        poll_now = _utc_now()
        poll_routing_key = _routing_api_key(runtime.secrets_dir)
        next_offset = await asyncio.to_thread(
            runtime.writer.call,
            lambda conn, t=transport, at=poll_now, key=poll_routing_key: _poll_work(
                conn,
                runtime,
                settings,
                t,
                at,
                key,
            ),
        )
        runtime.poll_offset = next_offset
        await asyncio.sleep(settings.poll_interval_seconds)


async def outbox_loop(runtime: Runtime, stop: asyncio.Event) -> None:
    settings = runtime.settings
    while not stop.is_set():
        transport = runtime.transport
        if transport is None:
            await asyncio.sleep(settings.outbox_interval_seconds)
            continue
        flush_now = _utc_now()
        await asyncio.to_thread(
            runtime.writer.call,
            lambda conn, t=transport, at=flush_now: _flush_work(conn, t, at),
        )
        await asyncio.sleep(settings.outbox_interval_seconds)


async def scheduler_loop(runtime: Runtime, stop: asyncio.Event) -> None:
    settings = runtime.settings
    while not stop.is_set():
        scheduler_now = _utc_now()
        scheduler_language = settings.interface_language
        await asyncio.to_thread(
            runtime.writer.call,
            lambda conn, at=scheduler_now, lang=scheduler_language: _scheduler_work(
                conn,
                at,
                lang,
            ),
        )
        await asyncio.sleep(settings.scheduler_interval_seconds)


async def run_until_stopped(runtime: Runtime) -> None:
    stop = asyncio.Event()
    tasks = [
        asyncio.create_task(poll_loop(runtime, stop), name="poll"),
        asyncio.create_task(outbox_loop(runtime, stop), name="outbox"),
        asyncio.create_task(scheduler_loop(runtime, stop), name="scheduler"),
    ]
    try:
        await asyncio.gather(*tasks)
    finally:
        stop.set()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        runtime.writer.close()


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='{"level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
    )


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "health":
        from findable.health import main as health_main

        return health_main(args[1:])
    config = Path(args[0]) if args else Path("/etc/findable/config.yaml")
    try:
        runtime = bootstrap_runtime(config)
    except SecretEnvError:
        return 2
    except ConfigError:
        return 2
    except StartupError:
        return 2
    try:
        asyncio.run(run_until_stopped(runtime))
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "Runtime",
    "StartupError",
    "bootstrap_runtime",
    "run_until_stopped",
    "scheduler_loop",
    "poll_loop",
    "outbox_loop",
    "try_bootstrap_before_database",
]
