"""Open drafts, continue by reply, delivery seam, expiry."""

from __future__ import annotations

import json
import re
import types
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, cast

from findable.coverage import (
    candidate_nodes_for_phrase,
    resolve_name_to_one,
    split_constraint_words,
    where_path,
    word_unknown,
)
from findable.store import (
    PLACED_IN,
    CommandResult,
    DbConnection,
    DbError,
    DbRow,
    IncomingCommand,
    LocateResult,
    index_node,
    index_statement,
    render_locate_reply,
)

if False:  # for type checkers only
    from findable.store import _BatchState


def _store() -> types.ModuleType:
    from findable import store as st

    return st


QuestionKind = Literal[
    "which_node",
    "confirm_chain",
    "parent_conflict",
    "confirm_personal",
    "retire_children",
    "restore_parent",
]

DRAFT_TTL_HOURS = 24

CANCEL_WORDS = frozenset(
    {
        "отмена",
        "забудь",
        "проехали",
        "cancel",
        "forget it",
        "never mind",
    }
)

PUNCT_TRIM = re.compile(r"^[\s\W_]+|[\s\W_]+$", re.UNICODE)


def _normalize_reply(text: str) -> str:
    stripped = text.strip()
    stripped = PUNCT_TRIM.sub("", stripped)
    return stripped.casefold()


def _iso_add_hours(iso: str, hours: int) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (dt + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cmd_payload(cmd: IncomingCommand) -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": cmd.node_id,
        "name": cmd.node_name,
        "kind": cmd.node_kind,
    }
    out: dict[str, Any] = {
        "command": cmd.command,
        "sensitivity": cmd.sensitivity if cmd.sensitivity != "secret" else "ordinary",
        "valid_until": cmd.valid_until,
        "node": node,
        "ancestors": list(cmd.ancestors or []),
    }
    if cmd.parent_id is not None:
        out["parent"] = {"id": cmd.parent_id}
    if cmd.relation:
        out["relation"] = cmd.relation
    if cmd.predicate is not None:
        out["statement"] = {"predicate": cmd.predicate, "value": cmd.value}
    if cmd.synonyms:
        out["synonyms"] = list(cmd.synonyms)
    if cmd.ancestor_names:
        out["ancestor_names"] = list(cmd.ancestor_names)
    if cmd.lookup:
        out["lookup"] = True
    return out


def _payload_tail(commands: list[IncomingCommand], start: int) -> list[dict[str, Any]]:
    return [_cmd_payload(c) for c in commands[start:]]


@dataclass(frozen=True)
class DraftOpenResult:
    draft_id: int
    outbox_id: int
    body: str
    question_kind: QuestionKind


@dataclass(frozen=True)
class DraftContinueResult:
    outcome: Literal["applied", "not_in_slice", "duplicate", "no_match", "stale", "replaced"]
    reply: str | None = None
    draft_id: int | None = None


def _note_line(interface_language: str) -> str:
    if interface_language == "en":
        return f"Reply to this message within {DRAFT_TTL_HOURS} hours."
    return f"Ответьте reply на это сообщение в течение {DRAFT_TTL_HOURS} часа."


def _statement_diffs(conn: DbConnection, candidate_ids: list[int]) -> dict[int, str]:
    """Per candidate, predicates whose values are not shared by every candidate."""
    rows_by_node: dict[int, dict[str, str]] = {}
    for nid in candidate_ids:
        stmt_rows = conn.execute(
            """
            SELECT predicate, value FROM statements
            WHERE subject_node_id = ? AND status = 'active'
            """,
            (nid,),
        ).fetchall()
        rows_by_node[nid] = {str(r["predicate"]): str(r["value"]) for r in stmt_rows}
    all_preds: set[str] = set()
    for m in rows_by_node.values():
        all_preds |= set(m)
    diffs: dict[int, list[str]] = {nid: [] for nid in candidate_ids}
    for pred in sorted(all_preds):
        values = {rows_by_node[nid].get(pred) for nid in candidate_ids}
        if len(values) > 1 or None in values:
            for nid in candidate_ids:
                val = rows_by_node[nid].get(pred)
                if val is not None:
                    diffs[nid].append(f"{pred} — {val}")
    return {nid: ", ".join(diffs[nid]) for nid in candidate_ids}


def _prefix_already_recorded(
    conn: DbConnection,
    results: tuple[CommandResult, ...],
    interface_language: str,
) -> str | None:
    st = _store()
    pieces: list[str] = []
    for r in results:
        if r.command == "assert" and r.outcome in ("recorded", "unchanged"):
            line = st._render_assert_reply(r, interface_language)
            if line:
                pieces.append(line)
        elif r.command == "locate" and r.outcome in ("recorded", "unchanged"):
            loc = LocateResult(
                outcome=r.outcome,
                node_name=r.node_name,
                parent_name=r.parent_name,
                path=r.path,
            )
            line = render_locate_reply(loc, interface_language)
            if line:
                pieces.append(line.replace("\n", " "))
    if not pieces:
        return None
    joined = " ".join(pieces)
    if interface_language == "en":
        return f"Already recorded: {joined}"
    return f"Уже записал: {joined}"


def _build_which_node_body(
    conn: DbConnection,
    candidate_ids: list[int],
    interface_language: str,
    *,
    offer_new: bool,
    prefix: str | None,
) -> str:
    diffs = _statement_diffs(conn, candidate_ids)
    lines: list[str] = []
    if prefix:
        lines.append(prefix)
    for nid in sorted(candidate_ids):
        name, path = where_path(conn, nid)
        diff = diffs.get(nid, "")
        if interface_language == "en":
            lines.append(f"Which of these? {name}: {path}. {diff}.")
        else:
            lines.append(f"Какая из этих? {name}: {path}. {diff}.")
    lines.append(_note_line(interface_language))
    return "\n".join(lines)


def _build_confirm_chain_body(
    interface_language: str,
    chain_names: list[str],
    leaf_name: str,
    prefix: str | None,
) -> str:
    lines: list[str] = []
    if prefix:
        lines.append(prefix)
    chain = " → ".join(chain_names)
    if interface_language == "en":
        lines.append(f"Create {chain} and record {leaf_name}?")
    else:
        lines.append(f"Завести {chain} и записать {leaf_name}?")
    lines.append(_note_line(interface_language))
    return "\n".join(lines)


def _build_parent_conflict_body(
    conn: DbConnection,
    ancestor_id: int,
    new_parent_name: str,
    interface_language: str,
    prefix: str | None,
) -> str:
    parent_id_row = conn.execute(
        "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
        (ancestor_id,),
    ).fetchone()
    st = _store()
    old_parent_name = ""
    if parent_id_row is not None:
        old_parent_name = st._canonical_name(conn, int(parent_id_row["parent_node_id"])) or ""
    anc_name = st._canonical_name(conn, ancestor_id) or ""
    lines: list[str] = []
    if prefix:
        lines.append(prefix)
    if interface_language == "en":
        lines.append(
            f'"{anc_name}" is already in {old_parent_name}. '
            f"Move it to {new_parent_name}, or create another?"
        )
    else:
        lines.append(
            f"«{anc_name}» уже в {old_parent_name}. "
            f"Перенести в {new_parent_name} или завести другой?"
        )
    lines.append(_note_line(interface_language))
    return "\n".join(lines)


def _build_confirm_personal_body(
    interface_language: str,
    predicate: str,
    value: str,
    prefix: str | None,
) -> str:
    lines: list[str] = []
    if prefix:
        lines.append(prefix)
    gist = f"{predicate} — {value}"
    if interface_language == "en":
        lines.append(f"Record this personal fact: {gist}?")
    else:
        lines.append(f"Записать личное: {gist}?")
    lines.append(_note_line(interface_language))
    return "\n".join(lines)


def _build_retire_children_body(
    conn: DbConnection,
    node_id: int,
    child_ids: list[int],
    interface_language: str,
    prefix: str | None,
) -> str:
    st = _store()
    name = st._canonical_name(conn, node_id) or ""
    children = ", ".join(st._canonical_name(conn, c) or "" for c in sorted(child_ids))
    lines: list[str] = []
    if prefix:
        lines.append(prefix)
    if interface_language == "en":
        lines.append(
            f'"{name}" still holds: {children}. '
            "Throw them out together, or say where each one goes?"
        )
    else:
        lines.append(
            f"В «{name}» ещё есть: {children}. Выбросить вместе или напишите, куда деть каждую?"
        )
    lines.append(_note_line(interface_language))
    return "\n".join(lines)


def _build_restore_parent_body(
    conn: DbConnection,
    node_id: int,
    old_parent_name: str,
    interface_language: str,
    prefix: str | None,
) -> str:
    name = _store()._canonical_name(conn, node_id) or ""
    lines: list[str] = []
    if prefix:
        lines.append(prefix)
    if interface_language == "en":
        lines.append(
            f'"{name}" used to be in "{old_parent_name}", which is gone. Where should it go back?'
        )
    else:
        lines.append(f"«{name}» раньше была в «{old_parent_name}», его уже нет. Куда вернуть?")
    lines.append(_note_line(interface_language))
    return "\n".join(lines)


def open_draft(
    conn: DbConnection,
    *,
    state: Any,
    question_kind: QuestionKind,
    payload: dict[str, Any],
    body: str,
    opening_telegram_message_id: str,
    draft_ttl_hours: int = DRAFT_TTL_HOURS,
) -> DraftOpenResult:
    correlation_id = _store()._ensure_correlation(conn, state)
    expires_at = _iso_add_hours(state.recorded_at, draft_ttl_hours)
    conn.execute(
        """
        INSERT INTO drafts (
            status, question_kind, correlation_id, payload_json,
            current_outbox_id, expires_at, created_at, closed_at
        ) VALUES ('open', ?, ?, ?, NULL, ?, ?, NULL)
        """,
        (
            question_kind,
            correlation_id,
            json.dumps(payload, ensure_ascii=False),
            expires_at,
            state.recorded_at,
        ),
    )
    draft_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO outbox (
            kind, body, chat_id, draft_id, reply_to_telegram_message_id,
            sent_telegram_message_id, delivered_at, attempt_count
        ) VALUES ('notify', ?, ?, ?, ?, NULL, NULL, 0)
        """,
        (body, state.chat_id, draft_id, opening_telegram_message_id),
    )
    outbox_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        "UPDATE drafts SET current_outbox_id = ? WHERE id = ?",
        (outbox_id, draft_id),
    )
    return DraftOpenResult(
        draft_id=draft_id, outbox_id=outbox_id, body=body, question_kind=question_kind
    )


def replace_draft_question(
    conn: DbConnection,
    *,
    draft_id: int,
    chat_id: int,
    question_kind: QuestionKind,
    payload: dict[str, Any],
    body: str,
    opening_telegram_message_id: str,
    recorded_at: str,
    draft_ttl_hours: int = DRAFT_TTL_HOURS,
) -> DraftOpenResult:
    expires_at = _iso_add_hours(recorded_at, draft_ttl_hours)
    conn.execute(
        """
        UPDATE drafts
        SET question_kind = ?, payload_json = ?, expires_at = ?
        WHERE id = ? AND status = 'open'
        """,
        (question_kind, json.dumps(payload, ensure_ascii=False), expires_at, draft_id),
    )
    conn.execute(
        """
        INSERT INTO outbox (
            kind, body, chat_id, draft_id, reply_to_telegram_message_id,
            sent_telegram_message_id, delivered_at, attempt_count
        ) VALUES ('notify', ?, ?, ?, ?, NULL, NULL, 0)
        """,
        (body, chat_id, draft_id, opening_telegram_message_id),
    )
    outbox_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        "UPDATE drafts SET current_outbox_id = ? WHERE id = ?",
        (outbox_id, draft_id),
    )
    return DraftOpenResult(
        draft_id=draft_id, outbox_id=outbox_id, body=body, question_kind=question_kind
    )


def _commit_draft_question(
    conn: DbConnection,
    *,
    state: Any,
    question_kind: QuestionKind,
    payload: dict[str, Any],
    body: str,
    opening_telegram_message_id: str,
    draft_ttl_hours: int = DRAFT_TTL_HOURS,
    existing_draft_id: int | None = None,
) -> DraftOpenResult:
    if existing_draft_id is not None:
        return replace_draft_question(
            conn,
            draft_id=existing_draft_id,
            chat_id=int(state.chat_id),
            question_kind=question_kind,
            payload=payload,
            body=body,
            opening_telegram_message_id=opening_telegram_message_id,
            recorded_at=state.recorded_at,
            draft_ttl_hours=draft_ttl_hours,
        )
    return open_draft(
        conn,
        state=state,
        question_kind=question_kind,
        payload=payload,
        body=body,
        opening_telegram_message_id=opening_telegram_message_id,
        draft_ttl_hours=draft_ttl_hours,
    )


def mark_question_delivered(
    conn: DbConnection,
    outbox_id: int,
    sent_telegram_message_id: str,
    delivered_at: str,
) -> None:
    row = conn.execute(
        """
        SELECT o.delivered_at, o.draft_id, d.expires_at, d.created_at
        FROM outbox o
        LEFT JOIN drafts d ON d.id = o.draft_id
        WHERE o.id = ?
        """,
        (outbox_id,),
    ).fetchone()
    if row is None:
        return
    if row["delivered_at"] is not None:
        return
    ttl_row = conn.execute(
        """
        SELECT expires_at, created_at FROM drafts WHERE id = ?
        """,
        (row["draft_id"],),
    ).fetchone()
    if ttl_row is None:
        new_expires = _iso_add_hours(delivered_at, DRAFT_TTL_HOURS)
    else:
        created = str(ttl_row["created_at"])
        old_expires = str(ttl_row["expires_at"])
        delta = datetime.fromisoformat(old_expires.replace("Z", "+00:00")) - datetime.fromisoformat(
            created.replace("Z", "+00:00")
        )
        new_expires = (
            datetime.fromisoformat(delivered_at.replace("Z", "+00:00")) + delta
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
    with conn:
        conn.execute(
            """
            UPDATE outbox
            SET sent_telegram_message_id = ?, delivered_at = ?
            WHERE id = ?
            """,
            (sent_telegram_message_id, delivered_at, outbox_id),
        )
        if row["draft_id"] is not None:
            conn.execute(
                "UPDATE drafts SET expires_at = ? WHERE id = ?",
                (new_expires, row["draft_id"]),
            )


def expire_drafts(conn: DbConnection, now: str) -> None:
    rows = conn.execute(
        """
        SELECT id FROM drafts
        WHERE status = 'open' AND expires_at <= ?
        """,
        (now,),
    ).fetchall()
    with conn:
        for row in rows:
            draft_id = int(row["id"])
            conn.execute(
                """
                UPDATE drafts SET status = 'expired', closed_at = ?
                WHERE id = ?
                """,
                (now, draft_id),
            )
            conn.execute(
                """
                INSERT INTO ops_events (kind, detail_json)
                VALUES ('draft_expired', ?)
                """,
                (json.dumps({"draft_id": draft_id}),),
            )


def _match_draft_by_reply(conn: DbConnection, reply_to_sent_id: str) -> DbRow | None:
    row = conn.execute(
        """
        SELECT d.*, o.id AS outbox_id, o.sent_telegram_message_id
        FROM drafts d
        INNER JOIN outbox o ON o.id = d.current_outbox_id
        WHERE o.sent_telegram_message_id = ?
        """,
        (reply_to_sent_id,),
    ).fetchone()
    return cast(DbRow | None, row)


def _is_cancel_text(text: str) -> bool:
    return _normalize_reply(text) in CANCEL_WORDS


def _dropped_reply(interface_language: str) -> str:
    if interface_language == "en":
        return "Dropped the question and recorded nothing for it."
    return "Вопрос снял, ничего по нему не записал."


def cancel_open_draft_by_id(
    conn: DbConnection,
    draft_id: int,
    state: Any,
    *,
    recorded_at: str,
) -> None:
    conn.execute(
        "UPDATE drafts SET status = 'cancelled', closed_at = ? WHERE id = ?",
        (recorded_at, draft_id),
    )
    conn.execute(
        """
        INSERT INTO ops_events (kind, detail_json)
        VALUES ('draft_cancelled', ?)
        """,
        (json.dumps({"draft_id": draft_id}),),
    )


def _stale_reply(interface_language: str) -> str:
    if interface_language == "en":
        return "This question is already closed: the time to answer has passed."
    return "Этот вопрос уже закрыт: срок ответа вышел."


def _replaced_reply(interface_language: str) -> str:
    if interface_language == "en":
        return "I'm not waiting on this message anymore. Reply to the later one."
    return "На это сообщение уже не жду ответа. Ответьте на более позднее."


def _nothing_to_cancel(interface_language: str) -> str:
    if interface_language == "en":
        return "There is nothing to cancel."
    return "Отменять нечего."


def _rebuild_closure_subtree(conn: DbConnection, root_id: int, new_parent_id: int) -> None:
    st = _store()
    subtree = [
        int(r["descendant_id"])
        for r in conn.execute(
            "SELECT descendant_id FROM closure WHERE ancestor_id = ?",
            (root_id,),
        ).fetchall()
    ]
    if root_id not in subtree:
        subtree = [root_id, *subtree]
    for desc in subtree:
        conn.execute("DELETE FROM closure WHERE descendant_id = ?", (desc,))
    if (
        conn.execute(
            "SELECT 1 FROM closure WHERE ancestor_id = ? AND descendant_id = ?",
            (new_parent_id, new_parent_id),
        ).fetchone()
        is None
    ):
        conn.execute(
            "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
            (new_parent_id, new_parent_id),
        )
    queue: list[int] = [root_id]
    seen: set[int] = set()
    while queue:
        node_id = queue.pop(0)
        if node_id in seen:
            continue
        seen.add(node_id)
        edge = conn.execute(
            "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
            (node_id,),
        ).fetchone()
        if edge is None:
            conn.execute(
                "INSERT INTO closure (ancestor_id, descendant_id, depth) VALUES (?, ?, 0)",
                (node_id, node_id),
            )
        else:
            parent_id = int(edge["parent_node_id"])
            st._rebuild_closure(conn, node_id, parent_id)
        for ch_row in conn.execute(
            "SELECT child_node_id FROM edges WHERE parent_node_id = ?",
            (node_id,),
        ).fetchall():
            queue.append(int(ch_row["child_node_id"]))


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


def _would_cycle(conn: DbConnection, subject_id: int, new_parent_id: int) -> bool:
    if subject_id == new_parent_id:
        return True
    row = conn.execute(
        """
        SELECT 1 FROM closure
        WHERE ancestor_id = ? AND descendant_id = ? AND depth > 0
        """,
        (subject_id, new_parent_id),
    ).fetchone()
    return row is not None


def _heard_alias_needed(conn: DbConnection, node_id: int, spoken_name: str) -> bool:
    words = split_constraint_words(spoken_name)
    if not words:
        return False
    row = conn.execute(
        "SELECT canonical_name FROM nodes WHERE id = ?",
        (node_id,),
    ).fetchone()
    if row is None:
        return False
    canon = str(row["canonical_name"]).casefold()
    if spoken_name.casefold() == canon:
        return False
    from findable.coverage import _nodes_covering_word

    for w in words:
        if word_unknown(conn, w):
            return True
        if node_id not in _nodes_covering_word(conn, w, status="active"):
            return True
    return False


def _apply_heard_alias(
    conn: DbConnection,
    state: _BatchState,
    node_id: int,
    spoken_name: str,
    correlation_id: int,
) -> None:
    if not _heard_alias_needed(conn, node_id, spoken_name):
        return
    inbound_id = state.inbound_message_id
    host = conn.execute(
        """
        SELECT id FROM events
        WHERE inbound_message_id = ? AND node_id = ?
          AND event_type IN ('statement_set', 'edge_set', 'node_introduced')
        ORDER BY id DESC
        LIMIT 1
        """,
        (inbound_id, node_id),
    ).fetchone()
    if host is not None:
        event_id = int(host["id"])
    else:
        conn.execute(
            """
            INSERT INTO events (
                correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                observed_at, recorded_at, node_id, heard_alias
            ) VALUES (?, ?, ?, ?, 'assert', 'alias_added', ?, ?, ?, ?)
            """,
            (
                correlation_id,
                state.actor_id,
                state.chat_id,
                inbound_id,
                state.observed_at,
                state.recorded_at,
                node_id,
                spoken_name,
            ),
        )
        event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT OR IGNORE INTO node_aliases (node_id, alias, source, created_event_id)
        VALUES (?, ?, 'heard', ?)
        """,
        (node_id, spoken_name, event_id),
    )
    index_node(conn, node_id, embedder=state.embedder)


def _resolve_confirm_chain(conn: DbConnection, state: Any, payload: dict[str, Any]) -> None:
    st = _store()
    correlation_id = int(payload["correlation_id"])
    commands = payload.get("tail") or []
    if not commands:
        return
    cmd_dict = commands[0]
    cmd = _dict_to_command(cmd_dict)
    parent_id = cmd.parent_id
    if parent_id is None:
        return
    chain_names = list(payload.get("chain_names") or [])
    for anc_name in chain_names:
        hit = resolve_name_to_one(conn, anc_name, [])
        if isinstance(hit, int):
            parent_id = hit
            continue
        conn.execute(
            """
            INSERT INTO events (
                correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                observed_at, recorded_at, node_kind, canonical_name, sensitivity
            ) VALUES (?, ?, ?, ?, 'locate', 'node_introduced', ?, ?, 'place', ?, 'ordinary')
            """,
            (
                correlation_id,
                state.actor_id,
                state.chat_id,
                state.inbound_message_id,
                state.observed_at,
                state.recorded_at,
                anc_name,
            ),
        )
        intro_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO nodes (
                kind, canonical_name, sensitivity, status,
                introduced_event_id, status_event_id
            ) VALUES ('place', ?, 'ordinary', 'active', ?, ?)
            """,
            (anc_name, intro_id, intro_id),
        )
        new_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO node_aliases (node_id, alias, source, created_event_id)
            VALUES (?, ?, 'canonical', ?)
            """,
            (new_id, anc_name, intro_id),
        )
        index_node(conn, new_id, embedder=state.embedder)
        conn.execute(
            """
            INSERT INTO events (
                correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                observed_at, recorded_at, node_id, parent_node_id, relation
            ) VALUES (?, ?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, ?)
            """,
            (
                correlation_id,
                state.actor_id,
                state.chat_id,
                state.inbound_message_id,
                state.observed_at,
                state.recorded_at,
                new_id,
                parent_id,
                PLACED_IN,
            ),
        )
        edge_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
            VALUES (?, ?, ?, ?, NULL)
            """,
            (new_id, parent_id, PLACED_IN, edge_id),
        )
        st._rebuild_closure(conn, new_id, parent_id)
        parent_id = new_id

    work = IncomingCommand(
        command=cmd.command,
        sensitivity=cmd.sensitivity,
        relation=cmd.relation or PLACED_IN,
        parent_id=parent_id,
        ancestors=[],
        node_id=None,
        node_name=cmd.node_name,
        node_kind=cmd.node_kind,
        lookup=False,
    )
    st._apply_locate_batch(conn, work, state)


def _dict_to_command(d: dict[str, Any]) -> IncomingCommand:
    node = d.get("node") or {}
    parent = d.get("parent") or {}
    statement = d.get("statement") or {}
    return IncomingCommand(
        command=str(d["command"]),
        sensitivity=str(d.get("sensitivity") or "ordinary"),
        relation=d.get("relation"),
        parent_id=parent.get("id"),
        ancestors=list(d.get("ancestors") or []),
        node_id=node.get("id"),
        node_name=node.get("name"),
        node_kind=node.get("kind"),
        predicate=statement.get("predicate"),
        value=statement.get("value"),
        valid_until=d.get("valid_until"),
        lookup=bool(d.get("lookup")),
        ancestor_names=list(d.get("ancestor_names") or []),
        synonyms=list(d.get("synonyms") or []),
    )


def _resolve_draft_yes(
    conn: DbConnection,
    state: Any,
    draft_row: DbRow,
) -> str | None:
    kind = str(draft_row["question_kind"])
    payload = json.loads(str(draft_row["payload_json"]))
    correlation_id = int(draft_row["correlation_id"])
    now = state.recorded_at
    draft_id = int(draft_row["id"])

    if kind == "confirm_chain":
        payload_with_corr = {**payload, "correlation_id": correlation_id}
        _resolve_confirm_chain(conn, state, payload_with_corr)
        conn.execute(
            "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
            (now, draft_id),
        )
        return None

    if kind == "confirm_personal":
        tail = payload.get("tail") or []
        if not tail:
            return None
        cmd = _dict_to_command(tail[0])
        cmd = IncomingCommand(
            command=cmd.command,
            sensitivity="personal",
            node_id=None,
            node_name=cmd.node_name,
            node_kind=cmd.node_kind or "person",
            predicate=cmd.predicate,
            value=cmd.value,
            parent_id=cmd.parent_id,
            ancestors=cmd.ancestors,
            lookup=False,
        )
        inbound_id = state.inbound_message_id
        conn.execute(
            """
            INSERT INTO events (
                correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                observed_at, recorded_at, node_kind, canonical_name, sensitivity
            ) VALUES (?, ?, ?, ?, 'locate', 'node_introduced', ?, ?, ?, ?, 'personal')
            """,
            (
                correlation_id,
                state.actor_id,
                state.chat_id,
                inbound_id,
                state.observed_at,
                state.recorded_at,
                cmd.node_kind,
                cmd.node_name,
            ),
        )
        intro_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO nodes (
                kind, canonical_name, sensitivity, status,
                introduced_event_id, status_event_id
            ) VALUES (?, ?, 'personal', 'active', ?, ?)
            """,
            (cmd.node_kind, cmd.node_name, intro_id, intro_id),
        )
        new_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO node_aliases (node_id, alias, source, created_event_id)
            VALUES (?, ?, 'canonical', ?)
            """,
            (new_id, cmd.node_name, intro_id),
        )
        index_node(conn, new_id, embedder=state.embedder)
        conn.execute(
            """
            INSERT INTO events (
                correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                observed_at, recorded_at, node_id, statement_predicate, statement_value, sensitivity
            ) VALUES (?, ?, ?, ?, 'assert', 'statement_set', ?, ?, ?, ?, ?, 'personal')
            """,
            (
                correlation_id,
                state.actor_id,
                state.chat_id,
                inbound_id,
                state.observed_at,
                state.recorded_at,
                new_id,
                cmd.predicate,
                cmd.value,
            ),
        )
        event_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO statements (
                subject_node_id, predicate, value, sensitivity, status,
                valid_until, event_id, expired_event_id
            ) VALUES (?, ?, ?, 'personal', 'active', NULL, ?, NULL)
            """,
            (new_id, cmd.predicate, cmd.value, event_id),
        )
        index_statement(conn, new_id, str(cmd.predicate), embedder=state.embedder)
        conn.execute(
            "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
            (now, draft_id),
        )
        return None
    return None


def _apply_tail_command(
    conn: DbConnection,
    state: Any,
    payload: dict[str, Any],
    *,
    node_id: int | None = None,
) -> None:
    st = _store()
    tail = payload.get("tail") or []
    if not tail:
        return
    d = dict(tail[0])
    node = dict(d.get("node") or {})
    if node_id is not None:
        node["id"] = node_id
    d["node"] = node
    cmd = _dict_to_command(d)
    spoken = str(payload.get("spoken_name") or node.get("name") or "")
    correlation_id = int(payload.get("correlation_id") or state.correlation_id or 0)
    if state.correlation_id is None:
        state.correlation_id = correlation_id
    if cmd.command == "assert":
        cmd = IncomingCommand(
            **{**cmd.__dict__, "node_id": node_id or cmd.node_id, "lookup": False}
        )
        target = node_id or cmd.node_id
        if target is not None and _heard_alias_needed(conn, int(target), spoken):
            state.pending_heard_alias = spoken
        st._apply_assert_batch(conn, cmd, state)
        state.pending_heard_alias = None
        if target is not None:
            _apply_heard_alias(conn, state, int(target), spoken, correlation_id)
    elif cmd.command == "locate":
        cmd = IncomingCommand(**{**cmd.__dict__, "node_id": node_id, "lookup": False})
        target = node_id
        if target is not None and _heard_alias_needed(conn, int(target), spoken):
            state.pending_heard_alias = spoken
        st._apply_locate_batch(conn, cmd, state)
        state.pending_heard_alias = None
        if target is not None:
            _apply_heard_alias(conn, state, int(target), spoken, correlation_id)


def continue_draft(
    conn: DbConnection,
    *,
    actor_id: int,
    chat_id: int,
    interface_language: str,
    observed_at: str,
    recorded_at: str,
    telegram_message_id: str,
    reply_to_telegram_message_id: str | None,
    reply_text: str | None = None,
    choice: str | None = None,
    candidate_node_id: int | None = None,
    commands: list[Any] | None = None,
    draft_ttl_hours: int = DRAFT_TTL_HOURS,
) -> DraftContinueResult:
    if conn.execute(
        """
        SELECT 1 FROM inbound_messages
        WHERE chat_id = ? AND telegram_message_id = ?
        """,
        (chat_id, telegram_message_id),
    ).fetchone():
        return DraftContinueResult(outcome="duplicate")

    if reply_to_telegram_message_id is None:
        if reply_text and _is_cancel_text(reply_text):
            with conn:
                conn.execute(
                    """
                    INSERT INTO inbound_messages (
                        chat_id, telegram_message_id, reply_to_telegram_message_id,
                        actor_id, observed_at, received_at
                    ) VALUES (?, ?, NULL, ?, ?, ?)
                    """,
                    (chat_id, telegram_message_id, actor_id, observed_at, recorded_at),
                )
            return DraftContinueResult(
                outcome="no_match",
                reply=_nothing_to_cancel(interface_language),
            )
        return DraftContinueResult(outcome="no_match")

    draft_row = _match_draft_by_reply(conn, reply_to_telegram_message_id)
    if draft_row is None:
        stale_outbox = conn.execute(
            """
            SELECT d.status, d.id
            FROM outbox o
            INNER JOIN drafts d ON d.id = o.draft_id
            WHERE o.sent_telegram_message_id = ?
            """,
            (reply_to_telegram_message_id,),
        ).fetchone()
        if stale_outbox is not None and str(stale_outbox["status"]) == "expired":
            with conn:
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
            return DraftContinueResult(
                outcome="stale",
                reply=_stale_reply(interface_language),
                draft_id=int(stale_outbox["id"]),
            )
        open_draft = conn.execute(
            """
            SELECT d.id FROM drafts d
            INNER JOIN outbox o ON o.draft_id = d.id
            WHERE o.sent_telegram_message_id = ? AND d.status = 'open'
            """,
            (reply_to_telegram_message_id,),
        ).fetchone()
        if open_draft is not None:
            with conn:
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
            return DraftContinueResult(
                outcome="replaced",
                reply=_replaced_reply(interface_language),
                draft_id=int(open_draft["id"]),
            )
        return DraftContinueResult(outcome="no_match")

    status = str(draft_row["status"])
    draft_id = int(draft_row["id"])
    if status == "expired":
        with conn:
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
        return DraftContinueResult(
            outcome="stale", reply=_stale_reply(interface_language), draft_id=draft_id
        )
    if status in ("resolved", "cancelled"):
        return DraftContinueResult(outcome="no_match")

    payload = json.loads(str(draft_row["payload_json"]))
    kind = str(draft_row["question_kind"])
    normalized = _normalize_reply(reply_text or "")

    is_cancel = choice == "cancel" or (reply_text is not None and _is_cancel_text(reply_text))
    is_yes = choice == "yes" or normalized in ("да", "yes")

    state = _store()._BatchState(
        actor_id=actor_id,
        chat_id=chat_id,
        interface_language=interface_language,
        observed_at=observed_at,
        recorded_at=recorded_at,
        correlation_id=int(draft_row["correlation_id"]),
    )

    try:
        with conn:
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
            state.inbound_message_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])

            if kind == "retire_children" and (
                normalized in ("вместе", "together") or choice == "together"
            ):
                from findable.retire_restore import resolve_retire_children_together

                parent_id = int(payload.get("retire_node_id") or 0)
                child_ids = [int(c) for c in (payload.get("child_ids") or [])]
                if not child_ids:
                    child_ids = _active_children(conn, parent_id)
                reply = resolve_retire_children_together(
                    conn,
                    state,
                    parent_id=parent_id,
                    child_ids=child_ids,
                    draft_id=draft_id,
                    recorded_at=recorded_at,
                    interface_language=interface_language,
                )
                return DraftContinueResult(outcome="applied", reply=reply, draft_id=draft_id)

            if kind == "retire_children" and choice == "children" and commands:
                from findable.retire_restore import resolve_retire_children_map

                parent_id = int(payload.get("retire_node_id") or 0)
                child_ids = [int(c) for c in (payload.get("child_ids") or [])]
                if not child_ids:
                    child_ids = _active_children(conn, parent_id)
                map_reply: str | None = resolve_retire_children_map(
                    conn,
                    state,
                    parent_id=parent_id,
                    child_ids=child_ids,
                    commands=list(commands),
                    draft_id=draft_id,
                    recorded_at=recorded_at,
                    interface_language=interface_language,
                )
                if map_reply is None:
                    return DraftContinueResult(outcome="not_in_slice", draft_id=draft_id)
                return DraftContinueResult(outcome="applied", reply=map_reply, draft_id=draft_id)

            if kind == "restore_parent" and choice == "parent" and candidate_node_id is not None:
                from findable.retire_restore import resolve_restore_parent

                node_id = int(payload.get("restore_node_id") or 0)
                resolve_restore_parent(
                    conn,
                    state,
                    node_id=node_id,
                    parent_id=int(candidate_node_id),
                    draft_id=draft_id,
                    recorded_at=recorded_at,
                )
                from findable.retire_restore import render_active_again

                reply = render_active_again(conn, node_id, interface_language)
                return DraftContinueResult(outcome="applied", reply=reply, draft_id=draft_id)

            if is_cancel:
                conn.execute(
                    "UPDATE drafts SET status = 'cancelled', closed_at = ? WHERE id = ?",
                    (recorded_at, draft_id),
                )
                conn.execute(
                    """
                    INSERT INTO ops_events (kind, detail_json)
                    VALUES ('draft_cancelled', ?)
                    """,
                    (json.dumps({"draft_id": draft_id}),),
                )
                return DraftContinueResult(
                    outcome="applied",
                    reply=_dropped_reply(interface_language),
                    draft_id=draft_id,
                )

            if is_yes and kind in ("confirm_chain", "confirm_personal"):
                _resolve_draft_yes(conn, state, draft_row)
                return DraftContinueResult(outcome="applied", draft_id=draft_id)

            if choice == "candidate" or candidate_node_id is not None:
                cid = candidate_node_id
                if cid is None and reply_text:
                    for cand in payload.get("candidate_ids") or []:
                        name = _store()._canonical_name(conn, int(cand))
                        if name and name.casefold() == normalized:
                            cid = int(cand)
                            break
                if cid is not None and kind == "which_node":
                    payload["correlation_id"] = int(draft_row["correlation_id"])
                    _apply_tail_command(conn, state, payload, node_id=cid)
                    conn.execute(
                        "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
                        (recorded_at, draft_id),
                    )
                    return DraftContinueResult(outcome="applied", draft_id=draft_id)

            if (
                choice == "new"
                and kind in ("which_node", "parent_conflict")
                and payload.get("offer_new")
            ):
                payload["correlation_id"] = int(draft_row["correlation_id"])
                if kind == "parent_conflict":
                    anc_id = int(payload.get("conflict_ancestor_id") or 0)
                    spoken = str(payload.get("spoken_ancestor_name") or "")
                    parent_id = payload.get("new_parent_id")
                    if parent_id is not None:
                        conn.execute(
                            """
                            INSERT INTO events (
                                correlation_id, actor_id, chat_id, inbound_message_id, command,
                                event_type, observed_at, recorded_at, node_kind, canonical_name, sensitivity
                            ) VALUES (?, ?, ?, ?, 'locate', 'node_introduced', ?, ?, 'place', ?, 'ordinary')
                            """,
                            (
                                int(draft_row["correlation_id"]),
                                actor_id,
                                chat_id,
                                state.inbound_message_id,
                                observed_at,
                                recorded_at,
                                spoken,
                            ),
                        )
                        intro_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
                        conn.execute(
                            """
                            INSERT INTO nodes (
                                kind, canonical_name, sensitivity, status,
                                introduced_event_id, status_event_id
                            ) VALUES ('place', ?, 'ordinary', 'active', ?, ?)
                            """,
                            (spoken, intro_id, intro_id),
                        )
                        new_anc = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
                        conn.execute(
                            """
                            INSERT INTO node_aliases (node_id, alias, source, created_event_id)
                            VALUES (?, ?, 'canonical', ?)
                            """,
                            (new_anc, spoken, intro_id),
                        )
                        index_node(conn, new_anc, embedder=state.embedder)
                        conn.execute(
                            """
                            INSERT INTO events (
                                correlation_id, actor_id, chat_id, inbound_message_id, command,
                                event_type, observed_at, recorded_at, node_id, parent_node_id, relation
                            ) VALUES (?, ?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, ?)
                            """,
                            (
                                int(draft_row["correlation_id"]),
                                actor_id,
                                chat_id,
                                state.inbound_message_id,
                                observed_at,
                                recorded_at,
                                new_anc,
                                int(parent_id),
                                PLACED_IN,
                            ),
                        )
                        eid = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
                        conn.execute(
                            """
                            INSERT INTO edges (child_node_id, parent_node_id, relation, event_id, valid_until)
                            VALUES (?, ?, ?, ?, NULL)
                            """,
                            (new_anc, int(parent_id), PLACED_IN, eid),
                        )
                        _store()._rebuild_closure(conn, new_anc, int(parent_id))
                        tail = payload.get("tail") or []
                        if tail:
                            t = _dict_to_command(tail[0])
                            ancestors = list(t.ancestors or [])
                            if anc_id in ancestors:
                                idx = ancestors.index(anc_id)
                                ancestors[idx] = new_anc
                            else:
                                ancestors.append(new_anc)
                            t = IncomingCommand(
                                **{**t.__dict__, "ancestors": ancestors, "parent_id": new_anc}
                            )
                            _store()._apply_locate_batch(conn, t, state)
                else:
                    _apply_tail_command(conn, state, payload, node_id=None)
                conn.execute(
                    "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
                    (recorded_at, draft_id),
                )
                return DraftContinueResult(outcome="applied", draft_id=draft_id)

            if choice == "move" and kind == "parent_conflict":
                anc_id = int(payload.get("conflict_ancestor_id") or 0)
                new_parent_id = int(payload.get("new_parent_id") or 0)
                correlation_id = int(draft_row["correlation_id"])
                conn.execute(
                    """
                    INSERT INTO events (
                        correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
                        observed_at, recorded_at, node_id, parent_node_id, relation
                    ) VALUES (?, ?, ?, ?, 'locate', 'edge_set', ?, ?, ?, ?, ?)
                    """,
                    (
                        correlation_id,
                        actor_id,
                        chat_id,
                        state.inbound_message_id,
                        observed_at,
                        recorded_at,
                        anc_id,
                        new_parent_id,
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
                    (anc_id, new_parent_id, PLACED_IN, edge_id),
                )
                _rebuild_closure_subtree(conn, anc_id, new_parent_id)
                payload["correlation_id"] = correlation_id
                _apply_tail_command(conn, state, payload)
                conn.execute(
                    "UPDATE drafts SET status = 'resolved', closed_at = ? WHERE id = ?",
                    (recorded_at, draft_id),
                )
                return DraftContinueResult(outcome="applied", draft_id=draft_id)

            if commands:
                for index, cmd in enumerate(commands):
                    opened = try_open_draft_for_command(
                        conn,
                        cmd,
                        state,
                        command_index=index,
                        all_commands=commands,
                        committed=(),
                        opening_telegram_message_id=telegram_message_id,
                        draft_ttl_hours=draft_ttl_hours,
                        existing_draft_id=draft_id,
                    )
                    if opened is not None:
                        return DraftContinueResult(
                            outcome="applied",
                            reply=opened.body,
                            draft_id=draft_id,
                        )

            if reply_text is not None and not is_yes and not is_cancel:
                return DraftContinueResult(outcome="not_in_slice", draft_id=draft_id)

    except DbError:
        raise

    return DraftContinueResult(outcome="not_in_slice", draft_id=draft_id)


def try_open_draft_for_command(
    conn: DbConnection,
    cmd: IncomingCommand,
    state: Any,
    *,
    command_index: int,
    all_commands: list[IncomingCommand],
    committed: tuple[CommandResult, ...],
    opening_telegram_message_id: str,
    draft_ttl_hours: int = DRAFT_TTL_HOURS,
    existing_draft_id: int | None = None,
) -> DraftOpenResult | None:
    """Return a draft to open, or None to keep prior slice behavior."""
    prefix = _prefix_already_recorded(conn, committed, state.interface_language)
    tail = _payload_tail(all_commands, command_index)
    spoken = cmd.node_name or ""

    if cmd.command == "restore":
        node_id = cmd.node_id
        if node_id is None:
            return None
        node_row = conn.execute(
            "SELECT status FROM nodes WHERE id = ?",
            (node_id,),
        ).fetchone()
        if node_row is None or str(node_row["status"]) != "retired":
            return None
        if cmd.parent_id is not None:
            return None
        edge = conn.execute(
            "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
            (node_id,),
        ).fetchone()
        old_parent_name = ""
        if edge is None:
            open_restore = True
        else:
            parent_id = int(edge["parent_node_id"])
            parent_row = conn.execute(
                "SELECT status FROM nodes WHERE id = ?",
                (parent_id,),
            ).fetchone()
            open_restore = parent_row is None or str(parent_row["status"]) != "active"
            if parent_row is not None:
                old_parent_name = _store()._canonical_name(conn, parent_id) or ""
        if not open_restore:
            return None
        body = _build_restore_parent_body(
            conn, int(node_id), old_parent_name, state.interface_language, prefix
        )
        payload = {
            "spoken_name": spoken,
            "tail": tail,
            "candidate_ids": [],
            "offer_new": False,
            "restore_node_id": int(node_id),
        }
        return _commit_draft_question(
            conn,
            state=state,
            question_kind="restore_parent",
            payload=payload,
            body=body,
            opening_telegram_message_id=opening_telegram_message_id,
            draft_ttl_hours=draft_ttl_hours,
            existing_draft_id=existing_draft_id,
        )

    if cmd.command == "assert" and cmd.sensitivity == "personal" and cmd.node_id is None:
        gist_pred = cmd.predicate or ""
        gist_val = cmd.value or ""
        body = _build_confirm_personal_body(state.interface_language, gist_pred, gist_val, prefix)
        payload = {
            "spoken_name": spoken,
            "tail": tail,
            "candidate_ids": [],
            "offer_new": False,
        }
        return _commit_draft_question(
            conn,
            state=state,
            question_kind="confirm_personal",
            payload=payload,
            body=body,
            opening_telegram_message_id=opening_telegram_message_id,
            draft_ttl_hours=draft_ttl_hours,
            existing_draft_id=existing_draft_id,
        )

    if cmd.command == "retire" and cmd.node_id is not None:
        children = [
            int(r["child_node_id"])
            for r in conn.execute(
                """
                SELECT e.child_node_id FROM edges e
                INNER JOIN nodes n ON n.id = e.child_node_id
                WHERE e.parent_node_id = ? AND n.status = 'active'
                """,
                (cmd.node_id,),
            ).fetchall()
        ]
        if children:
            body = _build_retire_children_body(
                conn, int(cmd.node_id), children, state.interface_language, prefix
            )
            payload = {
                "spoken_name": spoken,
                "tail": tail,
                "candidate_ids": [],
                "offer_new": False,
                "retire_node_id": int(cmd.node_id),
                "child_ids": children,
            }
            return _commit_draft_question(
                conn,
                state=state,
                question_kind="retire_children",
                payload=payload,
                body=body,
                opening_telegram_message_id=opening_telegram_message_id,
                draft_ttl_hours=draft_ttl_hours,
                existing_draft_id=existing_draft_id,
            )

    if cmd.lookup and cmd.ancestor_names:
        anc_ids: list[int] = []
        for name in cmd.ancestor_names:
            hit = resolve_name_to_one(conn, name, [])
            if hit == "ambiguous":
                cands = candidate_nodes_for_phrase(conn, name, [])
                if isinstance(cands, list) and len(cands) > 1:
                    body = _build_which_node_body(
                        conn,
                        cands,
                        state.interface_language,
                        offer_new=False,
                        prefix=prefix,
                    )
                    payload = {
                        "spoken_name": spoken,
                        "tail": tail,
                        "candidate_ids": cands,
                        "offer_new": False,
                    }
                    return _commit_draft_question(
                        conn,
                        state=state,
                        question_kind="which_node",
                        payload=payload,
                        body=body,
                        opening_telegram_message_id=opening_telegram_message_id,
                        draft_ttl_hours=draft_ttl_hours,
                        existing_draft_id=existing_draft_id,
                    )
                return None
            if hit == "empty" or hit is None:
                continue
            if isinstance(hit, int):
                anc_ids.append(hit)
        st = _store()

        if (
            cmd.parent_id is not None
            and anc_ids
            and st._parent_place_clash(conn, int(cmd.parent_id), anc_ids)
        ):
            place_id = anc_ids[-1]
            place_name = st._canonical_name(conn, place_id) or ""
            body = _build_parent_conflict_body(
                conn, int(cmd.parent_id), place_name, state.interface_language, prefix
            )
            payload = {
                "spoken_name": spoken,
                "tail": tail,
                "candidate_ids": [],
                "offer_new": True,
                "conflict_ancestor_id": int(cmd.parent_id),
                "new_parent_id": place_id,
                "spoken_ancestor_name": st._canonical_name(conn, int(cmd.parent_id)),
            }
            return _commit_draft_question(
                conn,
                state=state,
                question_kind="parent_conflict",
                payload=payload,
                body=body,
                opening_telegram_message_id=opening_telegram_message_id,
                draft_ttl_hours=draft_ttl_hours,
                existing_draft_id=existing_draft_id,
            )

        if cmd.parent_id is not None and anc_ids:
            for aid in anc_ids:
                edge = conn.execute(
                    "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
                    (aid,),
                ).fetchone()
                if edge is None:
                    continue
                stored_parent = int(edge["parent_node_id"])
                if stored_parent != int(cmd.parent_id) and cmd.parent_id is not None:
                    new_parent_name = _store()._canonical_name(conn, int(cmd.parent_id)) or ""
                    body = _build_parent_conflict_body(
                        conn, aid, new_parent_name, state.interface_language, prefix
                    )
                    payload = {
                        "spoken_name": spoken,
                        "tail": tail,
                        "candidate_ids": [],
                        "offer_new": True,
                        "conflict_ancestor_id": aid,
                        "new_parent_id": int(cmd.parent_id),
                        "spoken_ancestor_name": _store()._canonical_name(conn, aid),
                    }
                    return _commit_draft_question(
                        conn,
                        state=state,
                        question_kind="parent_conflict",
                        payload=payload,
                        body=body,
                        opening_telegram_message_id=opening_telegram_message_id,
                        draft_ttl_hours=draft_ttl_hours,
                        existing_draft_id=existing_draft_id,
                    )

        phrase = cmd.node_name or ""
        resolved = candidate_nodes_for_phrase(conn, phrase, anc_ids)
        if resolved == "empty_intersection":
            body = _build_which_node_body(
                conn,
                [],
                state.interface_language,
                offer_new=True,
                prefix=prefix,
            )
            payload = {
                "spoken_name": spoken,
                "tail": tail,
                "candidate_ids": [],
                "offer_new": True,
            }
            return _commit_draft_question(
                conn,
                state=state,
                question_kind="which_node",
                payload=payload,
                body=body,
                opening_telegram_message_id=opening_telegram_message_id,
                draft_ttl_hours=draft_ttl_hours,
                existing_draft_id=existing_draft_id,
            )
        if isinstance(resolved, list) and len(resolved) > 1:
            body = _build_which_node_body(
                conn,
                resolved,
                state.interface_language,
                offer_new=True,
                prefix=prefix,
            )
            payload = {
                "spoken_name": spoken,
                "tail": tail,
                "candidate_ids": resolved,
                "offer_new": True,
            }
            return _commit_draft_question(
                conn,
                state=state,
                question_kind="which_node",
                payload=payload,
                body=body,
                opening_telegram_message_id=opening_telegram_message_id,
                draft_ttl_hours=draft_ttl_hours,
                existing_draft_id=existing_draft_id,
            )

        if isinstance(resolved, list) and len(resolved) == 1 and cmd.command == "locate":
            if cmd.parent_id is not None and _lookup_parent_conflict_locate(
                conn, resolved[0], int(cmd.parent_id)
            ):
                return None
        if resolved == "new" and cmd.ancestor_names:
            chain = list(cmd.ancestor_names)
            leaf = cmd.node_name or ""
            if all(resolve_name_to_one(conn, n, []) in (None, "empty") for n in chain):
                body = _build_confirm_chain_body(state.interface_language, chain, leaf, prefix)
                payload = {
                    "spoken_name": spoken,
                    "tail": tail,
                    "chain_names": chain,
                    "candidate_ids": [],
                    "offer_new": False,
                }
                return _commit_draft_question(
                    conn,
                    state=state,
                    question_kind="confirm_chain",
                    payload=payload,
                    body=body,
                    opening_telegram_message_id=opening_telegram_message_id,
                    draft_ttl_hours=draft_ttl_hours,
                    existing_draft_id=existing_draft_id,
                )

    if cmd.lookup:
        anc = list(cmd.ancestors or [])
        phrase = cmd.node_name or ""
        resolved = candidate_nodes_for_phrase(conn, phrase, anc)
        if isinstance(resolved, list) and len(resolved) > 1:
            body = _build_which_node_body(
                conn, resolved, state.interface_language, offer_new=True, prefix=prefix
            )
            payload = {
                "spoken_name": spoken,
                "tail": tail,
                "candidate_ids": resolved,
                "offer_new": True,
            }
            return _commit_draft_question(
                conn,
                state=state,
                question_kind="which_node",
                payload=payload,
                body=body,
                opening_telegram_message_id=opening_telegram_message_id,
                draft_ttl_hours=draft_ttl_hours,
                existing_draft_id=existing_draft_id,
            )

    return None


def _lookup_parent_conflict_locate(conn: DbConnection, subject_id: int, parent_id: int) -> bool:
    edge = conn.execute(
        "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
        (subject_id,),
    ).fetchone()
    if edge is None:
        return False
    return int(edge["parent_node_id"]) != parent_id


def apply_locate_move_existing(
    conn: DbConnection,
    state: Any,
    cmd: IncomingCommand,
    subject_id: int,
    *,
    read_as: str | None,
) -> CommandResult:
    st = _store()
    parent_id = int(cmd.parent_id or 0)
    if _would_cycle(conn, subject_id, parent_id):
        return CommandResult(outcome="rejected", command=cmd.command, reason="cycle")
    correlation_id = st._ensure_correlation(conn, state)
    inbound_id = state.inbound_message_id
    heard_alias = state.pending_heard_alias
    conn.execute(
        """
        INSERT INTO events (
            correlation_id, actor_id, chat_id, inbound_message_id, command, event_type,
            observed_at, recorded_at, node_id, parent_node_id, relation, heard_alias,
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
            subject_id,
            parent_id,
            PLACED_IN,
            heard_alias,
            state.parser_ai_model,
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
        (subject_id, parent_id, PLACED_IN, edge_id),
    )
    _rebuild_closure_subtree(conn, subject_id, parent_id)
    ancestors = list(cmd.ancestors or [])
    path = st._build_path(conn, parent_id, ancestors)
    node_name = st._canonical_name(conn, subject_id)
    parent_name = st._canonical_name(conn, parent_id)
    return CommandResult(
        outcome="recorded",
        command=cmd.command,
        node_id=subject_id,
        node_name=node_name,
        parent_name=parent_name,
        path=path,
        read_as=read_as,
    )
