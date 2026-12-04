"""Slice 6: embeddings, vec tables, RRF find."""

from __future__ import annotations

import sqlite3
import struct
import tempfile
from pathlib import Path

import pytest

from findable.embeddings import (
    DEFAULT_EMBEDDING_MODEL,
    EMBEDDING_DIMENSIONS,
    EmbeddingDimensionError,
)
from findable.store import (
    IncomingCommand,
    apply_commands,
    apply_schema,
    open_writer,
)

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"
TS = "2026-06-01T12:00:00Z"
SECRET = "<secret-value>"

_TABLE_EMBEDDING_SQL = {
    "node_vec": "SELECT embedding FROM node_vec",
    "statement_vec": "SELECT embedding FROM statement_vec",
}


def _vec_head(a: float, b: float, c: float) -> list[float]:
    return [a, b, c] + [0.0] * (EMBEDDING_DIMENSIONS - 3)


_STANDIN: dict[str, list[float]] = {
    "passage: а монтировка": _vec_head(1, 0, 0),
    "passage: б монтировка": _vec_head(0, 1, 0),
    "passage: в монтировка": _vec_head(0, 0, 1),
    "passage: гвоздодёр": _vec_head(0.1, 0.01, 1),
    "query: монтировка": _vec_head(0.1, 0.01, 1),
    "query: гвоздодёр": _vec_head(0.1, 0.01, 1),
}


class RecordingEmbedder:
    def __init__(self, inner: dict[str, list[float]] | None = None) -> None:
        self.calls: list[str] = []
        self._inner = inner or _STANDIN

    def __call__(self, text: str) -> list[float]:
        self.calls.append(text)
        if text in self._inner:
            return list(self._inner[text])
        if text.startswith("passage: цвет\nсиний"):
            return _vec_head(0.5, 0.5, 0)
        return [0.0] * EMBEDDING_DIMENSIONS


def _deserialize_embedding(blob: bytes) -> list[float]:
    return list(struct.unpack(f"{EMBEDDING_DIMENSIONS}f", blob))


@pytest.fixture
def vector_db():
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        conn = open_writer(tmp.name)
        apply_schema(conn, SCHEMA, embedding_ai_model=DEFAULT_EMBEDDING_MODEL)
        conn.execute(
            "INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at) "
            "VALUES ('human', '1', 'tester', ?)",
            (TS,),
        )
        conn.execute(
            "INSERT INTO chats (telegram_chat_id, title, introduced_at) VALUES ('1', 't', ?)",
            (TS,),
        )
        conn.commit()
        yield conn
        conn.close()


def _introduce_root(conn: sqlite3.Connection, name: str) -> int:
    conn.execute(
        "INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)",
        (TS,),
    )
    corr_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, command, event_type,
            observed_at, recorded_at, node_kind, canonical_name, sensitivity
        ) VALUES (?, 2, 1, 'locate', 'node_introduced', ?, ?, 'place', ?, 'ordinary')
        """,
        (corr_id, TS, TS, name),
    )
    event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO nodes (
            kind, canonical_name, sensitivity, status,
            introduced_event_id, status_event_id
        ) VALUES ('place', ?, 'ordinary', 'active', ?, ?)
        """,
        (name, event_id, event_id),
    )
    root_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO node_aliases (node_id, alias, source, created_event_id)
        VALUES (?, ?, 'canonical', ?)
        """,
        (root_id, name, event_id),
    )
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
        (root_id, root_id),
    )
    return root_id


def _seed_shelf_crowbars(conn: sqlite3.Connection, embedder: RecordingEmbedder) -> dict[str, int]:
    root_id = _introduce_root(conn, "комната")
    out = apply_commands(
        conn,
        actor_id=2,
        chat_id=1,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v-shelf",
        commands=[
            IncomingCommand(
                command="locate",
                relation="placed-in",
                parent_id=root_id,
                node_name="полка",
                node_kind="place",
            ),
        ],
        command_cap=20,
        embedder=embedder,
    )
    assert out.batch_outcome == "applied"
    shelf = int(conn.execute("SELECT id FROM nodes WHERE canonical_name = 'полка'").fetchone()[0])
    ids: dict[str, int] = {"shelf": shelf, "root": root_id}
    for msg, name in enumerate(
        ("а монтировка", "б монтировка", "в монтировка", "гвоздодёр"), start=1
    ):
        r = apply_commands(
            conn,
            actor_id=2,
            chat_id=1,
            interface_language="ru",
            observed_at=TS,
            recorded_at=TS,
            telegram_message_id=f"v-leaf-{msg}",
            commands=[
                IncomingCommand(
                    command="locate",
                    relation="placed-in",
                    parent_id=shelf,
                    node_name=name,
                    node_kind="thing",
                ),
            ],
            command_cap=20,
            embedder=embedder,
        )
        assert r.batch_outcome == "applied"
        ids[name] = int(
            conn.execute("SELECT id FROM nodes WHERE canonical_name = ?", (name,)).fetchone()[0]
        )
    conn.commit()
    return ids


def test_vec_ddl_uses_cosine_distance() -> None:
    sql = SCHEMA.read_text()
    assert sql.count("distance_metric=cosine") == 2


def test_schema_meta_and_passage_vectors(vector_db: sqlite3.Connection) -> None:
    embedder = RecordingEmbedder()
    row = vector_db.execute(
        "SELECT ontology_revision, embedding_ai_model, embedding_dimensions FROM schema_meta"
    ).fetchone()
    assert row is not None
    assert row[0] == "2026-11-23"
    assert row[1] == DEFAULT_EMBEDDING_MODEL
    assert int(row[2]) == EMBEDDING_DIMENSIONS

    ids = _seed_shelf_crowbars(vector_db, embedder)
    for name in ("а монтировка", "б монтировка", "в монтировка"):
        assert f"passage: {name}" in embedder.calls
        blob = vector_db.execute(
            "SELECT embedding FROM node_vec WHERE node_id = ?", (ids[name],)
        ).fetchone()[0]
        floats = _deserialize_embedding(blob)
        assert floats == _STANDIN[f"passage: {name}"]
    fts_text = vector_db.execute(
        "SELECT text FROM node_fts WHERE node_id = ?", (ids["а монтировка"],)
    ).fetchone()[0]
    assert "passage:" not in fts_text


def test_worked_find_with_synonym(vector_db: sqlite3.Connection) -> None:
    embedder = RecordingEmbedder()
    _seed_shelf_crowbars(vector_db, embedder)
    embedder.calls.clear()
    out = apply_commands(
        vector_db,
        actor_id=2,
        chat_id=1,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v-find-syn",
        commands=[
            IncomingCommand(
                command="find",
                node_name="монтировка",
                synonyms=["гвоздодёр"],
            )
        ],
        command_cap=20,
        embedder=embedder,
        rrf_k=60,
    )
    assert out.results[0].outcome == "answered"
    assert "query: монтировка" in embedder.calls
    assert "query: гвоздодёр" in embedder.calls
    fr = out.results[0].find_result
    assert fr is not None
    names = [line.name for line in fr.lines]
    assert names == ["а монтировка", "в монтировка", "б монтировка"]
    assert "гвоздодёр" not in names


def test_find_without_synonym_same_order(vector_db: sqlite3.Connection) -> None:
    embedder = RecordingEmbedder()
    _seed_shelf_crowbars(vector_db, embedder)
    embedder.calls.clear()
    out = apply_commands(
        vector_db,
        actor_id=2,
        chat_id=1,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v-find-plain",
        commands=[IncomingCommand(command="find", node_name="монтировка")],
        command_cap=20,
        embedder=embedder,
        rrf_k=60,
    )
    assert "query: монтировка" in embedder.calls
    assert all(c != "query: гвоздодёр" for c in embedder.calls)
    fr = out.results[0].find_result
    assert fr is not None
    names = [line.name for line in fr.lines]
    assert names == ["а монтировка", "в монтировка", "б монтировка"]


def test_assert_statement_vec_and_expire(vector_db: sqlite3.Connection) -> None:
    embedder = RecordingEmbedder()
    ids = _seed_shelf_crowbars(vector_db, embedder)
    embedder.calls.clear()
    b_id = ids["б монтировка"]
    apply_commands(
        vector_db,
        actor_id=2,
        chat_id=1,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v-assert",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=b_id,
                predicate="цвет",
                value="синий",
            )
        ],
        command_cap=20,
        embedder=embedder,
    )
    assert "passage: цвет\nсиний" in embedder.calls
    row = vector_db.execute(
        """
        SELECT 1 FROM statement_vec
        WHERE subject_node_id = ? AND predicate = 'цвет'
        """,
        (b_id,),
    ).fetchone()
    assert row is not None
    vector_db.execute(
        """
        UPDATE statements SET status = 'expired', expired_event_id = 1
        WHERE subject_node_id = ? AND predicate = 'цвет'
        """,
        (b_id,),
    )
    vector_db.execute(
        "DELETE FROM statement_fts WHERE subject_node_id = ? AND predicate = 'цвет'",
        (b_id,),
    )
    assert (
        vector_db.execute("SELECT status FROM nodes WHERE id = ?", (b_id,)).fetchone()[0]
        == "active"
    )
    assert (
        vector_db.execute(
            """
        SELECT 1 FROM statement_vec
        WHERE subject_node_id = ? AND predicate = 'цвет'
        """,
            (b_id,),
        ).fetchone()
        is not None
    )


def test_retire_removes_restore_reembeds(vector_db: sqlite3.Connection) -> None:
    embedder = RecordingEmbedder()
    ids = _seed_shelf_crowbars(vector_db, embedder)
    a_id = ids["а монтировка"]
    assert vector_db.execute("SELECT 1 FROM node_vec WHERE node_id = ?", (a_id,)).fetchone()
    apply_commands(
        vector_db,
        actor_id=2,
        chat_id=1,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v-retire",
        commands=[IncomingCommand(command="retire", node_id=a_id)],
        command_cap=20,
        embedder=embedder,
    )
    assert vector_db.execute("SELECT 1 FROM node_vec WHERE node_id = ?", (a_id,)).fetchone() is None
    embedder.calls.clear()
    apply_commands(
        vector_db,
        actor_id=2,
        chat_id=1,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v-restore",
        commands=[IncomingCommand(command="restore", node_id=a_id)],
        command_cap=20,
        embedder=embedder,
    )
    assert "passage: а монтировка" in embedder.calls
    assert vector_db.execute("SELECT 1 FROM node_vec WHERE node_id = ?", (a_id,)).fetchone()


def test_secret_not_embedded(vector_db: sqlite3.Connection) -> None:
    embedder = RecordingEmbedder()
    ids = _seed_shelf_crowbars(vector_db, embedder)
    embedder.calls.clear()
    apply_commands(
        vector_db,
        actor_id=2,
        chat_id=1,
        interface_language="ru",
        observed_at=TS,
        recorded_at=TS,
        telegram_message_id="v-secret",
        commands=[
            IncomingCommand(
                command="assert",
                node_id=ids["а монтировка"],
                predicate="пароль",
                value=SECRET,
                sensitivity="secret",
                secret_kind="password",
            )
        ],
        command_cap=20,
        embedder=embedder,
    )
    assert SECRET not in embedder.calls
    assert all(SECRET not in c for c in embedder.calls)
    for table in ("node_vec", "statement_vec"):
        blobs = vector_db.execute(_TABLE_EMBEDDING_SQL[table]).fetchall()
        for (blob,) in blobs:
            assert SECRET.encode() not in blob


def test_wrong_dimension_aborts_leaf(vector_db: sqlite3.Connection) -> None:
    def bad(_text: str) -> list[float]:
        return [0.0] * 383

    embedder = RecordingEmbedder()
    ids = _seed_shelf_crowbars(vector_db, embedder)
    events_before = vector_db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    with pytest.raises(EmbeddingDimensionError):
        apply_commands(
            vector_db,
            actor_id=2,
            chat_id=1,
            interface_language="ru",
            observed_at=TS,
            recorded_at=TS,
            telegram_message_id="v-bad-dim",
            commands=[
                IncomingCommand(
                    command="locate",
                    relation="placed-in",
                    parent_id=ids["shelf"],
                    node_name="новый лист",
                    node_kind="thing",
                )
            ],
            command_cap=20,
            embedder=bad,
        )
    assert vector_db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_events_append_only(vector_db: sqlite3.Connection) -> None:
    _introduce_root(vector_db, "корень")
    vector_db.commit()
    with pytest.raises(sqlite3.Error, match="append-only"):
        vector_db.execute("UPDATE events SET command = 'locate' WHERE id = 1")
    with pytest.raises(sqlite3.Error, match="append-only"):
        vector_db.execute("DELETE FROM events WHERE id = 1")
