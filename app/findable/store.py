"""SQLite store: schema, locate and batch commands, reply rendering."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

import sqlite_vec

from findable.coverage import (
    FindResult,
    execute_find,
    ranked_union_node_fts,
    ranked_union_statement_fts,
    resolve_name_to_one,
    split_constraint_words,
    where_path,
    word_unknown,
)
from findable.embeddings import (
    DEFAULT_EMBEDDING_MODEL,
    EMBEDDING_DIMENSIONS,
    Embedder,
    EmbeddingDimensionError,
    embed_passage,
    embed_query,
    node_passage_body,
    statement_passage_body,
)

DbConnection = sqlite3.Connection
DbRow = sqlite3.Row
DbError = sqlite3.Error

LATER_COMMANDS = frozenset({"assert", "retire", "restore", "find", "cancel", "expire"})
NOT_IN_SLICE_COMMANDS = frozenset({"expire", "synonyms"})
NODE_KINDS = frozenset({"place", "thing", "digital", "person"})
INTERFACE_LANGUAGES = frozenset({"ru", "en"})
PLACED_IN = "placed-in"
SECRET_KINDS = frozenset({"password", "document_or_card", "payment", "account_balance"})
SECRET_KIND_LABELS: dict[str, tuple[str, str]] = {
    "password": ("пароль", "password"),
    "document_or_card": ("номер документа или карты", "document or card number"),
    "payment": ("платёжные данные", "payment data"),
    "account_balance": ("суммы на счетах", "account balances"),
}

LocateOutcome = Literal["recorded", "unchanged", "not_in_slice", "rejected"]
CommandOutcome = Literal["recorded", "unchanged", "refused", "not_in_slice", "rejected", "answered"]
BatchOutcome = Literal["applied", "over_cap", "empty_batch", "duplicate"]


@dataclass(frozen=True)
class LocateCommand:
    actor_id: int
    chat_id: int
    interface_language: str
    observed_at: str
    recorded_at: str
    command: str
    sensitivity: str
    relation: str
    parent_id: int
    ancestors: list[int]
    node_id: int | None
    node_name: str
    node_kind: str | None
    valid_until: str | None = None


@dataclass(frozen=True)
class LocateResult:
    outcome: LocateOutcome
    reason: str | None = None
    node_name: str | None = None
    parent_name: str | None = None
    path: str | None = None


@dataclass(frozen=True)
class IncomingCommand:
    command: str
    sensitivity: str = "ordinary"
    relation: str | None = None
    parent_id: int | None = None
    ancestors: list[int] | None = None
    node_id: int | None = None
    node_name: str | None = None
    node_kind: str | None = None
    predicate: str | None = None
    value: str | None = None
    secret_kind: str | None = None
    valid_until: str | None = None
    lookup: bool = False
    synonyms: list[str] | None = None
    ancestor_names: list[str] | None = None


@dataclass(frozen=True)
class CommandResult:
    outcome: CommandOutcome
    command: str
    reason: str | None = None
    node_id: int | None = None
    node_name: str | None = None
    parent_name: str | None = None
    path: str | None = None
    predicate: str | None = None
    statement_value: str | None = None
    secret_kind: str | None = None
    find_result: FindResult | None = None
    read_as: str | None = None


@dataclass(frozen=True)
class ApplyCommandsResult:
    batch_outcome: BatchOutcome
    batch_reason: str | None = None
    results: tuple[CommandResult, ...] = ()
    draft_body: str | None = None
    draft_id: int | None = None
    outbox_id: int | None = None


@dataclass
class _BatchState:
    actor_id: int
    chat_id: int
    interface_language: str
    observed_at: str
    recorded_at: str
    inbound_message_id: int | None = None
    correlation_id: int | None = None
    pending_heard_alias: str | None = None
    household_timezone: str | None = None
    embedder: Embedder | None = None
    rrf_k: int = 60
    parser_ai_model: str | None = None


_CATALOG_ROUTER_REPLIES: dict[str, tuple[str, str]] = {
    "could_not_read": (
        "Не разобрал фразу. Повторите другими словами.",
        "I could not read that. Say it again in other words.",
    ),
    "over_cap": (
        "В одной фразе не больше пяти команд. Разбейте её.",
        "One utterance holds at most five commands. Split it.",
    ),
    "empty": (
        "В фразе не было команды.",
        "That utterance had no command.",
    ),
    "down": (
        "Сейчас не могу разобрать фразу. Повторите позже.",
        "I cannot read that utterance right now. Try again later.",
    ),
}


def catalog_router_reply(reason: str, interface_language: str) -> str:
    pair = _CATALOG_ROUTER_REPLIES.get(reason)
    if pair is None:
        return reason
    return pair[0] if interface_language == "ru" else pair[1]


def map_router_commands(
    conn: sqlite3.Connection,
    routed: tuple[Any, ...],
) -> list[IncomingCommand]:
    from findable.router_ai import RouterCommand

    commands: list[IncomingCommand] = []
    for raw in routed:
        if not isinstance(raw, RouterCommand):
            continue
        row = conn.execute(
            "SELECT writes_event FROM catalog_commands WHERE code = ?",
            (raw.command,),
        ).fetchone()
        if row is None:
            continue
        writes_event = int(row["writes_event"])
        if raw.command in ("find", "cancel") and writes_event != 0:
            continue
        if raw.command not in ("find", "cancel") and writes_event != 1:
            continue
        if raw.command == "cancel":
            commands.append(IncomingCommand(command="cancel"))
            continue
        parent_id: int | None = None
        if raw.parent:
            hit = resolve_name_to_one(conn, raw.parent, [])
            if isinstance(hit, int):
                parent_id = hit
        node_id: int | None = None
        if raw.command in ("retire", "restore") and raw.node.name:
            subject = resolve_name_to_one(conn, raw.node.name, [])
            if isinstance(subject, int):
                node_id = subject
        anc_names = list(raw.ancestors) if raw.ancestors else None
        relation: str | None = raw.relation
        if raw.command == "locate" and relation is None:
            relation = PLACED_IN
        syn = list(raw.synonyms) if raw.synonyms else None
        commands.append(
            IncomingCommand(
                command=raw.command,
                sensitivity=raw.sensitivity,
                secret_kind=raw.secret_kind,
                valid_until=raw.valid_until,
                node_id=node_id,
                node_name=raw.node.name or None,
                node_kind=raw.node.kind,
                parent_id=parent_id,
                ancestor_names=anc_names,
                relation=relation,
                predicate=raw.statement.predicate if raw.statement else None,
                value=raw.statement.value if raw.statement else None,
                synonyms=syn,
                lookup=True,
            )
        )
    return commands


def open_writer(db_path: Path | str) -> DbConnection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.row_factory = sqlite3.Row
    return conn


def read_ontology_revision(conn: DbConnection) -> str | None:
    row = conn.execute("SELECT ontology_revision FROM schema_meta").fetchone()
    if row is None:
        return None
    return str(row["ontology_revision"])


def _expected_dimensions(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT embedding_dimensions FROM schema_meta").fetchone()
    if row is None or row["embedding_dimensions"] is None:
        return EMBEDDING_DIMENSIONS
    return int(row["embedding_dimensions"])


def _check_dimensions(conn: sqlite3.Connection, vector: list[float]) -> None:
    if len(vector) != _expected_dimensions(conn):
        raise EmbeddingDimensionError(
            f"expected {_expected_dimensions(conn)} floats, got {len(vector)}"
        )


def _serialize_vector(vector: list[float]) -> bytes:
    return cast(bytes, sqlite_vec.serialize_float32(vector))


def _node_aliases_for_embed(conn: sqlite3.Connection, node_id: int) -> list[str]:
    return [
        str(r["alias"])
        for r in conn.execute(
            """
            SELECT alias FROM node_aliases
            WHERE node_id = ?
            ORDER BY rowid
            """,
            (node_id,),
        ).fetchall()
    ]


def remove_node_vectors(conn: sqlite3.Connection, node_id: int) -> None:
    conn.execute("DELETE FROM node_vec WHERE node_id = ?", (node_id,))
    conn.execute("DELETE FROM statement_vec WHERE subject_node_id = ?", (node_id,))


def sync_node_embedding(
    conn: sqlite3.Connection,
    node_id: int,
    embedder: Embedder,
    *,
    previous_body: str | None = None,
) -> None:
    row = conn.execute(
        "SELECT canonical_name, status FROM nodes WHERE id = ?",
        (node_id,),
    ).fetchone()
    if row is None:
        return
    if str(row["status"]) != "active":
        remove_node_vectors(conn, node_id)
        return
    aliases = _node_aliases_for_embed(conn, node_id)
    body = node_passage_body(str(row["canonical_name"]), aliases)
    if previous_body is not None and previous_body == body:
        return
    vector = embed_passage(embedder, body)
    _check_dimensions(conn, vector)
    conn.execute("DELETE FROM node_vec WHERE node_id = ?", (node_id,))
    conn.execute(
        "INSERT INTO node_vec (node_id, embedding) VALUES (?, ?)",
        (node_id, _serialize_vector(vector)),
    )


def sync_statement_embedding(
    conn: sqlite3.Connection,
    subject_node_id: int,
    predicate: str,
    embedder: Embedder,
    *,
    previous_body: str | None = None,
) -> None:
    row = conn.execute(
        """
        SELECT s.predicate, s.value, s.status, n.status AS node_status
        FROM statements s
        INNER JOIN nodes n ON n.id = s.subject_node_id
        WHERE s.subject_node_id = ? AND s.predicate = ?
        """,
        (subject_node_id, predicate),
    ).fetchone()
    if row is None or str(row["status"]) != "active" or str(row["node_status"]) != "active":
        return
    body = statement_passage_body(str(row["predicate"]), str(row["value"]))
    if previous_body is not None and previous_body == body:
        return
    vector = embed_passage(embedder, body)
    _check_dimensions(conn, vector)
    conn.execute(
        """
        DELETE FROM statement_vec
        WHERE subject_node_id = ? AND predicate = ?
        """,
        (subject_node_id, predicate),
    )
    conn.execute(
        """
        INSERT INTO statement_vec (subject_node_id, predicate, embedding)
        VALUES (?, ?, ?)
        """,
        (subject_node_id, predicate, _serialize_vector(vector)),
    )


def sync_all_statement_embeddings_for_node(
    conn: sqlite3.Connection,
    node_id: int,
    embedder: Embedder,
) -> None:
    for row in conn.execute(
        """
        SELECT predicate FROM statements
        WHERE subject_node_id = ? AND status = 'active'
        """,
        (node_id,),
    ).fetchall():
        sync_statement_embedding(conn, node_id, str(row["predicate"]), embedder)


def ordered_node_vec_hits(
    conn: sqlite3.Connection,
    query_vector: list[float],
    allowed: set[int],
) -> list[int]:
    rows = conn.execute(
        """
        SELECT node_id, distance FROM node_vec
        WHERE embedding MATCH ?
        ORDER BY distance
        LIMIT 4096
        """,
        (_serialize_vector(query_vector),),
    ).fetchall()
    filtered = [
        (float(row["distance"]), int(row["node_id"]))
        for row in rows
        if int(row["node_id"]) in allowed
    ]
    filtered.sort(key=lambda pair: (pair[0], pair[1]))
    return [nid for _, nid in filtered]


def _node_aliases_ordered(conn: sqlite3.Connection, node_id: int) -> list[str]:
    return [
        str(r["alias"])
        for r in conn.execute(
            """
            SELECT alias FROM node_aliases
            WHERE node_id = ?
            ORDER BY created_event_id
            """,
            (node_id,),
        ).fetchall()
    ]


def index_node(
    conn: sqlite3.Connection,
    node_id: int,
    *,
    embedder: Embedder | None = None,
) -> None:
    row = conn.execute(
        "SELECT canonical_name, status FROM nodes WHERE id = ?",
        (node_id,),
    ).fetchone()
    if row is None:
        return
    status = str(row["status"])
    aliases = _node_aliases_ordered(conn, node_id)
    parts = [str(row["canonical_name"]), *aliases]
    folded = " ".join(p.casefold() for p in parts)
    conn.execute("DELETE FROM node_fts WHERE node_id = ?", (node_id,))
    conn.execute(
        "INSERT INTO node_fts (node_id, status, text) VALUES (?, ?, ?)",
        (node_id, status, folded),
    )
    if status != "active":
        remove_node_vectors(conn, node_id)
    elif embedder is not None:
        sync_node_embedding(conn, node_id, embedder)


def index_statement(
    conn: sqlite3.Connection,
    subject_node_id: int,
    predicate: str,
    *,
    embedder: Embedder | None = None,
) -> None:
    row = conn.execute(
        """
        SELECT predicate, value, status FROM statements
        WHERE subject_node_id = ? AND predicate = ?
        """,
        (subject_node_id, predicate),
    ).fetchone()
    conn.execute(
        "DELETE FROM statement_fts WHERE subject_node_id = ? AND predicate = ?",
        (subject_node_id, predicate),
    )
    if row is None or row["status"] != "active":
        return
    text = f"{row['predicate']} {row['value']}".casefold()
    conn.execute(
        """
        INSERT INTO statement_fts (subject_node_id, predicate, status, text)
        VALUES (?, ?, 'active', ?)
        """,
        (subject_node_id, predicate, text),
    )
    if embedder is not None:
        sync_statement_embedding(conn, subject_node_id, predicate, embedder)


def reindex_all_nodes(conn: sqlite3.Connection) -> None:
    for row in conn.execute("SELECT id FROM nodes").fetchall():
        index_node(conn, int(row["id"]))
    for row in conn.execute(
        "SELECT subject_node_id, predicate FROM statements WHERE status = 'active'"
    ).fetchall():
        index_statement(conn, int(row["subject_node_id"]), str(row["predicate"]))


def rrf_order_ids(
    conn: sqlite3.Connection,
    union: set[int],
    *,
    sought_phrase: str,
    sought_words: list[str],
    embedder: Embedder,
    rrf_k: int,
    synonym_phrases: list[str],
) -> list[int]:
    query_vector = embed_query(embedder, sought_phrase)
    for phrase in synonym_phrases:
        embed_query(embedder, phrase)
    list1 = ranked_union_node_fts(conn, sought_words, union)
    list2 = ordered_node_vec_hits(conn, query_vector, union)
    list3 = ranked_union_statement_fts(conn, sought_words, union)
    list4 = ordered_statement_vec_hits(conn, query_vector, union)
    scores: dict[int, float] = {}
    for ranked in (list1, list2, list3, list4):
        for rank, nid in enumerate(ranked, start=1):
            scores[nid] = scores.get(nid, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(union, key=lambda nid: (-scores.get(nid, 0.0), nid))


def ordered_statement_vec_hits(
    conn: sqlite3.Connection,
    query_vector: list[float],
    allowed: set[int],
) -> list[int]:
    rows = conn.execute(
        """
        SELECT subject_node_id, predicate, distance FROM statement_vec
        WHERE embedding MATCH ?
        ORDER BY distance
        LIMIT 4096
        """,
        (_serialize_vector(query_vector),),
    ).fetchall()
    best: dict[int, tuple[float, str]] = {}
    for row in rows:
        sid = int(row["subject_node_id"])
        if sid not in allowed:
            continue
        dist = float(row["distance"])
        pred = str(row["predicate"])
        prev = best.get(sid)
        if prev is None or dist < prev[0] or (dist == prev[0] and pred < prev[1]):
            best[sid] = (dist, pred)
    ordered = sorted(best.items(), key=lambda item: (item[1][0], item[0]))
    return [sid for sid, _ in ordered]


def apply_schema(
    conn: sqlite3.Connection,
    script_path: Path | str,
    *,
    embedding_ai_model: str = DEFAULT_EMBEDDING_MODEL,
) -> None:
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    sql = Path(script_path).read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.execute(
        """
        UPDATE schema_meta
        SET embedding_ai_model = ?, embedding_dimensions = ?
        """,
        (embedding_ai_model, EMBEDDING_DIMENSIONS),
    )


def _canonical_name(conn: sqlite3.Connection, node_id: int) -> str | None:
    row = conn.execute(
        "SELECT canonical_name FROM nodes WHERE id = ?",
        (node_id,),
    ).fetchone()
    return None if row is None else str(row["canonical_name"])


def _build_path(
    conn: sqlite3.Connection,
    parent_id: int,
    ancestor_ids: list[int],
) -> str:
    parent_name = _canonical_name(conn, parent_id)
    if parent_name is None:
        return ""
    parts = [parent_name]
    for aid in ancestor_ids:
        name = _canonical_name(conn, aid)
        if name is not None:
            parts.append(name)
    return ", ".join(parts)


def _ancestor_held(conn: sqlite3.Connection, parent_id: int, ancestor_id: int) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM closure
        WHERE ancestor_id = ? AND descendant_id = ? AND depth > 0
        """,
        (ancestor_id, parent_id),
    ).fetchone()
    return row is not None


def _rebuild_closure(conn: sqlite3.Connection, node_id: int, parent_id: int) -> None:
    conn.execute("DELETE FROM closure WHERE descendant_id = ?", (node_id,))
    conn.execute(
        "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
        (node_id, node_id),
    )
    conn.execute(
        """
        INSERT INTO closure (ancestor_id, descendant_id, depth)
        SELECT ancestor_id, ?, depth + 1
        FROM closure
        WHERE descendant_id = ?
        """,
        (node_id, parent_id),
    )


def apply_locate(conn: sqlite3.Connection, cmd: LocateCommand) -> LocateResult:
    if cmd.command in LATER_COMMANDS:
        return LocateResult(outcome="not_in_slice")
    if cmd.sensitivity == "personal":
        return LocateResult(outcome="not_in_slice")
    if cmd.valid_until is not None:
        return LocateResult(outcome="not_in_slice")

    if cmd.command != "locate":
        return LocateResult(outcome="rejected", reason="bad_command")
    if cmd.relation != PLACED_IN:
        return LocateResult(outcome="rejected", reason="bad_relation")

    if cmd.node_id is not None:
        edge = conn.execute(
            "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
            (cmd.node_id,),
        ).fetchone()
        if edge is not None and int(edge["parent_node_id"]) != cmd.parent_id:
            return LocateResult(outcome="not_in_slice")

    if not conn.execute("SELECT 1 FROM actors WHERE id = ?", (cmd.actor_id,)).fetchone():
        return LocateResult(outcome="rejected", reason="actor_missing")
    if not conn.execute("SELECT 1 FROM chats WHERE id = ?", (cmd.chat_id,)).fetchone():
        return LocateResult(outcome="rejected", reason="chat_missing")
    if cmd.interface_language not in INTERFACE_LANGUAGES:
        return LocateResult(outcome="rejected", reason="bad_language")

    parent = conn.execute(
        "SELECT id, status FROM nodes WHERE id = ?",
        (cmd.parent_id,),
    ).fetchone()
    if parent is None:
        return LocateResult(outcome="rejected", reason="parent_missing")
    if parent["status"] != "active":
        return LocateResult(outcome="rejected", reason="parent_inactive")

    if cmd.node_id is not None:
        if cmd.node_id == cmd.parent_id:
            return LocateResult(outcome="rejected", reason="parent_is_self")
        node = conn.execute(
            "SELECT id, status, canonical_name FROM nodes WHERE id = ?",
            (cmd.node_id,),
        ).fetchone()
        if node is None:
            return LocateResult(outcome="rejected", reason="node_missing")
        if node["status"] != "active":
            return LocateResult(outcome="rejected", reason="node_missing")
        edge = conn.execute(
            "SELECT parent_node_id, relation FROM edges WHERE child_node_id = ?",
            (cmd.node_id,),
        ).fetchone()
        if edge is None:
            return LocateResult(outcome="rejected", reason="node_missing")
        if int(edge["parent_node_id"]) != cmd.parent_id or edge["relation"] != PLACED_IN:
            return LocateResult(outcome="not_in_slice")
        for aid in cmd.ancestors:
            if conn.execute("SELECT 1 FROM nodes WHERE id = ?", (aid,)).fetchone() is None:
                return LocateResult(outcome="rejected", reason="ancestor_missing")
            if not _ancestor_held(conn, cmd.parent_id, aid):
                return LocateResult(outcome="rejected", reason="ancestor_not_held")
        path = _build_path(conn, cmd.parent_id, cmd.ancestors)
        return LocateResult(
            outcome="unchanged",
            node_name=str(node["canonical_name"]),
            parent_name=_canonical_name(conn, cmd.parent_id),
            path=path,
        )

    if not cmd.node_name:
        return LocateResult(outcome="rejected", reason="empty_name")
    if cmd.node_kind not in NODE_KINDS:
        return LocateResult(outcome="rejected", reason="bad_kind")

    for aid in cmd.ancestors:
        if conn.execute("SELECT 1 FROM nodes WHERE id = ?", (aid,)).fetchone() is None:
            return LocateResult(outcome="rejected", reason="ancestor_missing")
        if not _ancestor_held(conn, cmd.parent_id, aid):
            return LocateResult(outcome="rejected", reason="ancestor_not_held")

    parent_name = _canonical_name(conn, cmd.parent_id)
    if parent_name is None:
        return LocateResult(outcome="rejected", reason="parent_missing")
    path = _build_path(conn, cmd.parent_id, cmd.ancestors)

    try:
        with conn:
            conn.execute(
                "INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)",
                (cmd.recorded_at,),
            )
            correlation_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            conn.execute(
                """
                INSERT INTO events (
                    correlation_id, actor_id, chat_id, command, event_type,
                    observed_at, recorded_at, node_kind, canonical_name, sensitivity
                ) VALUES (?, ?, ?, 'locate', 'node_introduced', ?, ?, ?, ?, 'ordinary')
                """,
                (
                    correlation_id,
                    cmd.actor_id,
                    cmd.chat_id,
                    cmd.observed_at,
                    cmd.recorded_at,
                    cmd.node_kind,
                    cmd.node_name,
                ),
            )
            intro_event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            conn.execute(
                """
                INSERT INTO nodes (
                    kind, canonical_name, sensitivity, status,
                    introduced_event_id, status_event_id
                ) VALUES (?, ?, 'ordinary', 'active', ?, ?)
                """,
                (cmd.node_kind, cmd.node_name, intro_event_id, intro_event_id),
            )
            new_node_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            conn.execute(
                """
                INSERT INTO node_aliases (node_id, alias, source, created_event_id)
                VALUES (?, ?, 'canonical', ?)
                """,
                (new_node_id, cmd.node_name, intro_event_id),
            )
            conn.execute(
                """
                INSERT INTO events (
                    correlation_id, actor_id, chat_id, command, event_type,
                    observed_at, recorded_at, node_id, parent_node_id, relation
                ) VALUES (?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, ?)
                """,
                (
                    correlation_id,
                    cmd.actor_id,
                    cmd.chat_id,
                    cmd.observed_at,
                    cmd.recorded_at,
                    new_node_id,
                    cmd.parent_id,
                    PLACED_IN,
                ),
            )
            edge_event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            conn.execute(
                """
                INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
                VALUES (?, ?, ?, ?, NULL)
                """,
                (new_node_id, cmd.parent_id, PLACED_IN, edge_event_id),
            )
            _rebuild_closure(conn, new_node_id, cmd.parent_id)
            index_node(conn, new_node_id)
    except sqlite3.Error:
        raise

    return LocateResult(
        outcome="recorded",
        node_name=cmd.node_name,
        parent_name=parent_name,
        path=path,
    )


def render_locate_reply(result: LocateResult, interface_language: str) -> str | None:
    if result.outcome in ("not_in_slice", "rejected"):
        return None
    if interface_language not in INTERFACE_LANGUAGES:
        return None
    name = result.node_name or ""
    parent = result.parent_name or ""
    path = result.path or ""
    if result.outcome == "recorded":
        if interface_language == "ru":
            line1 = f"Завёл «{name}»."
            line2 = f"Записал: {name} лежит в {parent}. Путь: {path}."
        else:
            line1 = f'Added "{name}".'
            line2 = f"Recorded: {name} is in {parent}. Path: {path}."
        return f"{line1}\n{line2}"
    if result.outcome == "unchanged":
        if interface_language == "ru":
            return f"{name} уже там: {path}."
        return f"{name} is already there: {path}."
    return None


def _command_not_in_slice(cmd: IncomingCommand) -> bool:
    if cmd.command in NOT_IN_SLICE_COMMANDS:
        return True
    if cmd.command == "cancel":
        return False
    if cmd.sensitivity == "personal":
        return cmd.node_id is not None
    return cmd.command == "assert" and cmd.node_id is None and not cmd.lookup


def _resolved_valid_until(
    cmd: IncomingCommand,
    state: _BatchState,
) -> tuple[str | None, CommandResult | None]:
    from findable.retire_restore import resolve_valid_until_instant

    if cmd.valid_until is None:
        return None, None
    raw = resolve_valid_until_instant(cmd.valid_until, state.household_timezone)
    if raw == "bad_validity":
        return None, CommandResult(outcome="rejected", command=cmd.command, reason="bad_validity")
    if raw == "bad_timezone":
        return None, CommandResult(outcome="rejected", command=cmd.command, reason="bad_timezone")
    return raw, None


def _resolve_ancestor_ids(
    conn: sqlite3.Connection,
    cmd: IncomingCommand,
) -> int | list[int] | Literal["ambiguous", "missing"]:
    ids: list[int] = []
    if cmd.lookup and cmd.ancestor_names:
        for name in cmd.ancestor_names:
            hit = resolve_name_to_one(conn, name, [])
            if hit == "ambiguous":
                return "ambiguous"
            if hit == "empty" or hit is None:
                return "missing"
            if isinstance(hit, int):
                ids.append(hit)
    if cmd.ancestors:
        for aid in cmd.ancestors:
            row = conn.execute(
                "SELECT id, status FROM nodes WHERE id = ?",
                (aid,),
            ).fetchone()
            if row is None:
                return "missing"
            if row["status"] != "active":
                return "missing"
            ids.append(int(aid))
    return ids


def _parent_place_clash(
    conn: sqlite3.Connection,
    parent_id: int,
    resolved_ancestor_ids: list[int],
) -> bool:
    """Named place for the parent disagrees with the stored parent chain."""
    if not resolved_ancestor_ids:
        return False
    edge = conn.execute(
        "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
        (parent_id,),
    ).fetchone()
    if edge is None:
        return False
    return any(not _ancestor_held(conn, parent_id, aid) for aid in resolved_ancestor_ids)


def _lookup_parent_conflict(
    conn: sqlite3.Connection,
    subject_id: int,
    parent_id: int,
) -> bool:
    edge = conn.execute(
        "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
        (subject_id,),
    ).fetchone()
    if edge is None:
        return False
    return int(edge["parent_node_id"]) != parent_id


def _resolve_lookup_subject_locate(
    conn: sqlite3.Connection,
    phrase: str,
    ancestor_ids: list[int],
) -> int | Literal["ambiguous", "new_leaf"]:
    words = split_constraint_words(phrase)
    if not words or all(word_unknown(conn, w) for w in words):
        return "new_leaf"
    if any(word_unknown(conn, w) for w in words):
        return "ambiguous"
    hit = resolve_name_to_one(conn, phrase, ancestor_ids)
    if hit == "ambiguous":
        return "ambiguous"
    if hit == "empty" or hit is None:
        return "ambiguous"
    return hit


def _resolve_lookup_subject_write(
    conn: sqlite3.Connection,
    phrase: str,
    ancestor_ids: list[int],
) -> int | Literal["ambiguous", "new_leaf", "not_in_slice"]:
    words = split_constraint_words(phrase)
    if not words:
        return "new_leaf"
    unknown = [w for w in words if word_unknown(conn, w)]
    if unknown:
        if len(unknown) == len(words):
            return "new_leaf"
        return "not_in_slice"
    hit = resolve_name_to_one(conn, phrase, ancestor_ids)
    if hit == "ambiguous":
        return "ambiguous"
    if hit == "empty" or hit is None:
        return "ambiguous"
    return hit


def _ensure_correlation(conn: sqlite3.Connection, state: _BatchState) -> int:
    if state.correlation_id is not None:
        return state.correlation_id
    if state.inbound_message_id is None:
        raise sqlite3.ProgrammingError("inbound message required for correlation")
    conn.execute(
        """
        INSERT INTO correlations (opening_message_id, opened_at)
        VALUES (?, ?)
        """,
        (state.inbound_message_id, state.recorded_at),
    )
    state.correlation_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    return state.correlation_id


def _apply_find_batch(
    conn: sqlite3.Connection,
    cmd: IncomingCommand,
    state: _BatchState,
    *,
    synonym_cap: int,
) -> CommandResult:
    if cmd.command != "find":
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_command")
    if state.interface_language not in INTERFACE_LANGUAGES:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_language")
    phrase = cmd.node_name or ""
    ancestors = list(cmd.ancestors or [])
    find_out = execute_find(
        conn,
        sought_phrase=phrase,
        synonyms=list(cmd.synonyms or []),
        ancestor_ids=ancestors,
        node_kind=cmd.node_kind,
        synonym_cap=synonym_cap,
        embedder=state.embedder,
        rrf_k=state.rrf_k,
        rrf_order=rrf_order_ids if state.embedder is not None else None,
    )
    return CommandResult(
        outcome="answered",
        command=cmd.command,
        find_result=find_out,
    )


def _apply_locate_batch(
    conn: sqlite3.Connection,
    cmd: IncomingCommand,
    state: _BatchState,
) -> CommandResult:
    if cmd.command != "locate":
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_command")
    if cmd.sensitivity == "personal":
        return CommandResult(outcome="not_in_slice", command=cmd.command)
    valid_until, vu_reject = _resolved_valid_until(cmd, state)
    if vu_reject is not None:
        return vu_reject
    if cmd.relation != PLACED_IN:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_relation")

    read_as: str | None = None
    work = cmd
    if cmd.lookup:
        anc = _resolve_ancestor_ids(conn, cmd)
        if anc in ("ambiguous", "missing"):
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        assert isinstance(anc, list)
        if cmd.parent_id is not None and _parent_place_clash(conn, int(cmd.parent_id), anc):
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        subject = _resolve_lookup_subject_locate(conn, cmd.node_name or "", anc)
        if subject == "ambiguous":
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        if isinstance(subject, int) and cmd.parent_id is not None:
            if _lookup_parent_conflict(conn, subject, cmd.parent_id):
                from findable.drafts import _would_cycle, apply_locate_move_existing

                if _would_cycle(conn, subject, int(cmd.parent_id)):
                    return CommandResult(outcome="rejected", command=cmd.command, reason="cycle")
                row = conn.execute(
                    "SELECT canonical_name FROM nodes WHERE id = ?",
                    (subject,),
                ).fetchone()
                read_as = str(row["canonical_name"]) if row else cmd.node_name
                return apply_locate_move_existing(conn, state, cmd, subject, read_as=read_as)
            row = conn.execute(
                "SELECT canonical_name FROM nodes WHERE id = ?",
                (subject,),
            ).fetchone()
            read_as = str(row["canonical_name"]) if row else cmd.node_name
            work = IncomingCommand(
                command=cmd.command,
                sensitivity=cmd.sensitivity,
                relation=cmd.relation,
                parent_id=cmd.parent_id,
                ancestors=anc,
                node_id=subject,
                node_name=cmd.node_name,
                node_kind=cmd.node_kind,
                lookup=False,
            )
        else:
            work = IncomingCommand(
                command=cmd.command,
                sensitivity=cmd.sensitivity,
                relation=cmd.relation,
                parent_id=cmd.parent_id,
                ancestors=anc,
                node_id=None,
                node_name=cmd.node_name,
                node_kind=cmd.node_kind,
                lookup=False,
            )

    if work.node_id is not None:
        edge = conn.execute(
            "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
            (work.node_id,),
        ).fetchone()
        if (
            edge is not None
            and work.parent_id is not None
            and int(edge["parent_node_id"]) != work.parent_id
        ):
            from findable.drafts import _would_cycle, apply_locate_move_existing

            if _would_cycle(conn, work.node_id, int(work.parent_id)):
                return CommandResult(outcome="rejected", command=cmd.command, reason="cycle")
            return apply_locate_move_existing(
                conn,
                state,
                work,
                int(work.node_id),
                read_as=read_as,
            )

    if not conn.execute("SELECT 1 FROM actors WHERE id = ?", (state.actor_id,)).fetchone():
        return CommandResult(outcome="rejected", command=cmd.command, reason="actor_missing")
    if not conn.execute("SELECT 1 FROM chats WHERE id = ?", (state.chat_id,)).fetchone():
        return CommandResult(outcome="rejected", command=cmd.command, reason="chat_missing")
    if state.interface_language not in INTERFACE_LANGUAGES:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_language")

    if work.parent_id is None:
        return CommandResult(outcome="rejected", command=cmd.command, reason="parent_missing")

    parent = conn.execute(
        "SELECT id, status FROM nodes WHERE id = ?",
        (work.parent_id,),
    ).fetchone()
    if parent is None:
        return CommandResult(outcome="rejected", command=cmd.command, reason="parent_missing")
    if parent["status"] != "active":
        return CommandResult(outcome="rejected", command=cmd.command, reason="parent_inactive")

    ancestors = work.ancestors or []

    if work.node_id is not None:
        if work.node_id == work.parent_id:
            return CommandResult(outcome="rejected", command=cmd.command, reason="parent_is_self")
        node = conn.execute(
            "SELECT id, status, canonical_name FROM nodes WHERE id = ?",
            (work.node_id,),
        ).fetchone()
        if node is None:
            return CommandResult(outcome="rejected", command=cmd.command, reason="node_missing")
        if node["status"] != "active":
            return CommandResult(outcome="rejected", command=cmd.command, reason="node_missing")
        edge = conn.execute(
            "SELECT parent_node_id, relation FROM edges WHERE child_node_id = ?",
            (work.node_id,),
        ).fetchone()
        if edge is None:
            return CommandResult(outcome="rejected", command=cmd.command, reason="node_missing")
        if int(edge["parent_node_id"]) != work.parent_id or edge["relation"] != PLACED_IN:
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        for aid in ancestors:
            if conn.execute("SELECT 1 FROM nodes WHERE id = ?", (aid,)).fetchone() is None:
                return CommandResult(
                    outcome="rejected", command=cmd.command, reason="ancestor_missing"
                )
            if not _ancestor_held(conn, work.parent_id, aid):
                return CommandResult(
                    outcome="rejected", command=cmd.command, reason="ancestor_not_held"
                )
        path = _build_path(conn, work.parent_id, ancestors)
        if valid_until is not None:
            return CommandResult(
                outcome="rejected",
                command=cmd.command,
                reason="validity_without_write",
            )
        return CommandResult(
            outcome="unchanged",
            command=cmd.command,
            node_name=str(node["canonical_name"]),
            parent_name=_canonical_name(conn, work.parent_id),
            path=path,
            read_as=read_as,
        )

    node_name = work.node_name or ""
    if not node_name:
        return CommandResult(outcome="rejected", command=cmd.command, reason="empty_name")
    if work.node_kind not in NODE_KINDS:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_kind")

    for aid in ancestors:
        if conn.execute("SELECT 1 FROM nodes WHERE id = ?", (aid,)).fetchone() is None:
            return CommandResult(outcome="rejected", command=cmd.command, reason="ancestor_missing")
        if not _ancestor_held(conn, work.parent_id, aid):
            return CommandResult(
                outcome="rejected", command=cmd.command, reason="ancestor_not_held"
            )

    parent_name = _canonical_name(conn, work.parent_id)
    if parent_name is None:
        return CommandResult(outcome="rejected", command=cmd.command, reason="parent_missing")
    path = _build_path(conn, work.parent_id, ancestors)
    correlation_id = _ensure_correlation(conn, state)
    inbound_id = state.inbound_message_id
    if inbound_id is None:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_command")

    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
            observed_at, recorded_at, node_kind, canonical_name, sensitivity, parser_ai_model
        ) VALUES (?, ?, ?, ?, 'locate', 'node_introduced', ?, ?, ?, ?, 'ordinary', ?)
        """,
        (
            correlation_id,
            state.actor_id,
            state.chat_id,
            inbound_id,
            state.observed_at,
            state.recorded_at,
            work.node_kind,
            node_name,
            state.parser_ai_model,
        ),
    )
    intro_event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO nodes (
            kind, canonical_name, sensitivity, status,
            introduced_event_id, status_event_id
        ) VALUES (?, ?, 'ordinary', 'active', ?, ?)
        """,
        (work.node_kind, node_name, intro_event_id, intro_event_id),
    )
    new_node_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO node_aliases (node_id, alias, source, created_event_id)
        VALUES (?, ?, 'canonical', ?)
        """,
        (new_node_id, node_name, intro_event_id),
    )
    index_node(conn, new_node_id, embedder=state.embedder)
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
            observed_at, recorded_at, node_id, parent_node_id, relation, valid_until,
            parser_ai_model
        ) VALUES (?, ?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            correlation_id,
            state.actor_id,
            state.chat_id,
            inbound_id,
            state.observed_at,
            state.recorded_at,
            new_node_id,
            work.parent_id,
            PLACED_IN,
            valid_until,
            state.parser_ai_model,
        ),
    )
    edge_event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
        VALUES (?, ?, ?, ?, ?)
        """,
        (new_node_id, work.parent_id, PLACED_IN, edge_event_id, valid_until),
    )
    _rebuild_closure(conn, new_node_id, int(work.parent_id))

    canonical_row = conn.execute(
        "SELECT canonical_name FROM nodes WHERE id = ?",
        (new_node_id,),
    ).fetchone()
    read_name = str(canonical_row["canonical_name"]) if canonical_row else node_name

    return CommandResult(
        outcome="recorded",
        command=cmd.command,
        node_id=new_node_id,
        node_name=node_name,
        parent_name=parent_name,
        path=path,
        read_as=read_as or (read_name if cmd.lookup else None),
    )


def _apply_assert_batch(
    conn: sqlite3.Connection,
    cmd: IncomingCommand,
    state: _BatchState,
) -> CommandResult:
    if cmd.command != "assert":
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_command")

    valid_until, vu_reject = _resolved_valid_until(cmd, state)
    if vu_reject is not None:
        return vu_reject

    if not conn.execute("SELECT 1 FROM actors WHERE id = ?", (state.actor_id,)).fetchone():
        return CommandResult(outcome="rejected", command=cmd.command, reason="actor_missing")
    if not conn.execute("SELECT 1 FROM chats WHERE id = ?", (state.chat_id,)).fetchone():
        return CommandResult(outcome="rejected", command=cmd.command, reason="chat_missing")
    if state.interface_language not in INTERFACE_LANGUAGES:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_language")

    read_as: str | None = None
    node_id = cmd.node_id
    ancestors = list(cmd.ancestors or [])

    if cmd.lookup:
        anc = _resolve_ancestor_ids(conn, cmd)
        if anc in ("ambiguous", "missing"):
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        assert isinstance(anc, list)
        if cmd.parent_id is not None and _parent_place_clash(conn, int(cmd.parent_id), anc):
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        subject = _resolve_lookup_subject_write(conn, cmd.node_name or "", anc)
        if subject in ("ambiguous", "not_in_slice"):
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        if subject == "new_leaf":
            return CommandResult(outcome="not_in_slice", command=cmd.command)
        if isinstance(subject, int):
            if cmd.parent_id is not None and _lookup_parent_conflict(conn, subject, cmd.parent_id):
                return CommandResult(outcome="not_in_slice", command=cmd.command)
            row = conn.execute(
                "SELECT canonical_name FROM nodes WHERE id = ?",
                (subject,),
            ).fetchone()
            read_as = str(row["canonical_name"]) if row else cmd.node_name
            node_id = subject
            ancestors = anc

    if node_id is None:
        return CommandResult(outcome="rejected", command=cmd.command, reason="node_missing")

    node = conn.execute(
        "SELECT id, status, canonical_name FROM nodes WHERE id = ?",
        (node_id,),
    ).fetchone()
    if node is None:
        return CommandResult(outcome="rejected", command=cmd.command, reason="node_missing")
    if node["status"] != "active":
        return CommandResult(outcome="rejected", command=cmd.command, reason="node_inactive")

    predicate = cmd.predicate or ""
    value = cmd.value or ""
    if not predicate:
        return CommandResult(outcome="rejected", command=cmd.command, reason="empty_predicate")
    if not value:
        return CommandResult(outcome="rejected", command=cmd.command, reason="empty_value")

    for aid in ancestors:
        if conn.execute("SELECT 1 FROM nodes WHERE id = ?", (aid,)).fetchone() is None:
            return CommandResult(outcome="rejected", command=cmd.command, reason="ancestor_missing")
        if not _ancestor_held(conn, int(node_id), aid):
            return CommandResult(
                outcome="rejected", command=cmd.command, reason="ancestor_not_held"
            )

    canonical = str(node["canonical_name"])
    existing = conn.execute(
        """
        SELECT value FROM statements
        WHERE subject_node_id = ? AND predicate = ? AND status = 'active'
        """,
        (node_id, predicate),
    ).fetchone()
    if existing is not None and str(existing["value"]) == value:
        return CommandResult(
            outcome="unchanged",
            command=cmd.command,
            node_name=canonical,
            predicate=predicate,
            statement_value=value,
            read_as=read_as,
        )

    correlation_id = _ensure_correlation(conn, state)
    inbound_id = state.inbound_message_id
    if inbound_id is None:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_command")

    heard_alias = state.pending_heard_alias
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
            observed_at, recorded_at, node_id, statement_predicate, statement_value,
            sensitivity, heard_alias, valid_until, parser_ai_model
        ) VALUES (?, ?, ?, ?, 'assert', 'statement_set', ?, ?, ?, ?, ?, 'ordinary', ?, ?, ?)
        """,
        (
            correlation_id,
            state.actor_id,
            state.chat_id,
            inbound_id,
            state.observed_at,
            state.recorded_at,
            node_id,
            predicate,
            value,
            heard_alias,
            valid_until,
            state.parser_ai_model,
        ),
    )
    event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO statements (
            subject_node_id, predicate, value, sensitivity, status,
            valid_until, event_id, expired_event_id
        ) VALUES (?, ?, ?, 'ordinary', 'active', ?, ?, NULL)
        ON CONFLICT (subject_node_id, predicate) DO UPDATE SET
            value = excluded.value,
            sensitivity = excluded.sensitivity,
            status = excluded.status,
            valid_until = excluded.valid_until,
            event_id = excluded.event_id,
            expired_event_id = excluded.expired_event_id
        """,
        (node_id, predicate, value, valid_until, event_id),
    )
    index_statement(conn, int(node_id), predicate, embedder=state.embedder)

    return CommandResult(
        outcome="recorded",
        command=cmd.command,
        node_name=canonical,
        predicate=predicate,
        statement_value=value,
        read_as=read_as,
    )


def _apply_secret(cmd: IncomingCommand) -> CommandResult:
    kind = cmd.secret_kind or ""
    if kind not in SECRET_KINDS:
        return CommandResult(outcome="rejected", command=cmd.command, reason="bad_secret_kind")
    return CommandResult(outcome="refused", command=cmd.command, secret_kind=kind)


def _load_inbound_message_id(
    conn: sqlite3.Connection, chat_id: int, telegram_message_id: str
) -> int | None:
    row = conn.execute(
        """
        SELECT id FROM inbound_messages
        WHERE chat_id = ? AND telegram_message_id = ?
        """,
        (chat_id, telegram_message_id),
    ).fetchone()
    if row is None:
        return None
    return int(row["id"])


def _maybe_routed_heard_alias(
    conn: sqlite3.Connection,
    state: _BatchState,
    cmd: IncomingCommand,
    result: CommandResult,
) -> None:
    if state.parser_ai_model is None or not cmd.lookup or not cmd.node_name:
        return
    from findable.drafts import _apply_heard_alias, _heard_alias_needed

    node_id = result.node_id
    if node_id is None and result.read_as:
        row = conn.execute(
            "SELECT id FROM nodes WHERE lower(canonical_name) = lower(?) AND status = 'active'",
            (result.read_as,),
        ).fetchone()
        if row is not None:
            node_id = int(row["id"])
    if node_id is None:
        return
    if not _heard_alias_needed(conn, int(node_id), cmd.node_name):
        return
    correlation_id = state.correlation_id
    if correlation_id is None:
        return
    state.pending_heard_alias = cmd.node_name
    _apply_heard_alias(conn, state, int(node_id), cmd.node_name, correlation_id)
    state.pending_heard_alias = None


def apply_commands(
    conn: sqlite3.Connection,
    *,
    actor_id: int,
    chat_id: int,
    interface_language: str,
    observed_at: str,
    recorded_at: str,
    telegram_message_id: str,
    commands: list[IncomingCommand],
    command_cap: int,
    synonym_cap: int = 4,
    reply_to_telegram_message_id: str | None = None,
    draft_ttl_hours: int = 24,
    household_timezone: str | None = None,
    embedder: Embedder | None = None,
    rrf_k: int = 60,
    parser_ai_model: str | None = None,
    inbound_already_recorded: bool = False,
    open_draft_id: int | None = None,
) -> ApplyCommandsResult:
    if len(commands) > command_cap:
        return ApplyCommandsResult(batch_outcome="over_cap", batch_reason="over_cap")
    if len(commands) == 0:
        return ApplyCommandsResult(batch_outcome="empty_batch", batch_reason="empty_batch")

    results: list[CommandResult] = []
    state = _BatchState(
        actor_id=actor_id,
        chat_id=chat_id,
        interface_language=interface_language,
        observed_at=observed_at,
        recorded_at=recorded_at,
        household_timezone=household_timezone,
        embedder=embedder,
        rrf_k=rrf_k,
        parser_ai_model=parser_ai_model,
    )

    existing_inbound = _load_inbound_message_id(conn, chat_id, telegram_message_id)
    if existing_inbound is not None and not inbound_already_recorded:
        return ApplyCommandsResult(batch_outcome="duplicate", batch_reason="duplicate")

    try:
        with conn:
            if inbound_already_recorded:
                if existing_inbound is None:
                    return ApplyCommandsResult(batch_outcome="duplicate", batch_reason="duplicate")
                state.inbound_message_id = existing_inbound
            else:
                conn.execute(
                    """
                    INSERT INTO inbound_messages (
                        chat_id, telegram_message_id, reply_to_telegram_message_id,
                        actor_id, observed_at, received_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chat_id,
                        telegram_message_id,
                        reply_to_telegram_message_id,
                        actor_id,
                        observed_at,
                        recorded_at,
                    ),
                )
                state.inbound_message_id = int(
                    conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                )

            stop = False
            for index, cmd in enumerate(commands):
                if stop:
                    break
                if cmd.sensitivity == "secret":
                    secret_result = _apply_secret(cmd)
                    results.append(secret_result)
                    if secret_result.outcome == "refused" and secret_result.secret_kind:
                        conn.execute(
                            """
                            INSERT INTO ops_events (kind, detail_json)
                            VALUES ('secret_refusal', ?)
                            """,
                            (json.dumps({"secret_kind": secret_result.secret_kind}),),
                        )
                    if secret_result.outcome == "rejected":
                        stop = True
                    continue
                if cmd.command == "cancel":
                    if open_draft_id is not None:
                        from findable.drafts import cancel_open_draft_by_id

                        cancel_open_draft_by_id(conn, open_draft_id, state, recorded_at=recorded_at)
                        results.append(
                            CommandResult(
                                outcome="answered",
                                command="cancel",
                                reason="question_dropped",
                            )
                        )
                        stop = True
                        continue
                    results.append(
                        CommandResult(
                            outcome="answered", command="cancel", reason="nothing_to_cancel"
                        )
                    )
                    continue
                if cmd.sensitivity == "personal":
                    from findable.drafts import try_open_draft_for_command

                    opened = try_open_draft_for_command(
                        conn,
                        cmd,
                        state,
                        command_index=index,
                        all_commands=commands,
                        committed=tuple(results),
                        opening_telegram_message_id=telegram_message_id,
                        draft_ttl_hours=draft_ttl_hours,
                    )
                    if opened is not None:
                        return ApplyCommandsResult(
                            batch_outcome="applied",
                            results=tuple(results),
                            draft_body=opened.body,
                            draft_id=opened.draft_id,
                            outbox_id=opened.outbox_id,
                        )
                if cmd.command == "retire":
                    from findable.drafts import try_open_draft_for_command
                    from findable.retire_restore import apply_retire

                    opened = try_open_draft_for_command(
                        conn,
                        cmd,
                        state,
                        command_index=index,
                        all_commands=commands,
                        committed=tuple(results),
                        opening_telegram_message_id=telegram_message_id,
                        draft_ttl_hours=draft_ttl_hours,
                    )
                    if opened is not None:
                        return ApplyCommandsResult(
                            batch_outcome="applied",
                            results=tuple(results),
                            draft_body=opened.body,
                            draft_id=opened.draft_id,
                            outbox_id=opened.outbox_id,
                        )
                    result = apply_retire(conn, cmd, state)
                    results.append(result)
                    if result.outcome in ("rejected", "not_in_slice"):
                        stop = True
                    continue
                if cmd.command == "restore":
                    from findable.drafts import try_open_draft_for_command
                    from findable.retire_restore import apply_restore

                    opened = try_open_draft_for_command(
                        conn,
                        cmd,
                        state,
                        command_index=index,
                        all_commands=commands,
                        committed=tuple(results),
                        opening_telegram_message_id=telegram_message_id,
                        draft_ttl_hours=draft_ttl_hours,
                    )
                    if opened is not None:
                        return ApplyCommandsResult(
                            batch_outcome="applied",
                            results=tuple(results),
                            draft_body=opened.body,
                            draft_id=opened.draft_id,
                            outbox_id=opened.outbox_id,
                        )
                    result = apply_restore(conn, cmd, state)
                    results.append(result)
                    if result.outcome in ("rejected", "not_in_slice"):
                        stop = True
                    continue
                if _command_not_in_slice(cmd):
                    results.append(CommandResult(outcome="not_in_slice", command=cmd.command))
                    stop = True
                    continue
                if cmd.command == "locate":
                    result = _apply_locate_batch(conn, cmd, state)
                elif cmd.command == "assert":
                    result = _apply_assert_batch(conn, cmd, state)
                elif cmd.command == "find":
                    result = _apply_find_batch(conn, cmd, state, synonym_cap=synonym_cap)
                else:
                    result = CommandResult(
                        outcome="rejected", command=cmd.command, reason="bad_command"
                    )
                results.append(result)
                if result.outcome in ("recorded", "unchanged", "answered"):
                    _maybe_routed_heard_alias(conn, state, cmd, result)
                if result.outcome in ("rejected", "not_in_slice"):
                    if result.outcome == "not_in_slice":
                        from findable.drafts import try_open_draft_for_command

                        opened = try_open_draft_for_command(
                            conn,
                            cmd,
                            state,
                            command_index=index,
                            all_commands=commands,
                            committed=tuple(results[:-1]),
                            opening_telegram_message_id=telegram_message_id,
                            draft_ttl_hours=draft_ttl_hours,
                        )
                        if opened is not None:
                            return ApplyCommandsResult(
                                batch_outcome="applied",
                                results=tuple(results[:-1]),
                                draft_body=opened.body,
                                draft_id=opened.draft_id,
                                outbox_id=opened.outbox_id,
                            )
                    stop = True
    except (sqlite3.Error, EmbeddingDimensionError):
        raise

    return ApplyCommandsResult(batch_outcome="applied", results=tuple(results))


def _render_assert_reply(result: CommandResult, interface_language: str) -> str | None:
    if result.outcome not in ("recorded", "unchanged"):
        return None
    name = result.node_name or ""
    pred = result.predicate or ""
    val = result.statement_value or ""
    if interface_language == "ru":
        if result.outcome == "recorded":
            return f"Записал: у «{name}» {pred} — {val}."
        return f"Уже записал: у «{name}» {pred} — {val}."
    if result.outcome == "recorded":
        return f'Recorded: "{name}", {pred} — {val}.'
    return f'Already recorded: "{name}", {pred} — {val}.'


def _render_refused_reply(result: CommandResult, interface_language: str) -> str | None:
    if result.outcome != "refused" or result.secret_kind is None:
        return None
    labels = SECRET_KIND_LABELS.get(result.secret_kind)
    if labels is None:
        return None
    ru_label, en_label = labels
    if interface_language == "ru":
        return f"{ru_label} не сохраняю."
    return f"I don't keep a {en_label}."


def _retired_line(
    conn: sqlite3.Connection,
    node_id: int,
    interface_language: str,
) -> str:
    name, path = where_path(conn, node_id)
    event = conn.execute(
        """
        SELECT e.recorded_at, e.cause_event_id, a.display_name, a.kind
        FROM events e
        INNER JOIN actors a ON a.id = e.actor_id
        WHERE e.event_type = 'node_retired' AND e.node_id = ?
        ORDER BY e.id DESC
        LIMIT 1
        """,
        (node_id,),
    ).fetchone()
    trace = ""
    if event is None:
        who = "участник" if interface_language == "ru" else "a member"
        when = ""
    else:
        cause_id = event["cause_event_id"]
        if cause_id is not None:
            cause_row = conn.execute(
                """
                SELECT node_id FROM events
                WHERE id = ? AND event_type = 'node_retired'
                """,
                (int(cause_id),),
            ).fetchone()
            if cause_row is not None:
                cause_name = _canonical_name(conn, int(cause_row["node_id"])) or ""
                if interface_language == "ru":
                    trace = f" вместе с «{cause_name}»"
                else:
                    trace = f' with "{cause_name}"'
        dn = event["display_name"]
        if event["kind"] == "system":
            who = "планировщик" if interface_language == "ru" else "scheduler"
        elif dn:
            who = str(dn)
        else:
            who = "участник" if interface_language == "ru" else "a member"
        when = str(event["recorded_at"])
    if interface_language == "ru":
        return f"{name} выбыла{trace}. Последнее место: {path}. {who}, {when}."
    return f"{name} retired{trace}. Last place: {path}. {who}, {when}."


def _render_find_reply(
    conn: sqlite3.Connection,
    result: CommandResult,
    interface_language: str,
) -> str | None:
    if result.outcome != "answered" or result.find_result is None:
        return None
    fr = result.find_result
    if fr.kind == "nothing":
        if interface_language == "ru":
            return "Такой вещи нет."
        return "There is no such thing."
    pieces: list[str] = []
    if fr.kind == "similar":
        words = ", ".join(w for w in fr.unknown_words)
        for line in fr.lines:
            if interface_language == "ru":
                pieces.append(
                    f"Точного совпадения нет: нет «{words}». Похожие: {line.name}: {line.path}."
                )
            else:
                pieces.append(f'No exact match: no "{words}". Similar: {line.name}: {line.path}.')
        return "\n".join(pieces)
    if fr.kind == "retired":
        for line in fr.lines:
            pieces.append(_retired_line(conn, line.node_id, interface_language))
        return "\n".join(pieces)
    for line in fr.lines:
        if fr.kind == "several":
            if interface_language == "ru":
                pieces.append(f"Нашёл несколько. {line.name}: {line.path}.")
            else:
                pieces.append(f"Found several. {line.name}: {line.path}.")
        else:
            if interface_language == "ru":
                pieces.append(f"{line.name}: {line.path}.")
            else:
                pieces.append(f"{line.name}: {line.path}.")
    return "\n".join(pieces)


def _lookup_prefix(result: CommandResult, interface_language: str) -> str | None:
    if result.read_as is None:
        return None
    if interface_language == "ru":
        return f"Понял как «{result.read_as}»."
    return f'Read this as "{result.read_as}".'


def render_command_replies(
    conn: sqlite3.Connection,
    results: tuple[CommandResult, ...] | list[CommandResult],
    interface_language: str,
) -> str:
    lines: list[str] = []
    for result in results:
        pieces: list[str] = []
        lookup_line = _lookup_prefix(result, interface_language)
        if lookup_line:
            pieces.append(lookup_line)
        if result.outcome == "refused":
            refused = _render_refused_reply(result, interface_language)
            if refused:
                pieces.append(refused)
        elif result.command == "find" and result.outcome == "answered":
            find_piece = _render_find_reply(conn, result, interface_language)
            if find_piece:
                pieces.append(find_piece)
        elif result.command == "locate" and result.outcome in ("recorded", "unchanged"):
            locate = LocateResult(
                outcome=result.outcome,
                node_name=result.node_name,
                parent_name=result.parent_name,
                path=result.path,
            )
            locate_piece = render_locate_reply(locate, interface_language)
            if locate_piece:
                pieces.append(locate_piece)
        elif result.command == "assert":
            assert_piece = _render_assert_reply(result, interface_language)
            if assert_piece:
                pieces.append(assert_piece)
        elif (
            result.command == "retire"
            and result.outcome == "recorded"
            and result.node_id is not None
        ):
            from findable.retire_restore import render_retired_done

            pieces.append(render_retired_done(conn, int(result.node_id), [], interface_language))
        elif result.command == "restore" and result.outcome == "recorded":
            from findable.retire_restore import render_active_again

            if result.node_id is not None:
                pieces.append(render_active_again(conn, int(result.node_id), interface_language))
            elif result.node_name and result.path is not None:
                if interface_language == "en":
                    pieces.append(f"Active again: {result.node_name}. Path: {result.path}.")
                else:
                    pieces.append(f"Снова актуальна: {result.node_name}. Путь: {result.path}.")
        elif result.command == "cancel" and result.reason == "question_dropped":
            if interface_language == "en":
                pieces.append("Dropped the question and recorded nothing for it.")
            else:
                pieces.append("Вопрос снял, ничего по нему не записал.")
        elif result.command == "cancel" and result.reason == "nothing_to_cancel":
            if interface_language == "en":
                pieces.append("There is nothing to cancel.")
            else:
                pieces.append("Отменять нечего.")
        if pieces:
            lines.append("\n".join(pieces))
    return "\n".join(lines)


def telegram_upsert_chat(
    conn: DbConnection,
    *,
    telegram_chat_id: str,
    title: str | None,
    introduced_at: str,
) -> int:
    row = conn.execute(
        "SELECT id FROM chats WHERE telegram_chat_id = ?",
        (telegram_chat_id,),
    ).fetchone()
    if row is not None:
        return int(row["id"])
    conn.execute(
        """
        INSERT INTO chats (telegram_chat_id, title, introduced_at)
        VALUES (?, ?, ?)
        """,
        (telegram_chat_id, title, introduced_at),
    )
    return int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])


def telegram_upsert_actor(
    conn: DbConnection,
    *,
    telegram_user_id: str,
    display_name: str | None,
    introduced_at: str,
) -> int:
    row = conn.execute(
        "SELECT id FROM actors WHERE telegram_user_id = ?",
        (telegram_user_id,),
    ).fetchone()
    if row is not None:
        return int(row["id"])
    conn.execute(
        """
        INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at)
        VALUES ('human', ?, ?, ?)
        """,
        (telegram_user_id, display_name, introduced_at),
    )
    return int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])


def telegram_has_inbound(conn: DbConnection, *, chat_id: int, telegram_message_id: str) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM inbound_messages
        WHERE chat_id = ? AND telegram_message_id = ?
        """,
        (chat_id, telegram_message_id),
    ).fetchone()
    return row is not None


def telegram_insert_inbound_only(
    conn: DbConnection,
    *,
    chat_id: int,
    telegram_message_id: str,
    reply_to_telegram_message_id: str | None,
    actor_id: int,
    observed_at: str,
    received_at: str,
) -> None:
    conn.execute(
        """
        INSERT INTO inbound_messages (
            chat_id, telegram_message_id, reply_to_telegram_message_id,
            actor_id, observed_at, received_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            chat_id,
            telegram_message_id,
            reply_to_telegram_message_id,
            actor_id,
            observed_at,
            received_at,
        ),
    )


def telegram_insert_notify_outbox(
    conn: DbConnection,
    *,
    chat_id: int,
    body: str,
    reply_to_telegram_message_id: str,
    draft_id: int | None = None,
) -> int:
    conn.execute(
        """
        INSERT INTO outbox (
            kind, body, chat_id, draft_id, reply_to_telegram_message_id,
            attempt_count
        ) VALUES ('notify', ?, ?, ?, ?, 0)
        """,
        (body, chat_id, draft_id, reply_to_telegram_message_id),
    )
    return int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])


def telegram_chat_telegram_id(conn: DbConnection, chat_id: int) -> str:
    row = conn.execute(
        "SELECT telegram_chat_id FROM chats WHERE id = ?",
        (chat_id,),
    ).fetchone()
    if row is None:
        raise sqlite3.ProgrammingError("unknown chat_id")
    return str(row["telegram_chat_id"])
