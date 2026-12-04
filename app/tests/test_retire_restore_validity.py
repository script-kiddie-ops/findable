"""Slice 5: retire, restore, validity, expire_due."""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

import pytest

from findable.drafts import continue_draft, mark_question_delivered
from findable.retire_restore import expire_due
from findable.store import (
    IncomingCommand,
    apply_commands,
    apply_schema,
    open_writer,
    reindex_all_nodes,
    render_command_replies,
)
from findable.validity import civil_date_to_utc_instant

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
TS = "2026-06-01T12:00:00Z"
TZ = "Europe/Moscow"
EXPIRE_AT = "2026-12-06T21:00:00Z"


@pytest.fixture
def db() -> sqlite3.Connection:
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        conn = open_writer(tmp.name)
        apply_schema(conn, SCHEMA)
        conn.execute(
            "INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at) "
            "VALUES ('human', 'u1', 'tester', ?)",
            (TS,),
        )
        conn.execute(
            "INSERT INTO chats (telegram_chat_id, title, introduced_at) VALUES ('c1', 't', ?)",
            (TS,),
        )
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
    from findable.store import index_node

    index_node(conn, nid)
    return nid


def _edge(
    conn: sqlite3.Connection, corr: int, actor: int, chat: int, child: int, parent: int
) -> int:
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
    return eid


def _worked_box(conn: sqlite3.Connection) -> dict[str, int]:
    actor, chat = 2, 1
    corr = _corr(conn)
    garage = _intro(conn, corr, actor, chat, "place", "гараж")
    box = _intro(conn, corr, actor, chat, "thing", "ящик с инструментами")
    crowbar = _intro(conn, corr, actor, chat, "thing", "монтировка")
    keys = _intro(conn, corr, actor, chat, "thing", "набор ключей")
    workbench = _intro(conn, corr, actor, chat, "place", "верстак")
    _edge(conn, corr, actor, chat, box, garage)
    _edge(conn, corr, actor, chat, crowbar, box)
    _edge(conn, corr, actor, chat, keys, box)
    # workbench is root
    reindex_all_nodes(conn)
    conn.commit()
    return {
        "garage": garage,
        "box": box,
        "crowbar": crowbar,
        "keys": keys,
        "workbench": workbench,
        "actor": actor,
        "chat": chat,
    }


def test_check1_worked_box_together(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    out = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="w1",
        commands=[IncomingCommand(command="retire", node_id=ids["box"])],
        command_cap=5,
    )
    assert out.draft_id
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_retired'").fetchone()[0]
        == 0
    )
    mark_question_delivered(db, int(out.outbox_id), "rs1", TS)
    cont = continue_draft(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="w2",
        reply_to_telegram_message_id="rs1",
        reply_text="вместе",
    )
    assert cont.outcome == "applied"
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_retired'").fetchone()[0]
        == 3
    )
    find_out = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="w3",
        commands=[IncomingCommand(command="find", node_name="монтировка")],
        command_cap=5,
    )
    ru = render_command_replies(db, find_out.results, "ru")
    assert "вместе с «ящик с инструментами»" in ru
    assert "гараж" in ru
    active = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="w4",
        commands=[IncomingCommand(command="find", node_name="гараж")],
        command_cap=5,
    )
    assert active.results[0].find_result is not None
    assert active.results[0].find_result.kind == "one"


def test_check2_restore_keys_to_workbench(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="b0",
        commands=[IncomingCommand(command="retire", node_id=ids["box"])],
        command_cap=5,
    )
    draft_id = int(db.execute("SELECT id FROM drafts ORDER BY id DESC LIMIT 1").fetchone()[0])
    outbox = int(
        db.execute("SELECT current_outbox_id FROM drafts WHERE id = ?", (draft_id,)).fetchone()[0]
    )
    mark_question_delivered(db, outbox, "rsb", TS)
    continue_draft(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="b1",
        reply_to_telegram_message_id="rsb",
        reply_text="вместе",
    )
    out = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="b2",
        commands=[
            IncomingCommand(
                command="restore",
                node_id=ids["keys"],
                parent_id=ids["workbench"],
            )
        ],
        command_cap=5,
    )
    ru = render_command_replies(db, out.results, "ru")
    assert "Снова актуальна: набор ключей. Путь: верстак." in ru
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_restored'").fetchone()[0]
        == 1
    )


def test_check3_restore_after_parent_retired(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="c0a",
        commands=[IncomingCommand(command="retire", node_id=ids["box"])],
        command_cap=5,
    )
    draft = int(db.execute("SELECT id FROM drafts ORDER BY id DESC LIMIT 1").fetchone()[0])
    ob = int(
        db.execute("SELECT current_outbox_id FROM drafts WHERE id = ?", (draft,)).fetchone()[0]
    )
    mark_question_delivered(db, ob, "rsc", TS)
    continue_draft(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="c0b",
        reply_to_telegram_message_id="rsc",
        reply_text="вместе",
    )
    apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="c1",
        commands=[IncomingCommand(command="retire", node_id=ids["workbench"])],
        command_cap=5,
    )
    restored_before = db.execute(
        "SELECT COUNT(*) FROM events WHERE event_type IN ('node_restored', 'edge_set') AND command = 'restore'"
    ).fetchone()[0]
    out = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="c2",
        commands=[IncomingCommand(command="restore", node_id=ids["keys"])],
        command_cap=5,
    )
    assert out.draft_id
    assert (
        restored_before
        == db.execute("SELECT COUNT(*) FROM events WHERE command = 'restore'").fetchone()[0]
    )
    mark_question_delivered(db, int(out.outbox_id), "rsp", TS)
    cont = continue_draft(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="c3",
        reply_to_telegram_message_id="rsp",
        choice="parent",
        candidate_node_id=ids["garage"],
    )
    assert cont.outcome == "applied"
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_restored'").fetchone()[0]
        >= 1
    )


def test_check4_children_map(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    out = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m1",
        commands=[IncomingCommand(command="retire", node_id=ids["box"])],
        command_cap=5,
    )
    mark_question_delivered(db, int(out.outbox_id), "rsm", TS)
    cont = continue_draft(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m2",
        reply_to_telegram_message_id="rsm",
        choice="children",
        commands=[
            IncomingCommand(command="locate", node_id=ids["crowbar"], parent_id=ids["workbench"]),
            IncomingCommand(command="retire", node_id=ids["keys"]),
        ],
    )
    assert cont.outcome == "applied"
    assert (
        str(db.execute("SELECT status FROM nodes WHERE id = ?", (ids["crowbar"],)).fetchone()[0])
        == "active"
    )
    assert (
        str(db.execute("SELECT status FROM nodes WHERE id = ?", (ids["box"],)).fetchone()[0])
        == "retired"
    )
    edge = db.execute(
        "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
        (ids["crowbar"],),
    ).fetchone()
    assert int(edge["parent_node_id"]) == ids["workbench"]
    actor, chat = ids["actor"], ids["chat"]
    corr = _corr(db)
    bucket = _intro(db, corr, actor, chat, "thing", "ведро")
    sponge = _intro(db, corr, actor, chat, "thing", "губка")
    cloth = _intro(db, corr, actor, chat, "thing", "тряпка")
    _edge(db, corr, actor, chat, bucket, ids["garage"])
    _edge(db, corr, actor, chat, sponge, bucket)
    _edge(db, corr, actor, chat, cloth, bucket)
    reindex_all_nodes(db)
    out3 = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m2b",
        commands=[IncomingCommand(command="retire", node_id=bucket)],
        command_cap=5,
    )
    assert out3.draft_id
    mark_question_delivered(db, int(out3.outbox_id), "rsm2", TS)
    bad = continue_draft(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="m3",
        reply_to_telegram_message_id="rsm2",
        choice="children",
        commands=[IncomingCommand(command="retire", node_id=sponge)],
    )
    assert bad.outcome == "not_in_slice"
    assert (
        str(
            db.execute("SELECT status FROM drafts WHERE id = ?", (int(out3.draft_id),)).fetchone()[
                0
            ]
        )
        == "open"
    )


def test_check5_guest_badge_expire(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    actor, chat = ids["actor"], ids["chat"]
    corr = _corr(db)
    nightstand = _intro(db, corr, actor, chat, "place", "тумбочка")
    _edge(db, corr, actor, chat, nightstand, ids["garage"])
    reindex_all_nodes(db)
    expire_events_before = db.execute(
        "SELECT COUNT(*) FROM events WHERE command = 'expire'"
    ).fetchone()[0]
    out = apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="g1",
        commands=[
            IncomingCommand(
                command="locate",
                node_name="гостевой бейдж",
                node_kind="thing",
                parent_id=nightstand,
                relation="placed-in",
                valid_until="2026-12-06",
            )
        ],
        command_cap=5,
        household_timezone=TZ,
    )
    assert out.results[0].outcome == "recorded"
    edge_ev = db.execute(
        "SELECT valid_until FROM events WHERE event_type = 'edge_set' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert str(edge_ev["valid_until"]) == EXPIRE_AT
    intro = db.execute(
        "SELECT valid_until FROM events WHERE event_type = 'node_introduced' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert intro["valid_until"] is None
    expire_due(db, EXPIRE_AT)
    after_first = db.execute("SELECT COUNT(*) FROM events WHERE command = 'expire'").fetchone()[0]
    assert after_first == expire_events_before + 1
    assert db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0] >= 1
    expire_due(db, EXPIRE_AT)
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE command = 'expire'").fetchone()[0]
        == after_first
    )


def test_check6_assert_expires(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    out = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="a1",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=ids["garage"],
                predicate="временно закрыт",
                value="да",
                valid_until="2026-12-06",
            )
        ],
        command_cap=5,
        household_timezone=TZ,
    )
    assert out.results[0].outcome == "recorded"
    expire_due(db, EXPIRE_AT)
    st = db.execute(
        "SELECT status FROM statements WHERE subject_node_id = ? AND predicate = ?",
        (ids["garage"], "временно закрыт"),
    ).fetchone()
    assert str(st["status"]) == "expired"
    assert (
        str(db.execute("SELECT status FROM nodes WHERE id = ?", (ids["garage"],)).fetchone()[0])
        == "active"
    )
    find_out = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="a2",
        commands=[IncomingCommand(command="find", node_name="закрыт")],
        command_cap=5,
    )
    fr = find_out.results[0].find_result
    assert fr is not None
    assert fr.kind == "nothing"


def test_check7_validity_rejects(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    unchanged = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v1",
        commands=[
            IncomingCommand(
                command="locate",
                node_id=ids["crowbar"],
                parent_id=ids["box"],
                relation="placed-in",
                valid_until="2026-12-06",
            )
        ],
        command_cap=5,
        household_timezone=TZ,
    )
    assert unchanged.results[0].reason == "validity_without_write"
    bad_ts = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v2",
        commands=[
            IncomingCommand(
                command="locate",
                node_name="x",
                node_kind="thing",
                parent_id=ids["garage"],
                relation="placed-in",
                valid_until=EXPIRE_AT,
            )
        ],
        command_cap=5,
        household_timezone=TZ,
    )
    assert bad_ts.results[0].reason == "bad_validity"
    bad_tz = apply_commands(
        db,
        actor_id=ids["actor"],
        chat_id=ids["chat"],
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v3",
        commands=[
            IncomingCommand(
                command="locate",
                node_name="y",
                node_kind="thing",
                parent_id=ids["garage"],
                valid_until="2026-12-06",
                relation="placed-in",
            )
        ],
        command_cap=5,
        household_timezone="Nowhere/City",
    )
    assert bad_tz.results[0].reason == "bad_timezone"


def test_check8_expire_parent_with_child_draft(db: sqlite3.Connection) -> None:
    ids = _worked_box(db)
    actor, chat = ids["actor"], ids["chat"]
    apply_commands(
        db,
        actor_id=actor,
        chat_id=chat,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="e8a",
        commands=[
            IncomingCommand(
                command="locate",
                node_name="полка",
                node_kind="place",
                parent_id=ids["garage"],
                relation="placed-in",
                valid_until="2026-12-06",
            )
        ],
        command_cap=5,
        household_timezone=TZ,
    )
    shelf = int(db.execute("SELECT id FROM nodes WHERE canonical_name = 'полка'").fetchone()[0])
    corr = _corr(db)
    item = _intro(db, corr, actor, chat, "thing", "насадка")
    _edge(db, corr, actor, chat, item, shelf)
    expire_due(db, EXPIRE_AT)
    assert (
        db.execute("SELECT COUNT(*) FROM events WHERE event_type = 'node_retired'").fetchone()[0]
        == 0
    )
    assert (
        db.execute(
            "SELECT COUNT(*) FROM drafts WHERE question_kind = 'retire_children'"
        ).fetchone()[0]
        == 1
    )
    expire_due(db, EXPIRE_AT)
    assert (
        db.execute(
            "SELECT COUNT(*) FROM drafts WHERE question_kind = 'retire_children'"
        ).fetchone()[0]
        == 1
    )


def test_check9_events_immutable(db: sqlite3.Connection) -> None:
    _worked_box(db)
    eid = int(db.execute("SELECT id FROM events LIMIT 1").fetchone()[0])
    with pytest.raises(sqlite3.Error, match="append-only"):
        db.execute("UPDATE events SET command = 'locate' WHERE id = ?", (eid,))
    with pytest.raises(sqlite3.Error, match="append-only"):
        db.execute("DELETE FROM events WHERE id = ?", (eid,))


def test_civil_date_moscow_example() -> None:
    assert civil_date_to_utc_instant("2026-12-06", TZ) == EXPIRE_AT
