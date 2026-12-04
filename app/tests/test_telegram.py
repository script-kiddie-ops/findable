"""Slice 7: poll_once, flush_outbox, stand-in transport."""

from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path

import pytest

from findable.drafts import expire_drafts
from findable.store import (
    IncomingCommand,
    apply_schema,
    index_node,
    open_writer,
    reindex_all_nodes,
)
from findable.telegram import (
    StandInTransport,
    TelegramUpdate,
    flush_outbox,
    open_transport,
    poll_once,
)

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
TS = "2026-06-01T12:00:00Z"
TS_LATER = "2026-06-01T12:00:01Z"
SECRET = "<secret-value>"
UTTERANCE_WORKED = "положил изоленту в погреб"


@pytest.fixture
def db() -> sqlite3.Connection:
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        conn = open_writer(tmp.name)
        apply_schema(conn, SCHEMA)
        yield conn
        conn.close()


def _corr(conn: sqlite3.Connection) -> int:
    conn.execute("INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)", (TS,))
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
        (corr, actor, chat, TS, TS, kind, name),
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
        (corr, actor, chat, TS, TS, child, parent),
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


def _stmt(
    conn: sqlite3.Connection, corr: int, actor: int, chat: int, subj: int, pred: str, val: str
) -> None:
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_id, statement_predicate, statement_value, sensitivity
        ) VALUES (?, ?, ?, 'assert', 'statement_set', ?, ?, ?, ?, ?, 'ordinary')
        """,
        (corr, actor, chat, TS, TS, subj, pred, val),
    )
    eid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO statements (
            subject_node_id, predicate, value, sensitivity, status, event_id
        ) VALUES (?, ?, ?, 'ordinary', 'active', ?)
        """,
        (subj, pred, val, eid),
    )
    from findable.store import index_statement

    index_statement(conn, subj, pred)


def _seed_actor_chat(conn: sqlite3.Connection) -> tuple[int, int]:
    conn.execute(
        """
        INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at)
        VALUES ('human', '501', 'Аня', ?)
        """,
        (TS,),
    )
    actor = int(conn.execute("SELECT id FROM actors WHERE telegram_user_id = '501'").fetchone()[0])
    conn.execute(
        """
        INSERT INTO chats (telegram_chat_id, title, introduced_at)
        VALUES ('1001', 'Дом', ?)
        """,
        (TS,),
    )
    chat = int(conn.execute("SELECT id FROM chats WHERE telegram_chat_id = '1001'").fetchone()[0])
    return actor, chat


def _seed_pogreb(conn: sqlite3.Connection, actor: int, chat: int) -> tuple[int, int]:
    corr = _corr(conn)
    dacha = _intro(conn, corr, actor, chat, "place", "дача")
    pogreb = _intro(conn, corr, actor, chat, "place", "погреб")
    _edge(conn, corr, actor, chat, pogreb, dacha)
    return dacha, pogreb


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
        rows = conn.execute(sql).fetchall()
        for row in rows:
            for val in row:
                if val is not None and needle in str(val):
                    raise AssertionError(f"found {needle!r} in {table}")


def test_worked_poll_and_flush(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    _, pogreb = _seed_pogreb(db, actor, chat)
    cmd = IncomingCommand(
        command="locate",
        relation="placed-in",
        parent_id=pogreb,
        ancestors=[],
        node_name="изолента",
        node_kind="thing",
    )
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=10,
                telegram_chat_id="1001",
                chat_title="Дом",
                telegram_user_id="501",
                display_name="Аня",
                telegram_message_id="7",
                text=UTTERANCE_WORKED,
                commands=(cmd,),
            )
        ]
    )
    res = poll_once(
        db,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    assert res.error is None
    assert res.next_offset == 11
    body = db.execute("SELECT body FROM outbox LIMIT 1").fetchone()[0]
    flush_outbox(db, transport, now=TS)
    assert len(transport.sent) == 1
    assert transport.sent[0] == ("1001", str(body), "7")
    flush_outbox(db, transport, now=TS)
    assert len(transport.sent) == 1
    _text_absent(db, UTTERANCE_WORKED)


def test_flush_retry_backoff(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    _, pogreb = _seed_pogreb(db, actor, chat)
    cmd = IncomingCommand(
        command="locate",
        relation="placed-in",
        parent_id=pogreb,
        ancestors=[],
        node_name="лента",
        node_kind="thing",
    )
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=1,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="m1",
                commands=(cmd,),
            )
        ],
        fail_remaining=8,
    )
    poll_once(
        db,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    flush_outbox(db, transport, now=TS)
    row = db.execute("SELECT attempt_count, delivered_at, next_attempt_at FROM outbox").fetchone()
    assert int(row["attempt_count"]) == 1
    assert row["delivered_at"] is None
    assert row["next_attempt_at"] == "2026-06-01T12:00:01Z"
    transport.sent.clear()
    flush_outbox(db, transport, now=TS)
    assert transport.sent == []
    transport.fail_remaining = 0
    flush_outbox(db, transport, now="2026-06-01T12:00:01Z")
    assert len(transport.sent) == 1
    row2 = db.execute("SELECT attempt_count, sent_telegram_message_id FROM outbox").fetchone()
    assert int(row2["attempt_count"]) == 2
    assert row2["sent_telegram_message_id"] is not None

    transport_fail = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=1,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="m2",
                commands=(cmd,),
            )
        ],
        fail_remaining=8,
    )
    poll_once(
        db,
        transport_fail,
        offset=2,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    for _ in range(8):
        flush_outbox(db, transport_fail, now="2026-06-01T14:00:00Z")
    assert transport_fail.sent == []
    flush_outbox(db, transport_fail, now="2026-06-01T15:00:00Z")
    assert transport_fail.sent == []


def test_allowlist_duplicate_and_foreign_chat(db: sqlite3.Connection) -> None:
    empty = poll_once(
        db,
        StandInTransport(),
        offset=3,
        allowed_chat_ids=[],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    assert empty.error == "empty_allowlist"
    assert empty.next_offset == 3
    assert db.execute("SELECT COUNT(*) FROM inbound_messages").fetchone()[0] == 0

    actor, chat = _seed_actor_chat(db)
    _, pogreb = _seed_pogreb(db, actor, chat)
    cmd = IncomingCommand(
        command="locate",
        relation="placed-in",
        parent_id=pogreb,
        ancestors=[],
        node_name="изолента",
        node_kind="thing",
    )
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=10,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="7",
                text=UTTERANCE_WORKED,
                commands=(cmd,),
            ),
            TelegramUpdate(
                update_id=11,
                telegram_chat_id="2002",
                telegram_user_id="9",
                telegram_message_id="99",
                text="чужой",
                commands=(cmd,),
            ),
        ]
    )
    first = poll_once(
        db,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    assert first.next_offset == 12
    _text_absent(db, "чужой")
    assert (
        db.execute("SELECT COUNT(*) FROM chats WHERE telegram_chat_id = '2002'").fetchone()[0] == 0
    )
    inbound_before = db.execute("SELECT COUNT(*) FROM inbound_messages").fetchone()[0]
    outbox_before = db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
    dup = poll_once(
        db,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=12,
                    telegram_chat_id="1001",
                    telegram_user_id="501",
                    telegram_message_id="7",
                    text=UTTERANCE_WORKED,
                    commands=(cmd,),
                )
            ]
        ),
        offset=12,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS_LATER,
    )
    assert dup.next_offset == 13
    assert db.execute("SELECT COUNT(*) FROM inbound_messages").fetchone()[0] == inbound_before
    assert db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0] == outbox_before
    again = poll_once(
        db,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=20,
                    telegram_chat_id="2002",
                    telegram_user_id="9",
                    telegram_message_id="100",
                    text="чужой2",
                    commands=(cmd,),
                )
            ]
        ),
        offset=20,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    assert again.next_offset == 21
    assert (
        db.execute("SELECT COUNT(*) FROM chats WHERE telegram_chat_id = '2002'").fetchone()[0] == 0
    )


def test_update_id_order(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    _, pogreb = _seed_pogreb(db, actor, chat)
    cmd = IncomingCommand(
        command="locate",
        relation="placed-in",
        parent_id=pogreb,
        ancestors=[],
        node_name="болт",
        node_kind="thing",
    )
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=12,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="b2",
                commands=(cmd,),
            ),
            TelegramUpdate(
                update_id=11,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="b1",
                commands=(cmd,),
            ),
        ]
    )
    res = poll_once(
        db,
        transport,
        offset=11,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    assert res.next_offset == 13
    first = db.execute(
        "SELECT telegram_message_id FROM inbound_messages ORDER BY id LIMIT 1"
    ).fetchone()[0]
    assert str(first) == "b1"


def test_secret_refusal_ops_event(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    _, pogreb = _seed_pogreb(db, actor, chat)
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=1,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="sec1",
                commands=(
                    IncomingCommand(
                        command="locate",
                        relation="placed-in",
                        parent_id=pogreb,
                        ancestors=[],
                        node_name="крючок",
                        node_kind="thing",
                    ),
                    IncomingCommand(
                        command="assert",
                        sensitivity="secret",
                        secret_kind="password",
                        value=SECRET,
                    ),
                ),
            )
        ]
    )
    poll_once(
        db,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    ops = db.execute("SELECT kind, detail_json FROM ops_events").fetchone()
    assert ops is not None
    assert str(ops["kind"]) == "secret_refusal"
    assert json.loads(str(ops["detail_json"])) == {"secret_kind": "password"}
    body = str(db.execute("SELECT body FROM outbox").fetchone()[0])
    assert "пароль не сохраняю." in body
    assert SECRET not in body
    _text_absent(db, SECRET)

    db2 = open_writer(":memory:")
    apply_schema(db2, SCHEMA)
    actor2, chat2 = _seed_actor_chat(db2)
    _, pogreb2 = _seed_pogreb(db2, actor2, chat2)
    poll_once(
        db2,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=1,
                    telegram_chat_id="1001",
                    telegram_user_id="501",
                    telegram_message_id="sec-en",
                    commands=(
                        IncomingCommand(
                            command="locate",
                            relation="placed-in",
                            parent_id=pogreb2,
                            ancestors=[],
                            node_name="hook",
                            node_kind="thing",
                        ),
                        IncomingCommand(
                            command="assert",
                            sensitivity="secret",
                            secret_kind="password",
                            value=SECRET,
                        ),
                    ),
                )
            ]
        ),
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="en",
        observed_at=TS,
        received_at=TS,
    )
    en_body = str(db2.execute("SELECT body FROM outbox").fetchone()[0])
    assert "I don't keep a password." in en_body
    db2.close()


def _seed_montirovka(db: sqlite3.Connection, actor: int, chat: int) -> None:
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "дом")
    a = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    b = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    _edge(db, corr, actor, chat, a, root)
    garage = _intro(db, corr, actor, chat, "place", "гараж")
    _edge(db, corr, actor, chat, b, garage)
    _stmt(db, corr, actor, chat, a, "цвет", "красный")
    _stmt(db, corr, actor, chat, b, "масса", "2 кг")
    reindex_all_nodes(db)


def test_which_node_body_and_expiry(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    _seed_montirovka(db, actor, chat)
    cmd = IncomingCommand(
        command="assert",
        lookup=True,
        node_name="красная фомка",
        predicate="назначение",
        value="держатель",
    )
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=1,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="q1",
                commands=(cmd,),
            )
        ]
    )
    poll_once(
        db,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
        draft_ttl_hours=24,
    )
    body = str(db.execute("SELECT body FROM outbox").fetchone()[0])
    assert "24 часа" in body
    delivered_at = "2026-06-01T13:00:00Z"
    flush_outbox(db, transport, now=delivered_at)
    assert transport.sent[0][1] == body
    exp = db.execute("SELECT expires_at FROM drafts WHERE status = 'open'").fetchone()[0]
    assert str(exp) == "2026-06-02T13:00:00Z"

    db_en = open_writer(":memory:")
    apply_schema(db_en, SCHEMA)
    actor_e, chat_e = _seed_actor_chat(db_en)
    _seed_montirovka(db_en, actor_e, chat_e)
    poll_once(
        db_en,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=1,
                    telegram_chat_id="1001",
                    telegram_user_id="501",
                    telegram_message_id="q-en",
                    commands=(
                        IncomingCommand(
                            command="assert",
                            lookup=True,
                            node_name="красная фомка",
                            predicate="purpose",
                            value="holder",
                        ),
                    ),
                )
            ]
        ),
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="en",
        observed_at=TS,
        received_at=TS,
        draft_ttl_hours=24,
    )
    en_body = str(db_en.execute("SELECT body FROM outbox").fetchone()[0])
    assert "24 hours" in en_body
    db_en.close()


def test_stale_reply_after_expire(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    _seed_montirovka(db, actor, chat)
    cmd = IncomingCommand(
        command="assert",
        lookup=True,
        node_name="красная фомка",
        predicate="назначение",
        value="держатель",
    )
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=1,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="open-q",
                commands=(cmd,),
            )
        ]
    )
    poll_once(
        db,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    outbox_id = int(db.execute("SELECT id FROM outbox").fetchone()[0])
    flush_outbox(db, transport, now="2026-06-01T13:00:00Z")
    sent = db.execute(
        "SELECT sent_telegram_message_id FROM outbox WHERE id = ?", (outbox_id,)
    ).fetchone()[0]
    expire_drafts(db, "2026-06-03T00:00:00Z")
    node_a = int(
        db.execute(
            "SELECT id FROM nodes WHERE canonical_name = 'красная монтировка' ORDER BY id LIMIT 1"
        ).fetchone()[0]
    )
    events_before = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    reply_text = "ответ про держатель"
    poll_once(
        db,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=2,
                    telegram_chat_id="1001",
                    telegram_user_id="501",
                    telegram_message_id="stale-reply",
                    text=reply_text,
                    reply_to=str(sent),
                    choice="candidate",
                    candidate_node_id=node_a,
                )
            ]
        ),
        offset=2,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    stale_body = str(db.execute("SELECT body FROM outbox ORDER BY id DESC LIMIT 1").fetchone()[0])
    assert "срок ответа вышел" in stale_body
    _text_absent(db, reply_text)
    events_after = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    assert events_after == events_before


def test_empty_commands_inbound_only(db: sqlite3.Connection) -> None:
    _seed_actor_chat(db)
    transport = StandInTransport(
        updates=[
            TelegramUpdate(
                update_id=5,
                telegram_chat_id="1001",
                telegram_user_id="501",
                telegram_message_id="silent",
                text="привет мир",
            )
        ]
    )
    poll_once(
        db,
        transport,
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    assert db.execute("SELECT COUNT(*) FROM inbound_messages").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0] == 0
    _text_absent(db, "привет мир")


def test_open_transport_token_missing(tmp_path: Path) -> None:
    missing = tmp_path / "no_token"
    result = open_transport(missing)
    assert result == "token_missing"
    transport = StandInTransport()
    poll_once(
        open_writer(":memory:"),
        transport,
        offset=0,
        allowed_chat_ids=["1"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    assert transport.sent == []


def test_events_append_only(db: sqlite3.Connection) -> None:
    actor, chat = _seed_actor_chat(db)
    _, pogreb = _seed_pogreb(db, actor, chat)
    poll_once(
        db,
        StandInTransport(
            updates=[
                TelegramUpdate(
                    update_id=1,
                    telegram_chat_id="1001",
                    telegram_user_id="501",
                    telegram_message_id="ev",
                    commands=(
                        IncomingCommand(
                            command="locate",
                            relation="placed-in",
                            parent_id=pogreb,
                            ancestors=[],
                            node_name="гайка",
                            node_kind="thing",
                        ),
                    ),
                )
            ]
        ),
        offset=0,
        allowed_chat_ids=["1001"],
        interface_language="ru",
        observed_at=TS,
        received_at=TS,
    )
    with pytest.raises(sqlite3.Error, match="append-only"):
        db.execute("UPDATE events SET command = 'locate' WHERE id = 1")
    with pytest.raises(sqlite3.Error, match="append-only"):
        db.execute("DELETE FROM events WHERE id = 1")
