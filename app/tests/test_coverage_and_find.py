"""Slice 3: FTS, find, lookup, synonym_cap."""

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
    index_node,
    open_writer,
    reindex_all_nodes,
    render_command_replies,
)

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
TS = "2026-06-01T12:00:00Z"
MSG = "100"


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
    nid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO node_aliases (node_id, alias, source, created_event_id)
        VALUES (?, ?, 'canonical', ?)
        """,
        (nid, name, event_id),
    )
    index_node(conn, nid)
    return nid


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


def _closure(conn: sqlite3.Connection, anc: int, desc: int, depth: int) -> None:
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, ?)",
        (anc, desc, depth),
    )


def _seed_worked(conn: sqlite3.Connection, actor_id: int, chat_id: int) -> dict[str, int]:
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

    dacha = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "дача")
    pogreb = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "погреб")
    pit_flat = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "квартира в Питере")
    shelf = _insert_introduced(conn, corr_id, actor_id, chat_id, "place", "стеллаж")
    _insert_edge(conn, corr_id, actor_id, chat_id, pogreb, dacha)
    _insert_edge(conn, corr_id, actor_id, chat_id, shelf, pit_flat)

    crowbar1 = _insert_introduced(conn, corr_id, actor_id, chat_id, "thing", "красная монтировка")
    crowbar2 = _insert_introduced(conn, corr_id, actor_id, chat_id, "thing", "красная монтировка")
    pry = _insert_introduced(conn, corr_id, actor_id, chat_id, "thing", "фомка")
    _insert_edge(conn, corr_id, actor_id, chat_id, crowbar1, pogreb)
    _insert_edge(conn, corr_id, actor_id, chat_id, crowbar2, shelf)
    _insert_edge(conn, corr_id, actor_id, chat_id, pry, pogreb)

    for nid in (dacha, pogreb, pit_flat, shelf, crowbar1, crowbar2, pry):
        _closure(conn, nid, nid, 0)
    _closure(conn, dacha, pogreb, 1)
    _closure(conn, pogreb, crowbar1, 1)
    _closure(conn, dacha, crowbar1, 2)
    _closure(conn, pit_flat, shelf, 1)
    _closure(conn, shelf, crowbar2, 1)
    _closure(conn, pit_flat, crowbar2, 2)
    _closure(conn, pogreb, pry, 1)
    _closure(conn, dacha, pry, 2)

    reindex_all_nodes(conn)
    return {
        "dacha": dacha,
        "pogreb": pogreb,
        "shelf": shelf,
        "crowbar1": crowbar1,
        "crowbar2": crowbar2,
        "pry": pry,
    }


@pytest.fixture
def worked_db():
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        conn = open_writer(tmp.name)
        apply_schema(conn, SCHEMA)
        ids = _seed_worked(conn, actor_id=2, chat_id=1)
        conn.commit()
        yield conn, ids
        conn.close()


def _batch(
    conn: sqlite3.Connection,
    actor_id: int,
    chat_id: int,
    *,
    msg_id: str = MSG,
    lang: str = "ru",
    commands: list[IncomingCommand],
) -> ApplyCommandsResult:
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
        synonym_cap=4,
    )


def test_worked_find_no_events(worked_db) -> None:
    conn, ids = worked_db
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out = _batch(
        conn,
        2,
        1,
        msg_id="w1",
        commands=[
            IncomingCommand(
                command="find",
                node_name="красная монтировка",
            )
        ],
    )
    assert out.results[0].outcome == "answered"
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before
    ru = render_command_replies(conn, out.results, "ru")
    assert ru == (
        "Нашёл несколько. красная монтировка: погреб, дача.\n"
        "Нашёл несколько. красная монтировка: стеллаж, квартира в Питере."
    )
    en = _batch(
        conn,
        2,
        1,
        msg_id="w1e",
        lang="en",
        commands=[IncomingCommand(command="find", node_name="красная монтировка")],
    )
    assert render_command_replies(conn, en.results, "en") == (
        "Found several. красная монтировка: погреб, дача.\n"
        "Found several. красная монтировка: стеллаж, квартира в Питере."
    )


def test_milwaukee_find(worked_db) -> None:
    conn, ids = worked_db
    _batch(
        conn,
        2,
        1,
        msg_id="m1",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=ids["crowbar1"],
                predicate="производитель",
                value="Milwaukee",
            )
        ],
    )
    out = _batch(
        conn,
        2,
        1,
        msg_id="m2",
        commands=[IncomingCommand(command="find", node_name="красная монтировка Milwaukee")],
    )
    ru = render_command_replies(conn, out.results, "ru")
    assert ru == "красная монтировка: погреб, дача."


def test_find_synonyms_cap(worked_db) -> None:
    conn, ids = worked_db
    out = _batch(
        conn,
        2,
        1,
        msg_id="s1",
        commands=[
            IncomingCommand(
                command="find",
                node_name="монтировка",
                synonyms=["фомка", "a", "b", "c", "d"],
            )
        ],
    )
    ru = render_command_replies(conn, out.results, "ru")
    assert "фомка" in ru
    assert ru.count("Нашёл несколько") == 3
    heard = conn.execute("SELECT COUNT(*) FROM node_aliases WHERE source = 'heard'").fetchone()[0]
    assert heard == 0
    assert out.results[0].find_result is not None
    assert len(out.results[0].find_result.lines) == 3


def test_bosch_caveat_and_lookup_assert(worked_db) -> None:
    conn, ids = worked_db
    out = _batch(
        conn,
        2,
        1,
        msg_id="b1",
        commands=[IncomingCommand(command="find", node_name="красная монтировка Bosch")],
    )
    ru = render_command_replies(conn, out.results, "ru")
    assert "Bosch" in ru
    assert "погреб" in ru and "стеллаж" in ru
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out2 = _batch(
        conn,
        2,
        1,
        msg_id="b2",
        commands=[
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка Bosch",
                predicate="производитель",
                value="Bosch",
            )
        ],
    )
    assert out2.draft_id is not None
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_find_nothing(worked_db) -> None:
    conn, _ = worked_db
    out = _batch(
        conn,
        2,
        1,
        msg_id="n1",
        commands=[IncomingCommand(command="find", node_name="нет такого слова")],
    )
    assert render_command_replies(conn, out.results, "ru") == "Такой вещи нет."
    out_en = _batch(
        conn,
        2,
        1,
        msg_id="n2",
        lang="en",
        commands=[IncomingCommand(command="find", node_name="нет такого слова")],
    )
    assert render_command_replies(conn, out_en.results, "en") == "There is no such thing."


def test_lookup_assert_dacha(worked_db) -> None:
    conn, ids = worked_db
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out = _batch(
        conn,
        2,
        1,
        msg_id="l1",
        commands=[
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка",
                ancestor_names=["дача"],
                predicate="производитель",
                value="Milwaukee",
            )
        ],
    )
    assert out.results[0].outcome == "recorded"
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before + 1
    ru = render_command_replies(conn, out.results, "ru")
    assert ru.startswith("Понял как «красная монтировка».")
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM edges WHERE child_node_id = ?", (ids["crowbar1"],)
        ).fetchone()[0]
        == 1
    )


def test_lookup_ambiguous_ancestor(worked_db) -> None:
    conn, ids = worked_db
    _batch(
        conn,
        2,
        1,
        msg_id="p1",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=ids["crowbar1"],
                predicate="производитель",
                value="Milwaukee",
            )
        ],
    )
    events_after = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out = _batch(
        conn,
        2,
        1,
        msg_id="p2",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=ids["crowbar1"],
                predicate="цвет",
                value="красный",
            ),
            IncomingCommand(
                command="assert",
                lookup=True,
                node_name="красная монтировка",
                ancestor_names=["красная монтировка"],
                predicate="марка",
                value="X",
            ),
        ],
    )
    assert out.results[0].outcome == "recorded"
    assert len(out.results) == 1
    assert out.draft_id is not None
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_after + 1


def test_pk_and_function_word(worked_db) -> None:
    conn, ids = worked_db
    _batch(
        conn,
        2,
        1,
        msg_id="pk1",
        commands=[
            IncomingCommand(
                command="locate",
                relation="placed-in",
                parent_id=ids["pogreb"],
                ancestors=[ids["dacha"]],
                node_name="ПК",
                node_kind="thing",
            )
        ],
    )
    out = _batch(
        conn,
        2,
        1,
        msg_id="pk2",
        commands=[IncomingCommand(command="find", node_name="ПК")],
    )
    assert "ПК" in render_command_replies(conn, out.results, "ru")
    assert "пакет" not in render_command_replies(conn, out.results, "ru").casefold()
    _batch(
        conn,
        2,
        1,
        msg_id="pk3",
        commands=[
            IncomingCommand(
                command="locate",
                lookup=True,
                relation="placed-in",
                parent_id=ids["pogreb"],
                ancestor_names=["дача"],
                node_name="изолента",
                node_kind="thing",
            )
        ],
    )
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out_bad = _batch(
        conn,
        2,
        1,
        msg_id="pk4",
        commands=[
            IncomingCommand(
                command="locate",
                lookup=True,
                node_name="ПК",
                relation="placed-in",
                parent_id=ids["shelf"],
                ancestor_names=["квартира в Питере"],
            )
        ],
    )
    assert out_bad.draft_id is not None
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before
    out_na = _batch(
        conn,
        2,
        1,
        msg_id="pk5",
        commands=[IncomingCommand(command="find", node_name="на")],
    )
    assert render_command_replies(conn, out_na.results, "ru") == "Такой вещи нет."


def test_retired_trace(worked_db) -> None:
    conn, ids = worked_db
    corr_id = conn.execute("SELECT id FROM correlations LIMIT 1").fetchone()[0]
    retired = _insert_introduced(conn, corr_id, 2, 1, "thing", "старый инструмент")
    conn.execute("UPDATE nodes SET status = 'retired' WHERE id = ?", (retired,))
    index_node(conn, retired)
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_id
        ) VALUES (?, 2, 1, 'retire', 'node_retired', ?, ?, ?)
        """,
        (corr_id, TS, TS, retired),
    )
    conn.commit()
    out = _batch(
        conn,
        2,
        1,
        msg_id="r1",
        commands=[IncomingCommand(command="find", node_name="старый инструмент")],
    )
    ru = render_command_replies(conn, out.results, "ru")
    assert "выбыла" in ru
    assert "старый инструмент" in ru
    assert "красная монтировка" not in ru


def test_person_clears_synonyms(worked_db) -> None:
    conn, _ = worked_db
    out = _batch(
        conn,
        2,
        1,
        msg_id="per1",
        commands=[
            IncomingCommand(
                command="find",
                node_name="монтировка",
                node_kind="person",
                synonyms=["фомка"],
            )
        ],
    )
    assert out.results[0].find_result is not None
    assert len(out.results[0].find_result.lines) == 2


def test_duplicate_message(worked_db) -> None:
    conn, ids = worked_db
    cmd = [IncomingCommand(command="find", node_name="фомка")]
    _batch(conn, 2, 1, msg_id="dup", commands=cmd)
    inbound_before = conn.execute("SELECT COUNT(*) FROM inbound_messages").fetchone()[0]
    out = _batch(conn, 2, 1, msg_id="dup", commands=cmd)
    assert out.batch_outcome == "duplicate"
    assert conn.execute("SELECT COUNT(*) FROM inbound_messages").fetchone()[0] == inbound_before


def test_parent_place_clash_lookup_locate(worked_db) -> None:
    conn, _ = worked_db
    corr_id = conn.execute("SELECT id FROM correlations LIMIT 1").fetchone()[0]
    kladovka = _insert_introduced(conn, corr_id, 2, 1, "place", "кладовка")
    korpus = _insert_introduced(conn, corr_id, 2, 1, "place", "корпус")
    kabinet = _insert_introduced(conn, corr_id, 2, 1, "place", "кабинет")
    _insert_edge(conn, corr_id, 2, 1, korpus, kladovka)
    _closure(conn, kladovka, kladovka, 0)
    _closure(conn, korpus, korpus, 0)
    _closure(conn, kabinet, kabinet, 0)
    _closure(conn, kladovka, korpus, 1)
    conn.commit()
    events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    out = _batch(
        conn,
        2,
        1,
        msg_id="pp12",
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
    )
    assert out.draft_id is not None
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before
