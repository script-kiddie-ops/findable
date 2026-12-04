"""Slice 1 locate: schema, apply_locate, render_locate_reply."""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

import pytest

from findable.store import (
    LocateCommand,
    apply_locate,
    apply_schema,
    open_writer,
    render_locate_reply,
)

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
TS = "2026-06-01T12:00:00Z"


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


def _seed_fixture(conn: sqlite3.Connection, actor_id: int, chat_id: int) -> tuple[int, int]:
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

    hall_id = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "прихожая")
    nightstand_id = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "тумбочка")

    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_id, parent_node_id, relation
        ) VALUES (?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, 'placed-in')
        """,
        (corr_id, actor_id, chat_id, TS, TS, nightstand_id, hall_id),
    )
    edge_event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
        VALUES (?, ?, 'placed-in', ?, NULL)
        """,
        (nightstand_id, hall_id, edge_event_id),
    )
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
        (hall_id, hall_id),
    )
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
        (nightstand_id, nightstand_id),
    )
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 1)",
        (hall_id, nightstand_id),
    )
    return hall_id, nightstand_id


@pytest.fixture
def db():
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        path = Path(tmp.name)
        conn = open_writer(path)
        apply_schema(conn, SCHEMA)
        actor_id = 2
        chat_id = 1
        hall_id, nightstand_id = _seed_fixture(conn, actor_id, chat_id)
        conn.commit()
        yield conn, actor_id, chat_id, hall_id, nightstand_id
        conn.close()


def _cmd(
    db,
    *,
    node_id: int | None = None,
    node_name: str = "саморезы",
    **kwargs: object,
) -> LocateCommand:
    _, actor_id, chat_id, hall_id, nightstand_id = db
    base = {
        "actor_id": actor_id,
        "chat_id": chat_id,
        "interface_language": "ru",
        "observed_at": TS,
        "recorded_at": TS,
        "command": "locate",
        "sensitivity": "ordinary",
        "relation": "placed-in",
        "parent_id": nightstand_id,
        "ancestors": [hall_id],
        "node_id": node_id,
        "node_name": node_name,
        "node_kind": "thing",
        "valid_until": None,
    }
    base.update(kwargs)
    return LocateCommand(**base)  # type: ignore[arg-type]


def test_recorded_and_replies(db) -> None:
    conn, _, _, _, nightstand_id = db
    result = apply_locate(conn, _cmd(db))
    assert result.outcome == "recorded"
    new_events = conn.execute("SELECT COUNT(*) FROM events WHERE id > 3").fetchone()[0]
    assert new_events == 2
    corr = conn.execute(
        "SELECT correlation_id FROM events WHERE event_type = 'edge_set' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    intro = conn.execute(
        """
        SELECT correlation_id FROM events
        WHERE event_type = 'node_introduced'
        ORDER BY id DESC LIMIT 1
        """
    ).fetchone()
    assert corr[0] == intro[0]
    screws_id = conn.execute("SELECT id FROM nodes WHERE canonical_name = 'саморезы'").fetchone()[0]
    depths = {
        row[0]
        for row in conn.execute(
            "SELECT depth FROM closure WHERE descendant_id = ?",
            (screws_id,),
        )
    }
    assert depths == {0, 1, 2}
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM edges WHERE child_node_id = ?", (nightstand_id,)
        ).fetchone()[0]
        == 1
    )
    ru = render_locate_reply(result, "ru")
    assert ru == (
        "Завёл «саморезы».\nЗаписал: саморезы лежит в тумбочка. Путь: тумбочка, прихожая."
    )
    result_en = apply_locate(
        conn,
        _cmd(db, node_name="bolt", interface_language="en"),
    )
    en = render_locate_reply(result_en, "en")
    assert en == ('Added "bolt".\nRecorded: bolt is in тумбочка. Path: тумбочка, прихожая.')


def test_unchanged(db) -> None:
    conn, _, _, _, _ = db
    apply_locate(conn, _cmd(db))
    screws_id = conn.execute("SELECT id FROM nodes WHERE canonical_name = 'саморезы'").fetchone()[0]
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    result = apply_locate(conn, _cmd(db, node_id=screws_id))
    assert result.outcome == "unchanged"
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before
    assert render_locate_reply(result, "ru") == "саморезы уже там: тумбочка, прихожая."
    assert render_locate_reply(result, "en") == "саморезы is already there: тумбочка, прихожая."


def test_same_name_new_node(db) -> None:
    conn, _, _, _, _ = db
    apply_locate(conn, _cmd(db))
    n1 = conn.execute("SELECT id FROM nodes WHERE canonical_name = 'саморезы'").fetchone()[0]
    apply_locate(conn, _cmd(db))
    n2 = conn.execute(
        "SELECT id FROM nodes WHERE canonical_name = 'саморезы' AND id != ?", (n1,)
    ).fetchone()
    assert n2 is not None


_TABLE_COUNT_SQL = {
    "events": "SELECT COUNT(*) FROM events",
    "nodes": "SELECT COUNT(*) FROM nodes",
    "edges": "SELECT COUNT(*) FROM edges",
    "correlations": "SELECT COUNT(*) FROM correlations",
    "node_aliases": "SELECT COUNT(*) FROM node_aliases",
    "closure": "SELECT COUNT(*) FROM closure",
}


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(_TABLE_COUNT_SQL[table]).fetchone()[0])


def test_rejections_leave_db(db) -> None:
    conn, _, _, hall_id, nightstand_id = db
    snap = {
        t: _count(conn, t)
        for t in (
            "events",
            "nodes",
            "edges",
            "correlations",
            "node_aliases",
            "closure",
        )
    }

    cases: list[tuple[dict[str, object], str, str | None]] = [
        ({"parent_id": 999}, "rejected", "parent_missing"),
        ({"node_name": ""}, "rejected", "empty_name"),
        ({"node_kind": "bogus"}, "rejected", "bad_kind"),
        ({"interface_language": "de"}, "rejected", "bad_language"),
        ({"sensitivity": "personal"}, "not_in_slice", None),
        ({"relation": "part-of"}, "rejected", "bad_relation"),
        ({"command": "attach"}, "rejected", "bad_command"),
        ({"valid_until": TS}, "not_in_slice", None),
    ]
    for overrides, outcome, reason in cases:
        r = apply_locate(conn, _cmd(db, **overrides))
        assert r.outcome == outcome, (overrides, r)
        if reason:
            assert r.reason == reason
        for t, n in snap.items():
            assert _count(conn, t) == n, t

    retired_id = _insert_introduced(conn, 1, 2, 1, "place", "old")
    conn.execute("UPDATE nodes SET status = 'retired' WHERE id = ?", (retired_id,))
    r = apply_locate(conn, _cmd(db, parent_id=retired_id))
    assert r.outcome == "rejected" and r.reason == "parent_inactive"

    other_id = _insert_introduced(conn, 1, 2, 1, "place", "другая")
    r = apply_locate(conn, _cmd(db, ancestors=[other_id]))
    assert r.outcome == "rejected" and r.reason == "ancestor_not_held"


def test_events_append_only(db) -> None:
    conn, _, _, _, _ = db
    with pytest.raises(sqlite3.Error, match="append-only"):
        conn.execute("UPDATE events SET command = 'locate' WHERE id = 1")
    with pytest.raises(sqlite3.Error, match="append-only"):
        conn.execute("DELETE FROM events WHERE id = 1")


def test_catalog_and_schema_meta() -> None:
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        conn = open_writer(tmp.name)
        apply_schema(conn, SCHEMA)
        cols = [row[1] for row in conn.execute("PRAGMA table_info(schema_meta)")]
        assert cols == [
            "ontology_revision",
            "embedding_ai_model",
            "embedding_dimensions",
        ]
        rows = conn.execute(
            "SELECT code, writes_event, in_router_schema FROM catalog_commands"
        ).fetchall()
        assert len(rows) == 7
        by_code = {r[0]: (r[1], r[2]) for r in rows}
        assert by_code["find"] == (0, 1)
        assert by_code["cancel"] == (0, 1)
        assert by_code["expire"] == (1, 0)
        sens = {r[0] for r in conn.execute("SELECT code FROM catalog_sensitivity")}
        assert sens == {"ordinary", "personal"}
        conn.close()


def test_different_parent_not_in_slice(db) -> None:
    conn, _, _, hall_id, nightstand_id = db
    garage_id = _insert_introduced(conn, 1, 2, 1, "place", "гараж")
    conn.commit()
    apply_locate(conn, _cmd(db, parent_id=garage_id, ancestors=[]))
    item_id = conn.execute("SELECT id FROM nodes WHERE canonical_name = 'саморезы'").fetchone()[0]
    events_before = _count(conn, "events")
    r = apply_locate(
        conn,
        _cmd(db, node_id=item_id, parent_id=nightstand_id, ancestors=[hall_id]),
    )
    assert r.outcome == "not_in_slice"
    assert _count(conn, "events") == events_before
