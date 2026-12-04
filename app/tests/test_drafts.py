"""Slice 4: drafts, continue, expire, move without draft."""

from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path

import pytest

from findable.drafts import (
    continue_draft,
    expire_drafts,
    mark_question_delivered,
)
from findable.store import (
    IncomingCommand,
    apply_commands,
    apply_schema,
    index_node,
    open_writer,
    reindex_all_nodes,
    render_command_replies,
)

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
TS = "2026-06-01T12:00:00Z"
TTL = 24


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
    *,
    sensitivity: str = "ordinary",
) -> int:
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_kind, canonical_name, sensitivity
        ) VALUES (?, ?, ?, 'locate', 'node_introduced', ?, ?, ?, ?, ?)
        """,
        (corr, actor, chat, TS, TS, kind, name, sensitivity),
    )
    eid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO nodes (
            kind, canonical_name, sensitivity, status,
            introduced_event_id, status_event_id
        ) VALUES (?, ?, ?, 'active', ?, ?)
        """,
        (kind, name, sensitivity, eid, eid),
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


@pytest.fixture
def db() -> sqlite3.Connection:
    with tempfile.NamedTemporaryFile(suffix=".db") as tmp:
        conn = open_writer(tmp.name)
        apply_schema(conn, SCHEMA)
        conn.execute(
            "INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at) "
            "VALUES ('human', 'u1', 'tester', ?)",
            (TS,),
        )
        actor = int(conn.execute("SELECT id FROM actors WHERE kind = 'human'").fetchone()[0])
        conn.execute(
            "INSERT INTO chats (telegram_chat_id, title, introduced_at) VALUES ('c1', 't', ?)",
            (TS,),
        )
        chat = int(conn.execute("SELECT id FROM chats").fetchone()[0])
        yield conn
        conn.close()


def test_which_node_candidate_heard_alias_on_assert(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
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

    cmd = IncomingCommand(
        command="assert",
        lookup=True,
        node_name="красная фомка",
        predicate="назначение",
        value="держатель",
    )
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m-fomka-1",
        commands=[cmd],
        command_cap=5,
        draft_ttl_hours=TTL,
    )
    assert out.draft_id is not None
    mark_question_delivered(db, int(out.outbox_id), "sent-fomka", "2026-06-01T13:00:00Z")
    continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m-fomka-2",
        reply_to_telegram_message_id="sent-fomka",
        choice="candidate",
        candidate_node_id=a,
    )

    stmt_events = db.execute(
        """
        SELECT heard_alias FROM events
        WHERE event_type = 'statement_set' AND heard_alias IS NOT NULL
        """
    ).fetchall()
    assert len(stmt_events) == 1
    assert str(stmt_events[0]["heard_alias"]) == "красная фомка"
    assert db.execute("SELECT COUNT(*) FROM node_aliases WHERE source = 'heard'").fetchone()[0] == 1
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'alias_added'").fetchone()[0]
        == 0
    )


def test_which_node_candidate_heard_alias_on_locate(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    dacha = _intro(db, corr, actor, chat, "place", "дача")
    pogreb = _intro(db, corr, actor, chat, "place", "погреб")
    garage = _intro(db, corr, actor, chat, "place", "гараж")
    _edge(db, corr, actor, chat, pogreb, dacha)
    _edge(db, corr, actor, chat, garage, dacha)
    a = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    b = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    _edge(db, corr, actor, chat, a, pogreb)
    _edge(db, corr, actor, chat, b, garage)
    _stmt(db, corr, actor, chat, a, "цвет", "красный")
    _stmt(db, corr, actor, chat, b, "масса", "2 кг")
    reindex_all_nodes(db)

    cmd = IncomingCommand(
        command="locate",
        lookup=True,
        relation="placed-in",
        parent_id=dacha,
        node_name="красная фомка",
        node_kind="thing",
    )
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m-fomka-loc-1",
        commands=[cmd],
        command_cap=5,
        draft_ttl_hours=TTL,
    )
    assert out.draft_id is not None
    mark_question_delivered(db, int(out.outbox_id), "sent-fomka-loc", "2026-06-01T13:00:00Z")
    continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m-fomka-loc-2",
        reply_to_telegram_message_id="sent-fomka-loc",
        choice="candidate",
        candidate_node_id=a,
    )

    edge_events = db.execute(
        """
        SELECT heard_alias FROM events
        WHERE event_type = 'edge_set' AND heard_alias IS NOT NULL
        """
    ).fetchall()
    assert len(edge_events) == 1
    assert str(edge_events[0]["heard_alias"]) == "красная фомка"
    assert db.execute("SELECT COUNT(*) FROM node_aliases WHERE source = 'heard'").fetchone()[0] == 1
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'alias_added'").fetchone()[0]
        == 0
    )


def test_which_node_assert(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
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

    cmd = IncomingCommand(
        command="assert",
        lookup=True,
        node_name="красная монтировка",
        predicate="назначение",
        value="держатель",
    )
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m1",
        commands=[cmd],
        command_cap=5,
        draft_ttl_hours=TTL,
    )
    assert out.draft_body is not None
    assert (
        "which_node"
        in (
            db.execute("SELECT question_kind FROM drafts WHERE id = ?", (out.draft_id,)).fetchone()[
                0
            ]
        )
    )
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'statement_set'").fetchone()[0]
        == 2
    )
    assert f"{TTL} часа" in out.draft_body

    mark_question_delivered(db, int(out.outbox_id), "sent-q", "2026-06-01T13:00:00Z")
    cont = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m2",
        reply_to_telegram_message_id="sent-q",
        choice="candidate",
        candidate_node_id=a,
    )
    assert cont.outcome == "applied"
    assert (
        db.execute("SELECT status FROM drafts WHERE id = ?", (out.draft_id,)).fetchone()[0]
        == "resolved"
    )
    ev = db.execute(
        "SELECT actor_id FROM events WHERE event_type = 'statement_set' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert int(ev[0]) == actor


def test_confirm_chain_no_stays_open(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "земля")
    reindex_all_nodes(db)
    cmd = IncomingCommand(
        command="locate",
        lookup=True,
        relation="placed-in",
        parent_id=root,
        ancestor_names=["участок", "сарай"],
        node_name="лопата",
        node_kind="thing",
    )
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="cn1",
        commands=[cmd],
        command_cap=5,
    )
    mark_question_delivered(db, int(out.outbox_id), "cn-s", TS)
    no = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="cn2",
        reply_to_telegram_message_id="cn-s",
        reply_text="нет",
    )
    assert no.outcome == "not_in_slice"
    assert (
        db.execute("SELECT status FROM drafts WHERE id = ?", (out.draft_id,)).fetchone()[0]
        == "open"
    )
    assert (
        db.execute("SELECT COUNT(*) FROM nodes WHERE canonical_name = 'лопата'").fetchone()[0] == 0
    )


def test_confirm_chain_yes(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "земля")
    reindex_all_nodes(db)
    cmd = IncomingCommand(
        command="locate",
        lookup=True,
        relation="placed-in",
        parent_id=root,
        ancestor_names=["участок", "сарай"],
        node_name="лопата",
        node_kind="thing",
    )
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="c1",
        commands=[cmd],
        command_cap=5,
    )
    assert out.draft_id
    mark_question_delivered(db, int(out.outbox_id), "s1", TS)
    yes = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="c2",
        reply_to_telegram_message_id="s1",
        reply_text="да",
    )
    assert yes.outcome == "applied"
    assert db.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] >= 4


def test_confirm_personal_secret_payload(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    _corr(db)
    cmds = [
        IncomingCommand(
            command="assert",
            sensitivity="personal",
            node_name="тётя Лена",
            node_kind="person",
            predicate="день рождения",
            value="3 марта",
        ),
        IncomingCommand(
            command="assert",
            sensitivity="secret",
            secret_kind="password",
            predicate="x",
            value="y",
        ),
    ]
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="p1",
        commands=cmds,
        command_cap=5,
    )
    payload = json.loads(
        db.execute("SELECT payload_json FROM drafts WHERE id = ?", (out.draft_id,)).fetchone()[0]
    )
    assert "password" not in json.dumps(payload)
    assert out.draft_body and "<secret-value>" not in out.draft_body


def test_retire_children_vme_ste(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "дом")
    parent = _intro(db, corr, actor, chat, "place", "шкаф")
    child = _intro(db, corr, actor, chat, "thing", "чаша")
    _edge(db, corr, actor, chat, parent, root)
    _edge(db, corr, actor, chat, child, parent)
    reindex_all_nodes(db)
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="r1",
        commands=[IncomingCommand(command="retire", node_id=parent)],
        command_cap=5,
    )
    assert out.draft_id
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_retired'").fetchone()[0]
        == 0
    )
    mark_question_delivered(db, int(out.outbox_id), "rs", TS)
    cont = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="r2",
        reply_to_telegram_message_id="rs",
        reply_text="вместе",
    )
    assert cont.outcome == "applied"
    assert (
        db.execute("SELECT status FROM drafts WHERE id = ?", (out.draft_id,)).fetchone()[0]
        == "resolved"
    )
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_retired'").fetchone()[0]
        == 2
    )


def test_non_reply_leaves_draft(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "дом")
    a = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    b = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    _edge(db, corr, actor, chat, a, root)
    _edge(db, corr, actor, chat, b, root)
    reindex_all_nodes(db)
    draft = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="n1",
        commands=[
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка",
                predicate="p",
                value="v",
            )
        ],
        command_cap=5,
    )
    apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="n2",
        commands=[IncomingCommand(command="find", node_name="дом")],
        command_cap=5,
    )
    assert (
        db.execute("SELECT status FROM drafts WHERE id = ?", (draft.draft_id,)).fetchone()[0]
        == "open"
    )


def test_cancel_and_expire(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "дом")
    a = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    b = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    _edge(db, corr, actor, chat, a, root)
    _edge(db, corr, actor, chat, b, root)
    reindex_all_nodes(db)
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="x1",
        commands=[
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка",
                predicate="p",
                value="v",
            )
        ],
        command_cap=5,
    )
    mark_question_delivered(db, int(out.outbox_id), "sx", TS)
    c1 = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="x2",
        reply_to_telegram_message_id="sx",
        reply_text="отмена",
    )
    assert c1.outcome == "applied"
    assert (
        db.execute("SELECT COUNT(*) FROM ops_events WHERE kind = 'draft_cancelled'").fetchone()[0]
        == 1
    )
    out2 = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="x3",
        commands=[
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка",
                predicate="p2",
                value="v2",
            )
        ],
        command_cap=5,
    )
    mark_question_delivered(db, int(out2.outbox_id), "sx2", TS)
    c2 = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="en",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="x4",
        reply_to_telegram_message_id="sx2",
        choice="cancel",
    )
    assert c2.outcome == "applied"
    cancel_alone = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="x5",
        commands=[IncomingCommand(command="cancel")],
        command_cap=5,
    )
    assert "Отменять нечего" in render_command_replies(db, cancel_alone.results, "ru")

    out3 = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="x6",
        commands=[
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка",
                predicate="p3",
                value="v3",
            )
        ],
        command_cap=5,
    )
    exp = db.execute("SELECT expires_at FROM drafts WHERE id = ?", (out3.draft_id,)).fetchone()[0]
    expire_drafts(db, exp)
    assert (
        db.execute("SELECT status FROM drafts WHERE id = ?", (out3.draft_id,)).fetchone()[0]
        == "expired"
    )
    assert (
        db.execute("SELECT COUNT(*) FROM ops_events WHERE kind = 'draft_expired'").fetchone()[0]
        >= 1
    )
    mark_question_delivered(db, int(out3.outbox_id), "sx3", TS)
    stale = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="x7",
        reply_to_telegram_message_id="sx3",
        reply_text="да",
    )
    assert stale.outcome == "stale"
    assert (
        db.execute(
            "SELECT COUNT(*) FROM events WHERE event_type = 'statement_set' AND statement_predicate = 'p3'"
        ).fetchone()[0]
        == 0
    )


def test_events_append_only(db: sqlite3.Connection) -> None:
    actor = int(db.execute("SELECT id FROM actors WHERE kind = 'human'").fetchone()[0])
    chat = int(db.execute("SELECT id FROM chats").fetchone()[0])
    corr = _corr(db)
    db.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_kind, canonical_name, sensitivity
        ) VALUES (?, ?, ?, 'locate', 'node_introduced', ?, ?, 'place', 'x', 'ordinary')
        """,
        (corr, actor, chat, TS, TS),
    )
    with pytest.raises(sqlite3.Error):
        db.execute("UPDATE events SET canonical_name = 'y' WHERE id = 1")
    with pytest.raises(sqlite3.Error):
        db.execute("DELETE FROM events WHERE id = 1")


def test_locate_move_and_cycle(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    dacha = _intro(db, corr, actor, chat, "place", "дача")
    pogreb = _intro(db, corr, actor, chat, "place", "погреб")
    garage = _intro(db, corr, actor, chat, "place", "гараж")
    mount = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    nozzle = _intro(db, corr, actor, chat, "thing", "насадка")
    _edge(db, corr, actor, chat, pogreb, dacha)
    _edge(db, corr, actor, chat, mount, pogreb)
    _edge(db, corr, actor, chat, nozzle, mount)
    reindex_all_nodes(db)
    move = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="mv1",
        commands=[
            IncomingCommand(
                command="locate",
                lookup=True,
                relation="placed-in",
                parent_id=garage,
                node_name="красная монтировка",
                node_kind="thing",
            )
        ],
        command_cap=5,
    )
    assert move.draft_id is None
    assert db.execute(
        "SELECT COUNT(*) FROM events WHERE event_type = 'edge_set' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    row = db.execute(
        "SELECT 1 FROM closure WHERE ancestor_id = ? AND descendant_id = ?",
        (garage, nozzle),
    ).fetchone()
    assert row is not None
    bad = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="mv2",
        commands=[
            IncomingCommand(
                command="locate",
                lookup=True,
                relation="placed-in",
                parent_id=nozzle,
                node_name="красная монтировка",
                node_kind="thing",
            )
        ],
        command_cap=5,
    )
    assert bad.results[0].outcome == "rejected"
    assert bad.results[0].reason == "cycle"


def test_restore_parent_opens_without_restore_event(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "дом")
    workbench = _intro(db, corr, actor, chat, "place", "верстак")
    keys = _intro(db, corr, actor, chat, "thing", "набор ключей")
    _edge(db, corr, actor, chat, keys, workbench)
    _edge(db, corr, actor, chat, workbench, root)
    db.execute("UPDATE nodes SET status = 'retired' WHERE id IN (?, ?)", (workbench, keys))
    reindex_all_nodes(db)
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="kp1",
        commands=[IncomingCommand(command="restore", node_id=keys)],
        command_cap=5,
    )
    assert out.draft_id
    kind = db.execute("SELECT question_kind FROM drafts WHERE id = ?", (out.draft_id,)).fetchone()[
        0
    ]
    assert kind == "restore_parent"
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_restored'").fetchone()[0]
        == 0
    )


def test_fork_reply_replaces_waiting_outbox(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "дом")
    a = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    b = _intro(db, corr, actor, chat, "thing", "красная монтировка")
    _edge(db, corr, actor, chat, a, root)
    _edge(db, corr, actor, chat, b, root)
    reindex_all_nodes(db)
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="fk1",
        commands=[
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка",
                predicate="p",
                value="v",
            )
        ],
        command_cap=5,
    )
    draft_id = out.draft_id
    mark_question_delivered(db, int(out.outbox_id), "fk-sent-1", TS)
    fork = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="fk2",
        reply_to_telegram_message_id="fk-sent-1",
        reply_text="личное",
        commands=[
            IncomingCommand(
                command="assert",
                sensitivity="personal",
                node_name="тётя Лена",
                node_kind="person",
                predicate="день рождения",
                value="3 марта",
            )
        ],
    )
    assert fork.outcome == "applied"
    assert fork.draft_id == draft_id
    assert (
        db.execute("SELECT question_kind FROM drafts WHERE id = ?", (draft_id,)).fetchone()[0]
        == "confirm_personal"
    )
    assert db.execute("SELECT status FROM drafts WHERE id = ?", (draft_id,)).fetchone()[0] == "open"
    new_outbox = int(
        db.execute("SELECT current_outbox_id FROM drafts WHERE id = ?", (draft_id,)).fetchone()[0]
    )
    mark_question_delivered(db, new_outbox, "fk-sent-2", TS)
    stale = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="fk3",
        reply_to_telegram_message_id="fk-sent-1",
        reply_text="да",
    )
    assert stale.outcome == "replaced"
    assert (
        db.execute("SELECT COUNT(*) FROM nodes WHERE canonical_name = 'тётя Лена'").fetchone()[0]
        == 0
    )


def test_parent_conflict_move(db: sqlite3.Connection) -> None:
    actor, chat = 2, 1
    corr = _corr(db)
    root = _intro(db, corr, actor, chat, "place", "дом")
    klad = _intro(db, corr, actor, chat, "place", "кладовка")
    korpus = _intro(db, corr, actor, chat, "place", "корпус")
    kabinet = _intro(db, corr, actor, chat, "place", "кабинет")
    _edge(db, corr, actor, chat, klad, root)
    _edge(db, corr, actor, chat, korpus, klad)
    _edge(db, corr, actor, chat, kabinet, root)
    reindex_all_nodes(db)
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="pc1",
        commands=[
            IncomingCommand(
                command="locate",
                lookup=True,
                relation="placed-in",
                parent_id=korpus,
                ancestor_names=["кабинет"],
                node_name="диск",
                node_kind="thing",
            )
        ],
        command_cap=5,
    )
    assert out.draft_id
    assert "корпус" in (out.draft_body or "")
    assert db.execute("SELECT COUNT(*) FROM nodes WHERE canonical_name = 'диск'").fetchone()[0] == 0
    mark_question_delivered(db, int(out.outbox_id), "pc-s", TS)
    done = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="pc2",
        reply_to_telegram_message_id="pc-s",
        choice="move",
    )
    assert done.outcome == "applied"
    assert db.execute("SELECT COUNT(*) FROM nodes WHERE canonical_name = 'диск'").fetchone()[0] == 1
