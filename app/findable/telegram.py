"""Telegram intake and outbox delivery (stand-in transport for tests)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol

from findable.drafts import continue_draft, mark_question_delivered
from findable.embeddings import Embedder
from findable.router_ai import RouterFailure, RouterSuccess, is_bad_base_url, route_utterance
from findable.store import (
    ApplyCommandsResult,
    DbConnection,
    IncomingCommand,
    apply_commands,
    catalog_router_reply,
    map_router_commands,
    render_command_replies,
    telegram_chat_telegram_id,
    telegram_has_inbound,
    telegram_insert_inbound_only,
    telegram_insert_notify_outbox,
    telegram_upsert_actor,
    telegram_upsert_chat,
)
from findable.validity import household_local_date

PollError = Literal["empty_allowlist", "bad_language"]
TransportOpenResult = Literal["token_missing"]


@dataclass(frozen=True)
class TelegramUpdate:
    update_id: int
    telegram_chat_id: str
    telegram_user_id: str
    telegram_message_id: str
    text: str = ""
    chat_title: str | None = None
    display_name: str | None = None
    reply_to: str | None = None
    commands: tuple[IncomingCommand, ...] = ()
    choice: str | None = None
    candidate_node_id: int | None = None


class OutboundTransport(Protocol):
    def send_message(
        self,
        telegram_chat_id: str,
        text: str,
        reply_to_message_id: str | None,
    ) -> str: ...

    def get_updates(self, offset: int) -> list[TelegramUpdate]: ...


class TransportSendError(Exception):
    """Stand-in transport rejected a send."""


@dataclass
class StandInTransport:
    """Test-only transport; records sends and serves scripted updates."""

    updates: list[TelegramUpdate] = field(default_factory=list)
    sent: list[tuple[str, str, str | None]] = field(default_factory=list)
    fail_remaining: int = 0
    _next_sent_id: int = 1

    def get_updates(self, offset: int) -> list[TelegramUpdate]:
        return [u for u in self.updates if u.update_id >= offset]

    def send_message(
        self,
        telegram_chat_id: str,
        text: str,
        reply_to_message_id: str | None,
    ) -> str:
        if self.fail_remaining > 0:
            self.fail_remaining -= 1
            raise TransportSendError("send failed")
        sent_id = str(self._next_sent_id)
        self._next_sent_id += 1
        self.sent.append((telegram_chat_id, text, reply_to_message_id))
        return sent_id


@dataclass(frozen=True)
class PollOnceResult:
    next_offset: int
    error: PollError | None = None


@dataclass
class AiogramTransport:
    """Bot API adapter using aiogram; synchronous entry points for the writer queue."""

    token: str

    def get_updates(self, offset: int) -> list[TelegramUpdate]:
        import asyncio

        from aiogram import Bot

        async def _fetch() -> list[TelegramUpdate]:
            bot = Bot(self.token)
            try:
                raw_updates = await bot.get_updates(offset=offset, timeout=0)
            finally:
                await bot.session.close()
            updates: list[TelegramUpdate] = []
            for item in raw_updates:
                message = item.message
                if message is None or message.chat is None or message.from_user is None:
                    continue
                text = message.text or message.caption or ""
                reply_to = None
                if message.reply_to_message is not None:
                    reply_to = str(message.reply_to_message.message_id)
                updates.append(
                    TelegramUpdate(
                        update_id=item.update_id,
                        telegram_chat_id=str(message.chat.id),
                        telegram_user_id=str(message.from_user.id),
                        telegram_message_id=str(message.message_id),
                        text=text,
                        chat_title=message.chat.title,
                        display_name=message.from_user.full_name,
                        reply_to=reply_to,
                    )
                )
            return updates

        return asyncio.run(_fetch())

    def send_message(
        self,
        telegram_chat_id: str,
        text: str,
        reply_to_message_id: str | None,
    ) -> str:
        import asyncio

        from aiogram import Bot

        async def _send() -> str:
            bot = Bot(self.token)
            try:
                if reply_to_message_id is None:
                    sent = await bot.send_message(int(telegram_chat_id), text)
                else:
                    sent = await bot.send_message(
                        int(telegram_chat_id),
                        text,
                        reply_to_message_id=int(reply_to_message_id),
                    )
            finally:
                await bot.session.close()
            return str(sent.message_id)

        return asyncio.run(_send())


def open_transport(token_path: Path | str) -> OutboundTransport | TransportOpenResult:
    path = Path(token_path)
    if not path.is_file():
        return "token_missing"
    token = path.read_text(encoding="utf-8").strip()
    if not token:
        return "token_missing"
    return AiogramTransport(token=token)


def _iso_add_seconds(iso: str, seconds: int) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (dt + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _retry_delay_seconds(attempt_count: int) -> int:
    if attempt_count <= 0:
        return 1
    return min(int(2 ** (attempt_count - 1)), 900)


def _queue_router_failure_outbox(
    conn: DbConnection,
    *,
    chat_id: int,
    telegram_message_id: str,
    interface_language: str,
    reason: str,
) -> None:
    body = catalog_router_reply(reason, interface_language)
    telegram_insert_notify_outbox(
        conn,
        chat_id=chat_id,
        body=body,
        reply_to_telegram_message_id=telegram_message_id,
        draft_id=None,
    )


def _apply_routed_commands(
    conn: DbConnection,
    *,
    update: TelegramUpdate,
    chat_id: int,
    actor_id: int,
    interface_language: str,
    observed_at: str,
    received_at: str,
    command_cap: int,
    synonym_cap: int,
    draft_ttl_hours: int,
    household_timezone: str | None,
    embedder: Embedder | None,
    rrf_k: int,
    routing_ai_model: str,
    routing_base_url: str,
    routing_api_key: str,
    draft_payload_json: str | None,
    open_draft_id: int | None,
    inbound_already_recorded: bool,
    routing_http_client: Any | None = None,
) -> None:
    if (
        telegram_has_inbound(conn, chat_id=chat_id, telegram_message_id=update.telegram_message_id)
        and not inbound_already_recorded
    ):
        return
    if is_bad_base_url(routing_base_url):
        with conn:
            if not inbound_already_recorded:
                telegram_insert_inbound_only(
                    conn,
                    chat_id=chat_id,
                    telegram_message_id=update.telegram_message_id,
                    reply_to_telegram_message_id=update.reply_to,
                    actor_id=actor_id,
                    observed_at=observed_at,
                    received_at=received_at,
                )
        return
    tz = household_timezone or "UTC"
    local_date = household_local_date(observed_at, tz)
    if local_date == "bad_timezone":
        local_date = observed_at[:10]
    assert isinstance(local_date, str)
    routed = route_utterance(
        utterance=update.text or "",
        household_local_date=local_date,
        routing_ai_model=routing_ai_model,
        base_url=routing_base_url,
        api_key=routing_api_key,
        command_cap=command_cap,
        draft_payload_json=draft_payload_json,
        http_client=routing_http_client,
    )
    if isinstance(routed, RouterFailure):
        if routed.reason == "bad_base_url":
            with conn:
                if not inbound_already_recorded:
                    telegram_insert_inbound_only(
                        conn,
                        chat_id=chat_id,
                        telegram_message_id=update.telegram_message_id,
                        reply_to_telegram_message_id=update.reply_to,
                        actor_id=actor_id,
                        observed_at=observed_at,
                        received_at=received_at,
                    )
            return
        with conn:
            if not inbound_already_recorded:
                telegram_insert_inbound_only(
                    conn,
                    chat_id=chat_id,
                    telegram_message_id=update.telegram_message_id,
                    reply_to_telegram_message_id=update.reply_to,
                    actor_id=actor_id,
                    observed_at=observed_at,
                    received_at=received_at,
                )
            _queue_router_failure_outbox(
                conn,
                chat_id=chat_id,
                telegram_message_id=update.telegram_message_id,
                interface_language=interface_language,
                reason=routed.reason,
            )
        return
    assert isinstance(routed, RouterSuccess)
    incoming = map_router_commands(conn, routed.commands)
    applied: ApplyCommandsResult = apply_commands(
        conn,
        actor_id=actor_id,
        chat_id=chat_id,
        interface_language=interface_language,
        observed_at=observed_at,
        recorded_at=received_at,
        telegram_message_id=update.telegram_message_id,
        commands=incoming,
        command_cap=command_cap,
        synonym_cap=synonym_cap,
        reply_to_telegram_message_id=update.reply_to,
        draft_ttl_hours=draft_ttl_hours,
        household_timezone=household_timezone,
        embedder=embedder,
        rrf_k=rrf_k,
        parser_ai_model=routing_ai_model,
        inbound_already_recorded=inbound_already_recorded,
        open_draft_id=open_draft_id,
    )
    if applied.batch_outcome == "duplicate":
        return
    if applied.batch_outcome == "over_cap":
        with conn:
            _queue_router_failure_outbox(
                conn,
                chat_id=chat_id,
                telegram_message_id=update.telegram_message_id,
                interface_language=interface_language,
                reason="over_cap",
            )
        return
    if applied.batch_outcome == "empty_batch":
        with conn:
            _queue_router_failure_outbox(
                conn,
                chat_id=chat_id,
                telegram_message_id=update.telegram_message_id,
                interface_language=interface_language,
                reason="empty",
            )
        return
    if applied.draft_body is not None and applied.outbox_id is not None:
        return
    body = render_command_replies(conn, applied.results, interface_language)
    if not body:
        return
    with conn:
        telegram_insert_notify_outbox(
            conn,
            chat_id=chat_id,
            body=body,
            reply_to_telegram_message_id=update.telegram_message_id,
            draft_id=None,
        )


def _process_allowed_update(
    conn: DbConnection,
    *,
    update: TelegramUpdate,
    allowed_chat_ids: frozenset[str],
    interface_language: str,
    observed_at: str,
    received_at: str,
    command_cap: int,
    synonym_cap: int,
    draft_ttl_hours: int,
    household_timezone: str | None,
    embedder: Embedder | None,
    rrf_k: int,
    routing_ai_model: str | None,
    routing_base_url: str | None,
    routing_api_key: str | None,
    routing_http_client: Any | None = None,
) -> None:
    if update.telegram_chat_id not in allowed_chat_ids:
        return

    chat_id = telegram_upsert_chat(
        conn,
        telegram_chat_id=update.telegram_chat_id,
        title=update.chat_title,
        introduced_at=received_at,
    )
    actor_id = telegram_upsert_actor(
        conn,
        telegram_user_id=update.telegram_user_id,
        display_name=update.display_name,
        introduced_at=received_at,
    )

    if telegram_has_inbound(conn, chat_id=chat_id, telegram_message_id=update.telegram_message_id):
        return

    commands = list(update.commands)
    reply_to = update.reply_to

    if reply_to is not None:
        cont = continue_draft(
            conn,
            actor_id=actor_id,
            chat_id=chat_id,
            interface_language=interface_language,
            observed_at=observed_at,
            recorded_at=received_at,
            telegram_message_id=update.telegram_message_id,
            reply_to_telegram_message_id=reply_to,
            reply_text=update.text or None,
            choice=update.choice,
            candidate_node_id=update.candidate_node_id,
            commands=commands or None,
            draft_ttl_hours=draft_ttl_hours,
        )
        if cont.outcome == "duplicate":
            return
        if cont.reply and cont.outcome in ("stale", "replaced"):
            telegram_insert_notify_outbox(
                conn,
                chat_id=chat_id,
                body=cont.reply,
                reply_to_telegram_message_id=update.telegram_message_id,
                draft_id=None,
            )
        elif cont.reply and cont.outcome == "applied":
            queue_reply = True
            if cont.draft_id is not None:
                cur = conn.execute(
                    """
                    SELECT o.body, o.delivered_at
                    FROM drafts d
                    INNER JOIN outbox o ON o.id = d.current_outbox_id
                    WHERE d.id = ?
                    """,
                    (cont.draft_id,),
                ).fetchone()
                if (
                    cur is not None
                    and cur["delivered_at"] is None
                    and str(cur["body"]) == cont.reply
                ):
                    queue_reply = False
            if queue_reply:
                telegram_insert_notify_outbox(
                    conn,
                    chat_id=chat_id,
                    body=cont.reply,
                    reply_to_telegram_message_id=update.telegram_message_id,
                    draft_id=None,
                )
        elif (
            cont.outcome == "not_in_slice"
            and routing_ai_model
            and routing_base_url
            and routing_api_key
        ):
            draft_payload: str | None = None
            open_draft_id: int | None = cont.draft_id
            if cont.draft_id is not None:
                prow = conn.execute(
                    "SELECT payload_json FROM drafts WHERE id = ?",
                    (cont.draft_id,),
                ).fetchone()
                if prow is not None:
                    draft_payload = str(prow["payload_json"])
            _apply_routed_commands(
                conn,
                update=update,
                chat_id=chat_id,
                actor_id=actor_id,
                interface_language=interface_language,
                observed_at=observed_at,
                received_at=received_at,
                command_cap=command_cap,
                synonym_cap=synonym_cap,
                draft_ttl_hours=draft_ttl_hours,
                household_timezone=household_timezone,
                embedder=embedder,
                rrf_k=rrf_k,
                routing_ai_model=routing_ai_model,
                routing_base_url=routing_base_url,
                routing_api_key=routing_api_key,
                draft_payload_json=draft_payload,
                open_draft_id=open_draft_id,
                inbound_already_recorded=True,
                routing_http_client=routing_http_client,
            )
        return

    if not commands:
        if routing_ai_model and routing_base_url and routing_api_key:
            _apply_routed_commands(
                conn,
                update=update,
                chat_id=chat_id,
                actor_id=actor_id,
                interface_language=interface_language,
                observed_at=observed_at,
                received_at=received_at,
                command_cap=command_cap,
                synonym_cap=synonym_cap,
                draft_ttl_hours=draft_ttl_hours,
                household_timezone=household_timezone,
                embedder=embedder,
                rrf_k=rrf_k,
                routing_ai_model=routing_ai_model,
                routing_base_url=routing_base_url,
                routing_api_key=routing_api_key,
                draft_payload_json=None,
                open_draft_id=None,
                inbound_already_recorded=False,
                routing_http_client=routing_http_client,
            )
            return
        with conn:
            telegram_insert_inbound_only(
                conn,
                chat_id=chat_id,
                telegram_message_id=update.telegram_message_id,
                reply_to_telegram_message_id=None,
                actor_id=actor_id,
                observed_at=observed_at,
                received_at=received_at,
            )
        return

    applied: ApplyCommandsResult = apply_commands(
        conn,
        actor_id=actor_id,
        chat_id=chat_id,
        interface_language=interface_language,
        observed_at=observed_at,
        recorded_at=received_at,
        telegram_message_id=update.telegram_message_id,
        commands=commands,
        command_cap=command_cap,
        synonym_cap=synonym_cap,
        reply_to_telegram_message_id=None,
        draft_ttl_hours=draft_ttl_hours,
        household_timezone=household_timezone,
        embedder=embedder,
        rrf_k=rrf_k,
    )
    if applied.batch_outcome == "duplicate":
        return
    if applied.draft_body is not None and applied.outbox_id is not None:
        return
    body = render_command_replies(conn, applied.results, interface_language)
    if not body:
        return
    with conn:
        telegram_insert_notify_outbox(
            conn,
            chat_id=chat_id,
            body=body,
            reply_to_telegram_message_id=update.telegram_message_id,
            draft_id=None,
        )


def poll_once(
    conn: DbConnection,
    transport: OutboundTransport,
    *,
    offset: int,
    allowed_chat_ids: frozenset[str] | list[str] | set[str],
    interface_language: str,
    observed_at: str,
    received_at: str,
    command_cap: int = 5,
    synonym_cap: int = 4,
    draft_ttl_hours: int = 24,
    household_timezone: str | None = None,
    embedder: Embedder | None = None,
    rrf_k: int = 60,
    routing_ai_model: str | None = None,
    routing_base_url: str | None = None,
    routing_api_key: str | None = None,
    routing_http_client: Any | None = None,
) -> PollOnceResult:
    allow = frozenset(str(c) for c in allowed_chat_ids)
    if not allow:
        return PollOnceResult(next_offset=offset, error="empty_allowlist")
    if interface_language not in ("ru", "en"):
        return PollOnceResult(next_offset=offset, error="bad_language")

    pending = sorted(transport.get_updates(offset), key=lambda u: u.update_id)
    next_off = offset
    for update in pending:
        if update.telegram_chat_id in allow:
            with conn:
                _process_allowed_update(
                    conn,
                    update=update,
                    allowed_chat_ids=allow,
                    interface_language=interface_language,
                    observed_at=observed_at,
                    received_at=received_at,
                    command_cap=command_cap,
                    synonym_cap=synonym_cap,
                    draft_ttl_hours=draft_ttl_hours,
                    household_timezone=household_timezone,
                    embedder=embedder,
                    rrf_k=rrf_k,
                    routing_ai_model=routing_ai_model,
                    routing_base_url=routing_base_url,
                    routing_api_key=routing_api_key,
                    routing_http_client=routing_http_client,
                )
        next_off = update.update_id + 1
    return PollOnceResult(next_offset=next_off)


def flush_outbox(
    conn: DbConnection,
    transport: OutboundTransport,
    *,
    now: str,
) -> None:
    rows = conn.execute(
        """
        SELECT o.id, o.body, o.chat_id, o.draft_id, o.reply_to_telegram_message_id,
               o.attempt_count, o.next_attempt_at, o.delivered_at
        FROM outbox o
        WHERE o.delivered_at IS NULL
        ORDER BY o.id
        """
    ).fetchall()
    for row in rows:
        attempt_count = int(row["attempt_count"])
        if attempt_count >= 8:
            continue
        next_at = row["next_attempt_at"]
        if next_at is not None and str(next_at) > now:
            continue
        outbox_id = int(row["id"])
        chat_id = int(row["chat_id"])
        body = str(row["body"])
        reply_to = row["reply_to_telegram_message_id"]
        reply_s = None if reply_to is None else str(reply_to)
        telegram_chat_id = telegram_chat_telegram_id(conn, chat_id)
        with conn:
            new_attempt = attempt_count + 1
            conn.execute(
                "UPDATE outbox SET attempt_count = ? WHERE id = ?",
                (new_attempt, outbox_id),
            )
            try:
                sent_id = transport.send_message(telegram_chat_id, body, reply_s)
            except TransportSendError:
                if new_attempt < 8:
                    delay = _retry_delay_seconds(new_attempt)
                    conn.execute(
                        """
                        UPDATE outbox SET next_attempt_at = ? WHERE id = ?
                        """,
                        (_iso_add_seconds(now, delay), outbox_id),
                    )
                continue
            mark_question_delivered(conn, outbox_id, sent_id, now)
            conn.execute(
                "UPDATE outbox SET next_attempt_at = NULL WHERE id = ?",
                (outbox_id,),
            )
