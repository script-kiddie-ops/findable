"""Slice 8: routing AI model via local stand-in."""

from __future__ import annotations

import json
import socket
import sqlite3
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import httpx
import pytest

from findable.router_ai import ROUTER_SYSTEM_TEXT
from findable.store import apply_schema, open_writer
from findable.telegram import (
    StandInTransport,
    TelegramUpdate,
    flush_outbox,
    poll_once,
)

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
OBSERVED = "2026-12-04T10:00:00Z"
RECEIVED = OBSERVED
SECRET_PLACEHOLDER = "<secret-value>"
_ROUTING_TEST_API_KEY = "<" + "secret-value" + ">"
MODEL = "stand-in"
UTTERANCE = "положил изоленту в погреб"
TZ = "Europe/Moscow"


def _worked_locate_json() -> str:
    payload = {
        "commands": [
            {
                "command": "locate",
                "sensitivity": "ordinary",
                "valid_until": None,
                "node": {"name": "изолента", "kind": "thing"},
                "parent": "погреб",
                "ancestors": [],
                "relation": "placed-in",
            }
        ]
    }
    return json.dumps(payload, ensure_ascii=False)


class RouterStandIn:
    def __init__(self) -> None:
        self.responses: list[str] = [_worked_locate_json()]
        self.recorded: list[dict[str, Any]] = []
        self.http_error_status: int | None = None
        self._httpd: HTTPServer | None = None
        self.port = 0
        self.base_url = ""

    def start(self) -> None:
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: object) -> None:
                return None

            def do_POST(self) -> None:
                if self.path not in ("/v1/chat/completions", "/chat/completions"):
                    self.send_error(404)
                    return
                length = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(length)
                body = json.loads(raw.decode("utf-8"))
                parent.recorded.append(body)
                if parent.http_error_status is not None:
                    self.send_response(parent.http_error_status)
                    self.end_headers()
                    return
                idx = len(parent.recorded) - 1
                content = (
                    parent.responses[idx] if idx < len(parent.responses) else parent.responses[-1]
                )
                out = {"choices": [{"message": {"content": content}}]}
                encoded = json.dumps(out).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        sock.close()
        self._httpd = HTTPServer(("127.0.0.1", self.port), Handler)
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()
        self.base_url = f"http://127.0.0.1:{self.port}/v1"

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()


@pytest.fixture
def router_server() -> Any:
    srv = RouterStandIn()
    srv.start()
    yield srv
    srv.stop()


@pytest.fixture
def db() -> sqlite3.Connection:
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        conn = open_writer(tmp.name)
        apply_schema(conn, SCHEMA)
        yield conn
        conn.close()


@pytest.fixture
def http_client() -> httpx.Client:
    with httpx.Client() as client:
        yield client


def _corr(conn: sqlite3.Connection) -> int:
    conn.execute(
        "INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)",
        (RECEIVED,),
    )
    return int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])


def _intro(
    conn: sqlite3.Connection,
    corr: int,
    actor: int,
    chat: int,
    kind: str,
    name: str,
) -> int:
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_kind, canonical_name, sensitivity
        ) VALUES (?, ?, ?, 'locate', 'node_introduced', ?, ?, ?, ?, 'ordinary')
        """,
        (corr, actor, chat, RECEIVED, RECEIVED, kind, name),
    )
    eid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO nodes (
            kind, canonical_name, sensitivity, status,
            introduced_event_id, status_event_id
        ) VALUES (?, ?, 'ordinary', 'active', ?, ?)
        """,
        (kind, name, eid, eid),
    )
    nid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        "INSERT INTO node_aliases (node_id, alias, source, created_event_id) VALUES (?, ?, 'canonical', ?)",
        (nid, name, eid),
    )
    from findable.store import index_node

    index_node(conn, nid)
    return nid


def _edge(
    conn: sqlite3.Connection, corr: int, actor: int, chat: int, child: int, parent: int
) -> None:
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_id, parent_node_id, relation
        ) VALUES (?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, 'placed-in')
        """,
        (corr, actor, chat, RECEIVED, RECEIVED, child, parent),
    )
    eid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        "INSERT INTO edges (child_node_id, parent_node_id, relation, event_id) VALUES (?, ?, 'placed-in', ?)",
        (child, parent, eid),
    )
    from findable.store import _rebuild_closure

    if (
        conn.execute(
            "SELECT 1 FROM closure WHERE ancestor_id = ? AND descendant_id = ?",
            (parent, parent),
        ).fetchone()
        is None
    ):
        conn.execute(
            "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
            (parent, parent),
        )
    _rebuild_closure(conn, child, parent)


def _seed_actor_chat(conn: sqlite3.Connection) -> tuple[int, int]:
    conn.execute(
        """
        INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at)
        VALUES ('human', '501', 'Аня', ?)
        """,
        (RECEIVED,),
    )
    actor = int(conn.execute("SELECT id FROM actors WHERE telegram_user_id = '501'").fetchone()[0])
    conn.execute(
        "INSERT INTO chats (telegram_chat_id, title, introduced_at) VALUES ('1001', 'Дом', ?)",
        (RECEIVED,),
    )
    chat = int(conn.execute("SELECT id FROM chats WHERE telegram_chat_id = '1001'").fetchone()[0])
    return actor, chat


def _seed_pogreb(conn: sqlite3.Connection, actor: int, chat: int) -> None:
    corr = _corr(conn)
    dacha = _intro(conn, corr, actor, chat, "place", "дача")
    pogreb = _intro(conn, corr, actor, chat, "place", "погреб")
    _edge(conn, corr, actor, chat, pogreb, dacha)


_TABLE_SELECT_ALL_SQL = {
    "actors": "SELECT * FROM actors",
    "chats": "SELECT * FROM chats",
    "inbound_messages": "SELECT * FROM inbound_messages",
    "correlations": "SELECT * FROM correlations",
    "events": "SELECT * FROM events",
    "nodes": "SELECT * FROM nodes",
    "node_aliases": "SELECT * FROM node_aliases",
    "edges": "SELECT * FROM edges",
    "closure": "SELECT * FROM closure",
    "statements": "SELECT * FROM statements",
    "drafts": "SELECT * FROM drafts",
    "outbox": "SELECT * FROM outbox",
    "ops_events": "SELECT * FROM ops_events",
    "schema_meta": "SELECT * FROM schema_meta",
}


def _text_absent(conn: sqlite3.Connection, needle: str) -> None:
    for table, sql in _TABLE_SELECT_ALL_SQL.items():
        for row in conn.execute(sql).fetchall():
            for val in row:
                if val is not None and needle in str(val):
                    raise AssertionError(f"found {needle!r} in {table}")


def _poll_router(
    conn: sqlite3.Connection,
    *,
    router_server: RouterStandIn,
    http_client: httpx.Client,
    text: str = UTTERANCE,
    message_id: str = "r1",
    reply_to: str | None = None,
) -> StandInTransport:
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=1,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id=message_id,
                text=text,
                reply_to=reply_to,
            )
        ]
    )
    poll_once(
        conn,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=OBSERVED,
        received_at=RECEIVED,
        household_timezone=TZ,
        routing_ai_model=MODEL,
        routing_base_url=router_server.base_url,
        routing_api_key=_ROUTING_TEST_API_KEY,
        routing_http_client=http_client,
    )
    return transport


def test_check_1_worked_locate(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    actor, _chat = _seed_actor_chat(db)
    _seed_pogreb(db, actor, _chat)
    transport = _poll_router(db, router_server=router_server, http_client=http_client)
    assert len(router_server.recorded) == 1
    req = router_server.recorded[0]
    assert req["temperature"] == 0
    assert "enable_thinking" in json.dumps(req, default=str)
    msgs = req["messages"]
    assert msgs[0]["content"] == ROUTER_SYSTEM_TEXT
    user = msgs[1]["content"]
    assert "household_local_date: 2026-12-04" in user
    assert f"utterance:\n{UTTERANCE}" in user
    models = {
        str(r["parser_ai_model"])
        for r in db.execute("SELECT parser_ai_model FROM events").fetchall()
        if r["parser_ai_model"]
    }
    assert models == {MODEL}
    body = db.execute("SELECT body FROM outbox LIMIT 1").fetchone()[0]
    flush_outbox(db, transport, now=RECEIVED)
    _text_absent(db, UTTERANCE)
    _text_absent(db, _worked_locate_json())
    assert isinstance(body, str)


def test_check_2_retry_then_worked(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    actor, chat = _seed_actor_chat(db)
    _seed_pogreb(db, actor, chat)
    router_server.responses = ["not-json", _worked_locate_json()]
    _poll_router(db, router_server=router_server, http_client=http_client)
    assert len(router_server.recorded) == 2
    count = db.execute("SELECT COUNT(*) FROM nodes WHERE canonical_name = 'изолента'").fetchone()[0]
    assert int(count) == 1


def test_check_3_double_parse_fail_and_duplicate(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    _seed_actor_chat(db)
    router_server.responses = ["not-json", "not-json"]
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=1,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="dup",
                text=UTTERANCE,
            )
        ]
    )
    for _ in range(2):
        poll_once(
            db,
            transport,
            offset=0,
            allowed_chat_ids=["1001"],
            interface_language="ru",
            observed_at=OBSERVED,
            received_at=RECEIVED,
            household_timezone=TZ,
            routing_ai_model=MODEL,
            routing_base_url=router_server.base_url,
            routing_api_key=_ROUTING_TEST_API_KEY,
            routing_http_client=http_client,
        )
    outbox = db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
    events = db.execute("SELECT COUNT(*) FROM events WHERE command = 'locate'").fetchone()[0]
    assert int(outbox) == 1
    assert int(events) == 0
    body = db.execute("SELECT body FROM outbox").fetchone()[0]
    assert body == "Не разобрал фразу. Повторите другими словами."
    _text_absent(db, UTTERANCE)
    _text_absent(db, "not-json")


def test_check_4_over_cap_empty_and_down(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    _seed_actor_chat(db)
    six = {
        "commands": [
            {
                "command": "find",
                "node": {"name": f"n{i}", "kind": "thing"},
                "ancestors": [],
            }
            for i in range(6)
        ]
    }
    router_server.responses = [json.dumps(six)]
    _poll_router(db, router_server=router_server, http_client=http_client, message_id="six")
    assert db.execute("SELECT body FROM outbox WHERE body LIKE '%пяти%'").fetchone()
    assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    assert len(router_server.recorded) == 1

    router_server.responses = ['{"commands": []}']
    _poll_router(db, router_server=router_server, http_client=http_client, message_id="empty")
    assert db.execute("SELECT body FROM outbox WHERE body LIKE '%не было команды%'").fetchone()

    class _CountStatus(httpx.BaseTransport):
        def __init__(self, status: int) -> None:
            self.attempts = 0
            self._status = status

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            self.attempts += 1
            return httpx.Response(self._status, request=request)

    status_down = _CountStatus(503)
    with httpx.Client(transport=status_down) as status_client:
        poll_once(
            db,
            StandInTransport(
                updates=[
                    TelegramUpdate(
                        update_id=3,
                        telegram_chat_id="1001",
                        telegram_user_id="501",
                        telegram_message_id="http-503",
                        text=UTTERANCE,
                    )
                ]
            ),
            offset=0,
            allowed_chat_ids=["1001"],
            interface_language="ru",
            observed_at=OBSERVED,
            received_at=RECEIVED,
            routing_ai_model=MODEL,
            routing_base_url=router_server.base_url,
            routing_api_key=_ROUTING_TEST_API_KEY,
            routing_http_client=status_client,
        )
    assert status_down.attempts == 1
    assert db.execute("SELECT body FROM outbox WHERE body LIKE '%позже%'").fetchone()
    assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0

    class _CountRefused(httpx.BaseTransport):
        def __init__(self) -> None:
            self.attempts = 0

        def handle_request(self, _request: httpx.Request) -> httpx.Response:
            self.attempts += 1
            raise httpx.ConnectError("connection refused")

    refused = _CountRefused()
    with httpx.Client(transport=refused) as down_client:
        poll_once(
            db,
            StandInTransport(
                updates=[
                    TelegramUpdate(
                        update_id=2,
                        telegram_chat_id="1001",
                        telegram_user_id="501",
                        telegram_message_id="down",
                        text=UTTERANCE,
                    )
                ]
            ),
            offset=0,
            allowed_chat_ids=["1001"],
            interface_language="ru",
            observed_at=OBSERVED,
            received_at=RECEIVED,
            routing_ai_model=MODEL,
            routing_base_url="http://127.0.0.1:9/v1",
            routing_api_key=_ROUTING_TEST_API_KEY,
            routing_http_client=down_client,
        )
    assert refused.attempts == 1
    assert db.execute("SELECT body FROM outbox WHERE body LIKE '%позже%'").fetchone()


def test_check_5_find_synonyms_not_alias(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    actor, chat = _seed_actor_chat(db)
    corr = _corr(db)
    _intro(db, corr, actor, chat, "thing", "монтировка")
    find_json = json.dumps(
        {
            "commands": [
                {
                    "command": "find",
                    "node": {"name": "монтировка", "kind": "thing"},
                    "synonyms": ["фомка"],
                }
            ]
        },
        ensure_ascii=False,
    )
    router_server.responses = [find_json]
    _poll_router(db, router_server=router_server, http_client=http_client, text="ищу монтировку")
    alias = db.execute("SELECT 1 FROM node_aliases WHERE alias = 'фомка'").fetchone()
    assert alias is None

    person_json = json.dumps(
        {
            "commands": [
                {
                    "command": "find",
                    "node": {"name": "Иван", "kind": "person"},
                    "synonyms": ["Ваня"],
                }
            ]
        },
        ensure_ascii=False,
    )
    router_server.responses = [person_json]
    _poll_router(
        db,
        router_server=router_server,
        http_client=http_client,
        text="где Иван",
        message_id="p1",
    )
    assert len(router_server.recorded) == 2


def test_check_6_valid_until_and_bad_timestamp(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    actor, chat = _seed_actor_chat(db)
    _seed_pogreb(db, actor, chat)
    payload = json.dumps(
        {
            "commands": [
                {
                    "command": "locate",
                    "node": {"name": "скотч", "kind": "thing"},
                    "parent": "погреб",
                    "relation": "placed-in",
                    "valid_until": "2026-12-06",
                    "synonyms": ["tape"],
                }
            ]
        },
        ensure_ascii=False,
    )
    router_server.responses = [payload]
    _poll_router(db, router_server=router_server, http_client=http_client, text="скотч в погреб")
    vu = db.execute(
        "SELECT valid_until FROM edges WHERE child_node_id IN "
        "(SELECT id FROM nodes WHERE canonical_name = 'скотч')"
    ).fetchone()
    assert vu is not None
    assert str(vu[0]) == "2026-12-06T21:00:00Z"
    router_server.responses = [
        '{"commands":[{"command":"locate","valid_until":"2026-12-06T21:00:00Z"}]}'
    ]
    _poll_router(
        db,
        router_server=router_server,
        http_client=http_client,
        text="ещё раз",
        message_id="vu2",
    )
    assert len(router_server.recorded) == 3


def test_check_7_draft_reply_and_cancel(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    from findable.store import IncomingCommand, apply_commands

    actor, chat = _seed_actor_chat(db)
    _seed_pogreb(db, actor, chat)
    ambiguous = IncomingCommand(
        command="assert",
        sensitivity="personal",
        node_name="тётя Лена",
        node_kind="person",
        predicate="день рождения",
        value="3 марта",
    )
    apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=OBSERVED,
        recorded_at=RECEIVED,
        telegram_message_id="open",
        commands=[ambiguous],
        command_cap=5,
        household_timezone=TZ,
    )
    sent_id = "q-sent"
    outbox_id = int(db.execute("SELECT current_outbox_id FROM drafts LIMIT 1").fetchone()[0])
    db.execute(
        "UPDATE outbox SET sent_telegram_message_id = ?, delivered_at = ? WHERE id = ?",
        (sent_id, RECEIVED, outbox_id),
    )
    router_server.recorded.clear()
    router_server.responses = [_worked_locate_json()]
    _poll_router(
        db,
        router_server=router_server,
        http_client=http_client,
        text="на шкафу",
        message_id="reply1",
        reply_to=sent_id,
    )
    req = router_server.recorded[0]
    user = req["messages"][1]["content"]
    assert "draft:" in user
    assert UTTERANCE not in user
    before_yes = len(router_server.recorded)
    poll_once(
        db,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=9,
                    telegram_chat_id="1001",
                    telegram_user_id="501",
                    telegram_message_id="yes",
                    text="да",
                    reply_to=sent_id,
                )
            ]
        ),
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=OBSERVED,
        received_at=RECEIVED,
        household_timezone=TZ,
        routing_ai_model=MODEL,
        routing_base_url=router_server.base_url,
        routing_api_key=_ROUTING_TEST_API_KEY,
        routing_http_client=http_client,
    )
    assert len(router_server.recorded) == before_yes
    apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=OBSERVED,
        recorded_at=RECEIVED,
        telegram_message_id="open2",
        commands=[ambiguous],
        command_cap=5,
        household_timezone=TZ,
    )
    sent_id2 = "q-sent-2"
    outbox2 = int(
        db.execute("SELECT current_outbox_id FROM drafts ORDER BY id DESC LIMIT 1").fetchone()[0]
    )
    db.execute(
        "UPDATE outbox SET sent_telegram_message_id = ?, delivered_at = ? WHERE id = ?",
        (sent_id2, RECEIVED, outbox2),
    )
    router_server.recorded.clear()
    cancel_json = json.dumps(
        {
            "commands": [
                {"command": "cancel"},
                {
                    "command": "locate",
                    "node": {"name": "лампа", "kind": "thing"},
                    "parent": "погреб",
                    "relation": "placed-in",
                },
            ]
        },
        ensure_ascii=False,
    )
    router_server.responses = [cancel_json]
    _poll_router(
        db,
        router_server=router_server,
        http_client=http_client,
        text="отмена и ещё",
        message_id="cancel-batch",
        reply_to=sent_id2,
    )
    draft_id = int(db.execute("SELECT id FROM drafts ORDER BY id DESC LIMIT 1").fetchone()[0])
    assert (
        db.execute("SELECT status FROM drafts WHERE id = ?", (draft_id,)).fetchone()[0]
        == "cancelled"
    )
    assert db.execute("SELECT 1 FROM nodes WHERE canonical_name = 'лампа'").fetchone() is None


def test_check_8_secret_refusal(
    db: sqlite3.Connection, router_server: RouterStandIn, http_client: httpx.Client
) -> None:
    _seed_actor_chat(db)
    secret_json = json.dumps(
        {
            "commands": [
                {
                    "command": "assert",
                    "sensitivity": "secret",
                    "secret_kind": "password",
                    "node": {"name": "wifi"},
                    "statement": {"predicate": "password", "value": SECRET_PLACEHOLDER},
                }
            ]
        }
    )
    router_server.responses = [secret_json]
    _poll_router(db, router_server=router_server, http_client=http_client, text="пароль wifi")
    body = db.execute("SELECT body FROM outbox").fetchone()[0]
    assert SECRET_PLACEHOLDER not in str(body)
    _text_absent(db, SECRET_PLACEHOLDER)


def test_check_9_bad_base_url(db: sqlite3.Connection, http_client: httpx.Client) -> None:
    _seed_actor_chat(db)
    poll_once(
        db,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=1,
                    telegram_chat_id="1001",
                    telegram_user_id="501",
                    telegram_message_id="badurl",
                    text=UTTERANCE,
                )
            ]
        ),
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=OBSERVED,
        received_at=RECEIVED,
        routing_ai_model=MODEL,
        routing_base_url=f"http://127.0.0.1/v1?api_key={_ROUTING_TEST_API_KEY}",
        routing_api_key=_ROUTING_TEST_API_KEY,
        routing_http_client=http_client,
    )
    assert db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0] == 0


def test_check_10_events_append_only(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    corr = _corr(db)
    _intro(db, corr, actor, chat, "place", "погреб")
    eid = int(db.execute("SELECT id FROM events LIMIT 1").fetchone()[0])
    with pytest.raises(sqlite3.Error, match="append-only"):
        db.execute("UPDATE events SET command = 'locate' WHERE id = ?", (eid,))
    with pytest.raises(sqlite3.Error, match="append-only"):
        db.execute("DELETE FROM events WHERE id = ?", (eid,))
