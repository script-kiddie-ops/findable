"""Slice 2: assert, batch apply_commands, render_command_replies."""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

import pytest

from findable.store import (
    ApplyCommandsResult,
    IncomingCommand,
    apply_commands,
    apply_schema,
    open_writer,
    reindex_all_nodes,
    render_command_replies,
)

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
TS = "2026-06-01T12:00:00Z"
SECRET_PLACEHOLDER = "<secret-value>"
MSG_WORKED = "42"


def _insert_introduced(
    conn: sqlite3.Connection,
    corr_id: int,
    actor_id: int,
    chat_id: int,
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
        (corr_id, actor_id, chat_id, TS, TS, kind, name),
    )
    event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO nodes (
            kind, canonical_name, sensitivity, status,
            introduced_event_id, status_event_id
        ) VALUES (?, ?, 'ordinary', 'active', ?, ?)
        """,
        (kind, name, event_id, event_id),
    )
    return int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])


def _insert_edge(
    conn: sqlite3.Connection,
    corr_id: int,
    actor_id: int,
    chat_id: int,
    child_id: int,
    parent_id: int,
) -> None:
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_id, parent_node_id, relation
        ) VALUES (?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, 'placed-in')
        """,
        (corr_id, actor_id, chat_id, TS, TS, child_id, parent_id),
    )
    edge_event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
        VALUES (?, ?, 'placed-in', ?, NULL)
        """,
        (child_id, parent_id, edge_event_id),
    )


def _add_closure_self(conn: sqlite3.Connection, node_id: int) -> None:
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
        (node_id, node_id),
    )


def _add_closure_link(
    conn: sqlite3.Connection, ancestor_id: int, descendant_id: int, depth: int
) -> None:
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, ?)",
        (ancestor_id, descendant_id, depth),
    )


def _seed_dacha_fixture(
    conn: sqlite3.Connection, actor_id: int, chat_id: int
) -> tuple[int, int, int]:
    conn.execute(
        "INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at) "
        "VALUES ('human', '1', 'tester', ?)",
        (TS,),
    )
    conn.execute(
        "INSERT INTO chats (telegram_chat_id, title, introduced_at) VALUES ('1', 't', ?)",
        (TS,),
    )
    conn.execute(
        "INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)",
        (TS,),
    )
    corr_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])

    dacha_id = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "дача")
    pogreb_id = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "погреб")
    _insert_edge(conn, corr_id, actor_id, chat_id, pogreb_id, dacha_id)
    crowbar_id = _insert_introduced(conn, corr_id, actor_id, chat_id, "thing", "красная монтировка")
    _insert_edge(conn, corr_id, actor_id, chat_id, crowbar_id, pogreb_id)

    for nid in (dacha_id, pogreb_id, crowbar_id):
        _add_closure_self(conn, nid)
    _add_closure_link(conn, dacha_id, pogreb_id, 1)
    _add_closure_link(conn, pogreb_id, crowbar_id, 1)
    _add_closure_link(conn, dacha_id, crowbar_id, 2)

    reindex_all_nodes(conn)

    return dacha_id, pogreb_id, crowbar_id


@pytest.fixture
def dacha_db():
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        path = Path(tmp.name)
        conn = open_writer(path)
        apply_schema(conn, SCHEMA)
        actor_id = 2
        chat_id = 1
        dacha_id, pogreb_id, crowbar_id = _seed_dacha_fixture(conn, actor_id, chat_id)
        conn.commit()
        yield conn, actor_id, chat_id, dacha_id, pogreb_id, crowbar_id
        conn.close()


def _batch(
    db,
    *,
    msg_id: str = MSG_WORKED,
    lang: str = "ru",
    commands: list[IncomingCommand],
) -> ApplyCommandsResult:
    conn, actor_id, chat_id, *_ = db
    return apply_commands(
        conn,
        actor_id=actor_id,
        chat_id=chat_id,
        interface_language=lang,
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id=msg_id,
        commands=commands,
        command_cap=5,
    )


def _worked_commands(db) -> list[IncomingCommand]:
    _, _, _, dacha_id, pogreb_id, crowbar_id = db
    return [
        IncomingCommand(
            command="assert",
            node_id=crowbar_id,
            predicate="производитель",
            value="Milwaukee",
            ancestors=[dacha_id],
        ),
        IncomingCommand(
            command="locate",
            relation="placed-in",
            parent_id=pogreb_id,
            ancestors=[dacha_id],
            node_name="изолента",
            node_kind="thing",
        ),
        IncomingCommand(
            command="assert",
            sensitivity="secret",
            secret_kind="password",
            value=SECRET_PLACEHOLDER,
        ),
    ]


_TABLE_COUNT_SQL = {
    "inbound_messages": "SELECT COUNT(*) FROM inbound_messages",
    "correlations": "SELECT COUNT(*) FROM correlations",
    "events": "SELECT COUNT(*) FROM events",
    "statements": "SELECT COUNT(*) FROM statements",
    "nodes": "SELECT COUNT(*) FROM nodes",
}

_TABLE_SELECT_ALL = (
    "SELECT * FROM schema_meta",
    "SELECT * FROM actors",
    "SELECT * FROM chats",
    "SELECT * FROM inbound_messages",
    "SELECT * FROM correlations",
    "SELECT * FROM events",
    "SELECT * FROM nodes",
    "SELECT * FROM node_aliases",
    "SELECT * FROM edges",
    "SELECT * FROM closure",
    "SELECT * FROM statements",
    "SELECT * FROM catalog_node_kinds",
    "SELECT * FROM catalog_relations",
    "SELECT * FROM catalog_commands",
    "SELECT * FROM catalog_event_types",
    "SELECT * FROM catalog_sensitivity",
)


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(_TABLE_COUNT_SQL[table]).fetchone()[0])


def _table_dump(conn: sqlite3.Connection) -> str:
    parts: list[str] = []
    for sql in _TABLE_SELECT_ALL:
        for row in conn.execute(sql):
            parts.append(str(row))
    return "\n".join(parts)


def test_worked_call(dacha_db) -> None:
    conn = dacha_db[0]
    _, _, _, _, _, crowbar_id = dacha_db
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    out = _batch(dacha_db, commands=_worked_commands(dacha_db))
    assert out.batch_outcome == "applied"
    assert len(out.results) == 3
    assert [r.outcome for r in out.results] == ["recorded", "recorded", "refused"]

    assert conn.execute("SELECT COUNT(*) FROM inbound_messages").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM correlations").fetchone()[0] == 2
    new_events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] - events_before
    assert new_events == 3
    assert (
        conn.execute("SELECT COUNT(*) FROM events WHERE event_type = 'statement_set'").fetchone()[0]
        == 1
    )
    stmt = conn.execute(
        """
        SELECT value, status FROM statements
        WHERE subject_node_id = ? AND predicate = 'производитель'
        """,
        (crowbar_id,),
    ).fetchone()
    assert stmt is not None and stmt["value"] == "Milwaukee" and stmt["status"] == "active"
    assert SECRET_PLACEHOLDER not in _table_dump(conn)

    ru = render_command_replies(conn, out.results, "ru")
    assert ru == (
        "Записал: у «красная монтировка» производитель — Milwaukee.\n"
        "Завёл «изолента».\n"
        "Записал: изолента лежит в погреб. Путь: погреб, дача.\n"
        "пароль не сохраняю."
    )
    en = render_command_replies(conn, out.results, "en")
    assert en == (
        'Recorded: "красная монтировка", производитель — Milwaukee.\n'
        'Added "изолента".\n'
        "Recorded: изолента is in погреб. Path: погреб, дача.\n"
        "I don't keep a password."
    )
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM edges WHERE child_node_id = ?", (crowbar_id,)
        ).fetchone()[0]
        == 1
    )


def test_unchanged_assert(dacha_db) -> None:
    conn = dacha_db[0]
    _, _, _, dacha_id, _, crowbar_id = dacha_db
    _batch(dacha_db, commands=_worked_commands(dacha_db))
    events_after_worked = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    cmds = [
        IncomingCommand(
            command="assert",
            node_id=crowbar_id,
            predicate="производитель",
            value="Milwaukee",
            ancestors=[dacha_id],
        )
    ]
    out = _batch(dacha_db, msg_id="44", commands=cmds)
    assert out.results[0].outcome == "unchanged"
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_after_worked
    ru = render_command_replies(conn, out.results, "ru")
    assert ru == "Уже записал: у «красная монтировка» производитель — Milwaukee."
    en = render_command_replies(conn, out.results, "en")
    assert en == 'Already recorded: "красная монтировка", производитель — Milwaukee.'


def test_assert_new_value(dacha_db) -> None:
    conn = dacha_db[0]
    _, _, _, dacha_id, _, crowbar_id = dacha_db
    _batch(dacha_db, commands=_worked_commands(dacha_db))
    assert (
        conn.execute("SELECT COUNT(*) FROM events WHERE event_type = 'statement_set'").fetchone()[0]
        == 1
    )

    out = _batch(
        dacha_db,
        msg_id="45",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=crowbar_id,
                predicate="производитель",
                value="Bosch",
                ancestors=[dacha_id],
            )
        ],
    )
    assert out.results[0].outcome == "recorded"
    assert (
        conn.execute("SELECT COUNT(*) FROM events WHERE event_type = 'statement_set'").fetchone()[0]
        == 2
    )
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM statements WHERE subject_node_id = ?", (crowbar_id,)
        ).fetchone()[0]
        == 1
    )
    assert (
        conn.execute(
            "SELECT value FROM statements WHERE subject_node_id = ? AND predicate = ?",
            (crowbar_id, "производитель"),
        ).fetchone()[0]
        == "Bosch"
    )


def test_duplicate_message(dacha_db) -> None:
    conn = dacha_db[0]
    _batch(dacha_db, commands=_worked_commands(dacha_db))
    snap = {
        t: _count(conn, t)
        for t in (
            "inbound_messages",
            "correlations",
            "events",
            "statements",
            "nodes",
        )
    }
    out = _batch(dacha_db, msg_id=MSG_WORKED, commands=_worked_commands(dacha_db))
    assert out.batch_outcome == "duplicate"
    for t, n in snap.items():
        assert _count(conn, t) == n


def test_over_cap_and_empty(dacha_db) -> None:
    conn, actor_id, chat_id, dacha_id, pogreb_id, crowbar_id = dacha_db
    snap = {name: _count(conn, name) for name in ("inbound_messages", "events", "statements")}
    six = [
        IncomingCommand(
            command="assert",
            node_id=crowbar_id,
            predicate="п",
            value="v",
            ancestors=[],
        )
    ] * 6
    over = apply_commands(
        conn,
        actor_id=actor_id,
        chat_id=chat_id,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="cap",
        commands=six,
        command_cap=5,
    )
    assert over.batch_outcome == "over_cap"
    empty = apply_commands(
        conn,
        actor_id=actor_id,
        chat_id=chat_id,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="empty",
        commands=[],
        command_cap=5,
    )
    assert empty.batch_outcome == "empty_batch"
    for name, n in snap.items():
        assert _count(conn, name) == n


def test_stop_at_not_in_slice_and_attach(dacha_db) -> None:
    conn, _, _, dacha_id, _, crowbar_id = dacha_db
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out = _batch(
        dacha_db,
        msg_id="mix",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=crowbar_id,
                predicate="марка",
                value="X",
                ancestors=[],
            ),
            IncomingCommand(command="find"),
            IncomingCommand(
                command="assert",
                node_id=crowbar_id,
                predicate="tail",
                value="Y",
                ancestors=[],
            ),
        ],
    )
    assert out.results[0].outcome == "recorded"
    assert out.results[1].outcome == "answered"
    assert out.results[2].outcome == "recorded"
    assert len(out.results) == 3
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before + 2

    out2 = _batch(
        dacha_db,
        msg_id="mix2",
        commands=[
            IncomingCommand(command="assert", sensitivity="personal", node_id=crowbar_id),
            IncomingCommand(command="assert", node_id=None, predicate="p", value="v"),
            IncomingCommand(command="attach"),
            IncomingCommand(command="expire"),
        ],
    )
    assert [r.outcome for r in out2.results] == [
        "not_in_slice",
    ]
    assert len(out2.results) == 1

    out3 = _batch(
        dacha_db,
        msg_id="mix3",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=crowbar_id,
                predicate="a",
                value="1",
                ancestors=[],
            ),
            IncomingCommand(command="attach"),
        ],
    )
    assert out3.results[0].outcome == "recorded"
    assert out3.results[1].outcome == "rejected"
    assert out3.results[1].reason == "bad_command"
    assert len(out3.results) == 2

    out4 = _batch(
        dacha_db,
        msg_id="mix4",
        commands=[
            IncomingCommand(command="assert", node_id=None, predicate="p", value="v"),
        ],
    )
    assert out4.results[0].outcome == "not_in_slice"

    _, _, _, dacha_id, pogreb_id, _ = dacha_db
    out5 = _batch(
        dacha_db,
        msg_id="mix5",
        commands=[
            IncomingCommand(
                command="locate",
                relation="placed-in",
                parent_id=pogreb_id,
                ancestors=[dacha_id],
                node_name="x",
                node_kind="thing",
                valid_until=TS,
            ),
        ],
    )
    assert out5.results[0].outcome == "rejected"
    assert out5.results[0].reason == "bad_validity"


def test_ancestor_not_held(dacha_db) -> None:
    conn, actor_id, chat_id, dacha_id, pogreb_id, crowbar_id = dacha_db
    garage_id = _insert_introduced(conn, 1, actor_id, chat_id, "place", "гараж")
    conn.commit()
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out = _batch(
        dacha_db,
        msg_id="anc",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=crowbar_id,
                predicate="где",
                value="тут",
                ancestors=[garage_id],
            )
        ],
    )
    assert out.results[0].outcome == "rejected"
    assert out.results[0].reason == "ancestor_not_held"
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_events_append_only(dacha_db) -> None:
    conn = dacha_db[0]
    with pytest.raises(sqlite3.Error, match="append-only"):
        conn.execute("UPDATE events SET command = 'locate' WHERE id = 1")
    with pytest.raises(sqlite3.Error, match="append-only"):
        conn.execute("DELETE FROM events WHERE id = 1")
