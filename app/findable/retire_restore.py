"""Retire, restore, and expire_due for slice 5."""

from __future__ import annotations

from typing import Any, Literal

from findable.coverage import where_path
from findable.store import (
    PLACED_IN,
    CommandResult,
    DbConnection,
    IncomingCommand,
    _BatchState,
    _canonical_name,
    index_node,
    index_statement,
    sync_all_statement_embeddings_for_node,
)
from findable.store import _ensure_correlation as ensure_correlation
from findable.validity import civil_date_to_utc_instant, validity_field_kind


def _rebuild_closure_subtree(conn: DbConnection, root_id: int, new_parent_id: int) -> None:
    from findable.drafts import _rebuild_closure_subtree as rebuild

    rebuild(conn, root_id, new_parent_id)


def _would_cycle(conn: DbConnection, subject_id: int, new_parent_id: int) -> bool:
    from findable.drafts import _would_cycle as would_cycle

    return would_cycle(conn, subject_id, new_parent_id)


def _active_children(conn: DbConnection, node_id: int) -> list[int]:
    return [
        int(r["child_node_id"])
        for r in conn.execute(
            """
            SELECT e.child_node_id FROM edges e
            INNER JOIN nodes n ON n.id = e.child_node_id
            WHERE e.parent_node_id = ? AND n.status = 'active'
            """,
            (node_id,),
        ).fetchall()
    ]


def _write_node_retired(
    conn: DbConnection,
    *,
    state: _BatchState,
    correlation_id: int,
    node_id: int,
    command: str,
    cause_event_id: int | None,
) -> int:
    inbound_id = state.inbound_message_id
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, cause_event_id, actor_id, chat_id, inbound_message_id,
            command, event_type, observed_at, recorded_at, node_id
        ) VALUES (?, ?, ?, ?, ?, ?, 'node_retired', ?, ?, ?)
        """,
        (
            correlation_id,
            cause_event_id,
            state.actor_id,
            state.chat_id,
            inbound_id,
            command,
            state.observed_at,
            state.recorded_at,
            node_id,
        ),
    )
    event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        UPDATE nodes SET status = 'retired', status_event_id = ?
        WHERE id = ?
        """,
        (event_id, node_id),
    )
    index_node(conn, node_id, embedder=state.embedder)
    return event_id


def render_retired_done(
    conn: DbConnection,
    parent_id: int,
    retired_child_ids: list[int],
    interface_language: str,
) -> str:
    name = _canonical_name(conn, parent_id) or ""
    if retired_child_ids:
        children = ", ".join(_canonical_name(conn, c) or "" for c in sorted(retired_child_ids))
    else:
        children = ""
    if interface_language == "en":
        return f"Retired: {name}. With it: {children}."
    return f"Выбыла: {name}. Вместе с ней: {children}."


def render_active_again(conn: DbConnection, node_id: int, interface_language: str) -> str:
    name, path = where_path(conn, node_id)
    if interface_language == "en":
        return f"Active again: {name}. Path: {path}."
    return f"Снова актуальна: {name}. Путь: {path}."


def apply_retire(
    conn: DbConnection,
    cmd: IncomingCommand,
    state: _BatchState,
) -> CommandResult:
    if cmd.node_id is None:
        return CommandResult(outcome="rejected", command="retire", reason="node_missing")
    node_id = int(cmd.node_id)
    row = conn.execute("SELECT status FROM nodes WHERE id = ?", (node_id,)).fetchone()
    if row is None:
        return CommandResult(outcome="rejected", command="retire", reason="node_missing")
    if str(row["status"]) == "retired":
        return CommandResult(outcome="rejected", command="retire", reason="already_retired")
    if _active_children(conn, node_id):
        return CommandResult(outcome="not_in_slice", command="retire")
    correlation_id = ensure_correlation(conn, state)
    _write_node_retired(
        conn,
        state=state,
        correlation_id=correlation_id,
        node_id=node_id,
        command="retire",
        cause_event_id=None,
    )
    name = _canonical_name(conn, node_id)
    return CommandResult(
        outcome="recorded",
        command="retire",
        node_id=node_id,
        node_name=name,
    )


def apply_restore(
    conn: DbConnection,
    cmd: IncomingCommand,
    state: _BatchState,
) -> CommandResult:
    if cmd.node_id is None:
        return CommandResult(outcome="rejected", command="restore", reason="node_missing")
    node_id = int(cmd.node_id)
    row = conn.execute("SELECT status FROM nodes WHERE id = ?", (node_id,)).fetchone()
    if row is None:
        return CommandResult(outcome="rejected", command="restore", reason="node_missing")
    if str(row["status"]) == "active":
        return CommandResult(outcome="rejected", command="restore", reason="already_active")

    edge = conn.execute(
        "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
        (node_id,),
    ).fetchone()
    target_parent: int | None = cmd.parent_id
    if target_parent is None and edge is not None:
        parent_id = int(edge["parent_node_id"])
        parent_row = conn.execute(
            "SELECT status FROM nodes WHERE id = ?",
            (parent_id,),
        ).fetchone()
        if parent_row is not None and str(parent_row["status"]) == "active":
            target_parent = parent_id
        else:
            return CommandResult(outcome="not_in_slice", command="restore")

    if target_parent is None:
        return CommandResult(outcome="not_in_slice", command="restore")

    parent_row = conn.execute(
        "SELECT status FROM nodes WHERE id = ?",
        (target_parent,),
    ).fetchone()
    if parent_row is None or str(parent_row["status"]) != "active":
        return CommandResult(outcome="not_in_slice", command="restore")

    if _would_cycle(conn, node_id, int(target_parent)):
        return CommandResult(outcome="rejected", command="restore", reason="cycle")

    correlation_id = ensure_correlation(conn, state)
    inbound_id = state.inbound_message_id
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, inbound_message_id,
            command, event_type, observed_at, recorded_at, node_id
        ) VALUES (?, ?, ?, ?, 'restore', 'node_restored', ?, ?, ?)
        """,
        (
            correlation_id,
            state.actor_id,
            state.chat_id,
            inbound_id,
            state.observed_at,
            state.recorded_at,
            node_id,
        ),
    )
    restore_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    need_edge = edge is None or int(edge["parent_node_id"]) != int(target_parent)
    if need_edge:
        conn.execute(
            """
            INSERT INTO events (
                correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                observed_at, recorded_at, node_id, parent_node_id, relation
            ) VALUES (?, ?, ?, ?, 'restore', 'edge_set', ?, ?, ?, ?, ?)
            """,
            (
                correlation_id,
                state.actor_id,
                state.chat_id,
                inbound_id,
                state.observed_at,
                state.recorded_at,
                node_id,
                int(target_parent),
                PLACED_IN,
            ),
        )
        edge_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
            VALUES (?, ?, ?, ?, NULL)
            ON CONFLICT (child_node_id) DO UPDATE SET
                parent_node_id = excluded.parent_node_id,
                relation = excluded.relation,
                event_id = excluded.event_id
            """,
            (node_id, int(target_parent), PLACED_IN, edge_id),
        )
        _rebuild_closure_subtree(conn, node_id, int(target_parent))
    conn.execute(
        "UPDATE nodes SET status = 'active', status_event_id = ? WHERE id = ?",
        (restore_id, node_id),
    )
    index_node(conn, node_id, embedder=state.embedder)
    if state.embedder is not None:
        sync_all_statement_embeddings_for_node(conn, node_id, state.embedder)
    _, path = where_path(conn, node_id)
    name = _canonical_name(conn, node_id)
    return CommandResult(
        outcome="recorded",
        command="restore",
        node_id=node_id,
        node_name=name,
        path=path,
    )


def resolve_retire_children_together(
    conn: DbConnection,
    state: _BatchState,
    *,
    parent_id: int,
    child_ids: list[int],
    draft_id: int,
    recorded_at: str,
    interface_language: str,
) -> str:
    correlation_id = ensure_correlation(conn, state)
    parent_event = _write_node_retired(
        conn,
        state=state,
        correlation_id=correlation_id,
        node_id=parent_id,
        command="retire",
        cause_event_id=None,
    )
    retired_children: list[int] = []
    for cid in sorted(child_ids):
        _write_node_retired(
            conn,
            state=state,
            correlation_id=correlation_id,
            node_id=cid,
            command="retire",
            cause_event_id=parent_event,
        )
        retired_children.append(cid)
    conn.execute(
        "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
        (recorded_at, draft_id),
    )
    return render_retired_done(conn, parent_id, retired_children, interface_language)


def _parse_children_map(
    commands: list[IncomingCommand],
    child_ids: set[int],
) -> dict[int, int | Literal["retire"]] | None:
    actions: dict[int, int | Literal["retire"]] = {}
    for cmd in commands:
        if cmd.node_id is None or int(cmd.node_id) not in child_ids:
            return None
        nid = int(cmd.node_id)
        if cmd.command == "retire":
            actions[nid] = "retire"
        elif cmd.command == "locate" and cmd.parent_id is not None:
            actions[nid] = int(cmd.parent_id)
        else:
            return None
    if set(actions.keys()) != child_ids:
        return None
    return actions


def resolve_retire_children_map(
    conn: DbConnection,
    state: _BatchState,
    *,
    parent_id: int,
    child_ids: list[int],
    commands: list[IncomingCommand],
    draft_id: int,
    recorded_at: str,
    interface_language: str,
) -> str | None:
    child_set = set(child_ids)
    actions = _parse_children_map(commands, child_set)
    if actions is None:
        return None
    for dest in actions.values():
        if dest != "retire":
            row = conn.execute("SELECT status FROM nodes WHERE id = ?", (dest,)).fetchone()
            if row is None or str(row["status"]) != "active":
                return None
    for cid, dest in actions.items():
        if dest != "retire" and _would_cycle(conn, cid, dest):
            return None

    correlation_id = ensure_correlation(conn, state)
    inbound_id = state.inbound_message_id
    for cid, dest in actions.items():
        if dest == "retire":
            continue
        conn.execute(
            """
            INSERT INTO events (
                correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                observed_at, recorded_at, node_id, parent_node_id, relation
            ) VALUES (?, ?, ?, ?, 'retire', 'edge_set', ?, ?, ?, ?, ?)
            """,
            (
                correlation_id,
                state.actor_id,
                state.chat_id,
                inbound_id,
                state.observed_at,
                state.recorded_at,
                cid,
                dest,
                PLACED_IN,
            ),
        )
        edge_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
            VALUES (?, ?, ?, ?, NULL)
            ON CONFLICT (child_node_id) DO UPDATE SET
                parent_node_id = excluded.parent_node_id,
                relation = excluded.relation,
                event_id = excluded.event_id
            """,
            (cid, dest, PLACED_IN, edge_id),
        )
        _rebuild_closure_subtree(conn, cid, dest)

    parent_event = _write_node_retired(
        conn,
        state=state,
        correlation_id=correlation_id,
        node_id=parent_id,
        command="retire",
        cause_event_id=None,
    )
    retired_children: list[int] = []
    for cid in sorted(child_ids):
        if actions[cid] == "retire":
            _write_node_retired(
                conn,
                state=state,
                correlation_id=correlation_id,
                node_id=cid,
                command="retire",
                cause_event_id=parent_event,
            )
            retired_children.append(cid)
    conn.execute(
        "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
        (recorded_at, draft_id),
    )
    return render_retired_done(conn, parent_id, retired_children, interface_language)


def resolve_restore_parent(
    conn: DbConnection,
    state: _BatchState,
    *,
    node_id: int,
    parent_id: int,
    draft_id: int,
    recorded_at: str,
) -> None:
    cmd = IncomingCommand(command="restore", node_id=node_id, parent_id=parent_id)
    apply_restore(conn, cmd, state)
    conn.execute(
        "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
        (recorded_at, draft_id),
    )


def resolve_valid_until_instant(
    raw: str | None,
    household_timezone: str | None,
) -> str | None | Literal["bad_validity", "bad_timezone"]:
    if raw is None:
        return None
    kind = validity_field_kind(raw)
    if kind == "bad_validity":
        return "bad_validity"
    if household_timezone is None:
        return "bad_timezone"
    return civil_date_to_utc_instant(raw, household_timezone)


def _opening_telegram_message_id(conn: DbConnection, inbound_message_id: int | None) -> str | None:
    if inbound_message_id is None:
        return None
    row = conn.execute(
        "SELECT telegram_message_id FROM inbound_messages WHERE id = ?",
        (inbound_message_id,),
    ).fetchone()
    return None if row is None else str(row["telegram_message_id"])


def _open_expire_retire_children_draft(
    conn: DbConnection,
    *,
    node_id: int,
    cause_event_id: int,
    chat_id: int,
    scheduler_id: int,
    recorded_at: str,
    interface_language: str,
    opening_telegram_message_id: str | None,
) -> None:
    from findable.drafts import _build_retire_children_body, open_draft

    child_ids = _active_children(conn, node_id)
    if not child_ids:
        return
    existing = conn.execute(
        """
        SELECT id FROM drafts
        WHERE status = 'open' AND question_kind = 'retire_children'
          AND json_extract(payload_json, '$.expire_cause_event_id') = ?
        """,
        (cause_event_id,),
    ).fetchone()
    if existing is not None:
        return
    body = _build_retire_children_body(conn, node_id, child_ids, interface_language, None)
    payload: dict[str, Any] = {
        "spoken_name": _canonical_name(conn, node_id) or "",
        "tail": [],
        "candidate_ids": [],
        "offer_new": False,
        "retire_node_id": node_id,
        "child_ids": child_ids,
        "expire_cause_event_id": cause_event_id,
    }
    conn.execute(
        "INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)",
        (recorded_at,),
    )
    correlation_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    state = _BatchState(
        actor_id=scheduler_id,
        chat_id=chat_id,
        interface_language=interface_language,
        observed_at=recorded_at,
        recorded_at=recorded_at,
        correlation_id=correlation_id,
    )
    msg_id = opening_telegram_message_id or "expire"
    open_draft(
        conn,
        state=state,
        question_kind="retire_children",
        payload=payload,
        body=body,
        opening_telegram_message_id=msg_id,
    )


def _fact_expired_outbox(
    conn: DbConnection,
    *,
    chat_id: int,
    body: str,
    reply_to: str | None,
) -> None:
    if reply_to is None:
        return
    conn.execute(
        """
        INSERT INTO outbox (
            kind, body, chat_id, draft_id, reply_to_telegram_message_id,
            sent_telegram_message_id, delivered_at, attempt_count
        ) VALUES ('notify', ?, ?, NULL, ?, NULL, NULL, 0)
        """,
        (body, chat_id, reply_to),
    )


def expire_due(
    conn: DbConnection,
    now: str,
    *,
    interface_language: str = "ru",
) -> None:
    scheduler = conn.execute("SELECT id FROM actors WHERE kind = 'system'").fetchone()
    if scheduler is None:
        return
    scheduler_id = int(scheduler["id"])
    rows = conn.execute(
        """
        SELECT * FROM events
        WHERE valid_until IS NOT NULL AND valid_until <= ?
          AND event_type IN ('edge_set', 'statement_set')
        ORDER BY id
        """,
        (now,),
    ).fetchall()
    for row in rows:
        event_id = int(row["id"])
        event_type = str(row["event_type"])
        if event_type == "edge_set":
            node_id = int(row["node_id"])
            edge = conn.execute(
                "SELECT event_id FROM edges WHERE child_node_id = ?",
                (node_id,),
            ).fetchone()
            if edge is None or int(edge["event_id"]) != event_id:
                continue
            node_row = conn.execute(
                "SELECT status FROM nodes WHERE id = ?",
                (node_id,),
            ).fetchone()
            if node_row is None or str(node_row["status"]) != "active":
                continue
            children = _active_children(conn, node_id)
            chat_id = int(row["chat_id"])
            iface_row = conn.execute(
                """
                SELECT c.id FROM chats c WHERE c.id = ?
                """,
                (chat_id,),
            ).fetchone()
            if iface_row is None:
                continue
            reply_to = _opening_telegram_message_id(
                conn, int(row["inbound_message_id"]) if row["inbound_message_id"] else None
            )
            with conn:
                if children:
                    _open_expire_retire_children_draft(
                        conn,
                        node_id=node_id,
                        cause_event_id=event_id,
                        chat_id=chat_id,
                        scheduler_id=scheduler_id,
                        recorded_at=now,
                        interface_language=interface_language,
                        opening_telegram_message_id=reply_to,
                    )
                else:
                    conn.execute(
                        "INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)",
                        (now,),
                    )
                    correlation_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
                    state = _BatchState(
                        actor_id=scheduler_id,
                        chat_id=chat_id,
                        interface_language=interface_language,
                        observed_at=now,
                        recorded_at=now,
                        correlation_id=correlation_id,
                    )
                    _write_node_retired(
                        conn,
                        state=state,
                        correlation_id=correlation_id,
                        node_id=node_id,
                        command="expire",
                        cause_event_id=event_id,
                    )
                    name, path = where_path(conn, node_id)
                    body = f"Срок вышел: {name}, {path}."
                    _fact_expired_outbox(conn, chat_id=chat_id, body=body, reply_to=reply_to)
        elif event_type == "statement_set":
            node_id = int(row["node_id"])
            pred = str(row["statement_predicate"])
            stmt = conn.execute(
                """
                SELECT status, event_id FROM statements
                WHERE subject_node_id = ? AND predicate = ?
                """,
                (node_id, pred),
            ).fetchone()
            if stmt is None or str(stmt["status"]) != "active":
                continue
            if int(stmt["event_id"]) != event_id:
                continue
            chat_id = int(row["chat_id"])
            reply_to = _opening_telegram_message_id(
                conn, int(row["inbound_message_id"]) if row["inbound_message_id"] else None
            )
            name = _canonical_name(conn, node_id) or ""
            with conn:
                conn.execute(
                    "INSERT INTO correlations (opening_message_id, opened_at) VALUES (NULL, ?)",
                    (now,),
                )
                correlation_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
                conn.execute(
                    """
                    INSERT INTO events (
                        correlation_id, cause_event_id, actor_id, chat_id, inbound_message_id,
                        command, event_type, observed_at, recorded_at, node_id,
                        statement_predicate, statement_value
                    ) VALUES (?, ?, ?, ?, NULL, 'expire', 'statement_expired', ?, ?, ?, ?, NULL)
                    """,
                    (
                        correlation_id,
                        event_id,
                        scheduler_id,
                        chat_id,
                        now,
                        now,
                        node_id,
                        pred,
                    ),
                )
                expired_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
                conn.execute(
                    """
                    UPDATE statements
                    SET status = 'expired', expired_event_id = ?
                    WHERE subject_node_id = ? AND predicate = ?
                    """,
                    (expired_id, node_id, pred),
                )
                index_statement(conn, node_id, pred, embedder=None)
                body = f"Срок вышел: у «{name}» больше не действует «{pred}»."
                _fact_expired_outbox(conn, chat_id=chat_id, body=body, reply_to=reply_to)
