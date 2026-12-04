"""Word coverage, FTS maintenance, find and lookup resolution."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from findable.embeddings import Embedder

DbConnection = Any

FUNCTION_WORDS = frozenset(
    {
        "на",
        "по",
        "не",
        "за",
        "из",
        "до",
        "от",
        "но",
        "же",
        "ли",
        "бы",
        "то",
        "ну",
        "во",
        "ко",
        "со",
        "об",
        "да",
        "ни",
        "уж",
        "мы",
        "вы",
        "ты",
        "он",
        "of",
        "to",
        "in",
        "on",
        "at",
        "or",
        "an",
        "as",
        "by",
        "is",
        "it",
        "be",
        "we",
        "he",
        "me",
        "my",
        "do",
        "if",
        "so",
        "no",
        "up",
        "am",
        "us",
    }
)

WORD_RE = re.compile(r"[^\W\d_]+|\d+", re.UNICODE)

FindReplyKind = Literal["one", "several", "similar", "retired", "nothing", "answered_empty"]


@dataclass(frozen=True)
class FindNodeLine:
    node_id: int
    name: str
    path: str


@dataclass(frozen=True)
class FindResult:
    kind: FindReplyKind
    lines: tuple[FindNodeLine, ...]
    unknown_words: tuple[str, ...] = ()


def _constraint_tokens(phrase: str) -> list[str]:
    raw = WORD_RE.findall(phrase)
    out: list[str] = []
    for word in raw:
        folded = word.casefold()
        if len(folded) == 1:
            continue
        if len(folded) == 2 and folded in FUNCTION_WORDS:
            continue
        out.append(word)
    return out


def split_constraint_words(phrase: str) -> list[str]:
    return [w.casefold() for w in _constraint_tokens(phrase)]


def surface_constraint_words(phrase: str) -> list[str]:
    """Surface spellings of constraint words, in phrase order."""
    return list(_constraint_tokens(phrase))


def _fts_escape(term: str) -> str:
    return term.replace('"', '""')


def _whole_word_in_text(word: str, text: str) -> bool:
    return any(piece.casefold() == word for piece in WORD_RE.findall(text))


def _nodes_covering_word(
    conn: DbConnection,
    word: str,
    *,
    status: Literal["active", "retired"],
) -> set[int]:
    hits: set[int] = set()
    if len(word) == 2:
        rows = conn.execute(
            """
            SELECT n.id, n.canonical_name
            FROM nodes n
            WHERE n.status = ?
            """,
            (status,),
        ).fetchall()
        for row in rows:
            nid = int(row["id"])
            if _whole_word_in_text(word, str(row["canonical_name"])):
                hits.add(nid)
        alias_rows = conn.execute(
            """
            SELECT na.node_id, na.alias
            FROM node_aliases na
            INNER JOIN nodes n ON n.id = na.node_id
            WHERE n.status = ?
            """,
            (status,),
        ).fetchall()
        for row in alias_rows:
            if _whole_word_in_text(word, str(row["alias"])):
                hits.add(int(row["node_id"]))
        stmt_rows = conn.execute(
            """
            SELECT s.subject_node_id, s.predicate, s.value
            FROM statements s
            INNER JOIN nodes n ON n.id = s.subject_node_id
            WHERE s.status = 'active' AND n.status = ?
            """,
            (status,),
        ).fetchall()
        for row in stmt_rows:
            subj = int(row["subject_node_id"])
            pred = str(row["predicate"])
            val = str(row["value"])
            if _whole_word_in_text(word, pred) or _whole_word_in_text(word, val):
                hits.add(subj)
        return hits

    query = f'"{_fts_escape(word)}"'
    node_rows = conn.execute(
        """
        SELECT node_id FROM node_fts
        WHERE status = ? AND text MATCH ?
        """,
        (status, query),
    ).fetchall()
    for row in node_rows:
        hits.add(int(row["node_id"]))
    stmt_rows = conn.execute(
        """
        SELECT subject_node_id FROM statement_fts
        WHERE status = 'active' AND text MATCH ?
        """,
        (query,),
    ).fetchall()
    for row in stmt_rows:
        hits.add(int(row["subject_node_id"]))
    return hits


def word_unknown(conn: DbConnection, word: str) -> bool:
    if _nodes_covering_word(conn, word, status="active"):
        return False
    return not _nodes_covering_word(conn, word, status="retired")


def _intersect(sets: list[set[int]]) -> set[int]:
    if not sets:
        return set()
    acc = set(sets[0])
    for s in sets[1:]:
        acc &= s
    return acc


def _narrow_ancestors(conn: DbConnection, nodes: set[int], ancestor_ids: list[int]) -> set[int]:
    if not ancestor_ids:
        return nodes
    out = set(nodes)
    for aid in ancestor_ids:
        desc = {
            int(r["descendant_id"])
            for r in conn.execute(
                """
                SELECT descendant_id FROM closure
                WHERE ancestor_id = ? AND depth > 0
                """,
                (aid,),
            ).fetchall()
        }
        out &= desc
    return out


def _phrase_exact_set(
    conn: DbConnection,
    words: list[str],
    ancestor_ids: list[int],
) -> set[int] | None:
    """None when phrase should not contribute (unknown rules for synonyms)."""
    if not words:
        return set()
    for w in words:
        if word_unknown(conn, w):
            return None
    per_word = [_nodes_covering_word(conn, w, status="active") for w in words]
    return _narrow_ancestors(conn, _intersect(per_word), ancestor_ids)


def _phrase_similar_set(
    conn: DbConnection,
    words: list[str],
    ancestor_ids: list[int],
) -> set[int]:
    known = [w for w in words if not word_unknown(conn, w)]
    if not known:
        return set()
    per_word = [_nodes_covering_word(conn, w, status="active") for w in known]
    return _narrow_ancestors(conn, _intersect(per_word), ancestor_ids)


def _retired_exact_set(conn: DbConnection, words: list[str]) -> set[int]:
    if not words:
        return set()
    for w in words:
        if word_unknown(conn, w):
            return set()
    per_word = [_nodes_covering_word(conn, w, status="retired") for w in words]
    return _intersect(per_word)


def _fts_phrase_query(words: list[str]) -> str | None:
    if not words:
        return None
    return " ".join(f'"{_fts_escape(w)}"' for w in words)


def ranked_union_node_fts(
    conn: DbConnection,
    words: list[str],
    union: set[int],
) -> list[int]:
    query = _fts_phrase_query(words)
    if query is None:
        return []
    rows = conn.execute(
        """
        SELECT node_id, bm25(node_fts) AS rank_score
        FROM node_fts
        WHERE status = 'active' AND text MATCH ?
        ORDER BY rank_score, node_id
        """,
        (query,),
    ).fetchall()
    out: list[int] = []
    for row in rows:
        nid = int(row["node_id"])
        if nid in union:
            out.append(nid)
    return out


def ranked_union_statement_fts(
    conn: DbConnection,
    words: list[str],
    union: set[int],
) -> list[int]:
    query = _fts_phrase_query(words)
    if query is None:
        return []
    rows = conn.execute(
        """
        SELECT subject_node_id, bm25(statement_fts) AS rank_score
        FROM statement_fts
        WHERE status = 'active' AND text MATCH ?
        ORDER BY rank_score, subject_node_id
        """,
        (query,),
    ).fetchall()
    out: list[int] = []
    seen: set[int] = set()
    for row in rows:
        sid = int(row["subject_node_id"])
        if sid not in union or sid in seen:
            continue
        seen.add(sid)
        out.append(sid)
    return out


def _line_for_node(conn: DbConnection, node_id: int) -> FindNodeLine:
    name, path = _where_path(conn, node_id)
    return FindNodeLine(node_id=node_id, name=name, path=path)


def where_path(conn: DbConnection, node_id: int) -> tuple[str, str]:
    return _where_path(conn, node_id)


def _where_path(conn: DbConnection, node_id: int) -> tuple[str, str]:
    node = conn.execute(
        "SELECT canonical_name FROM nodes WHERE id = ?",
        (node_id,),
    ).fetchone()
    if node is None:
        return "", ""
    name = str(node["canonical_name"])
    parts: list[str] = []
    current = node_id
    seen: set[int] = set()
    while current not in seen:
        seen.add(current)
        edge = conn.execute(
            "SELECT parent_node_id FROM edges WHERE child_node_id = ?",
            (current,),
        ).fetchone()
        if edge is None:
            break
        parent_id = int(edge["parent_node_id"])
        parent = conn.execute(
            "SELECT canonical_name FROM nodes WHERE id = ?",
            (parent_id,),
        ).fetchone()
        if parent is None:
            break
        parts.append(str(parent["canonical_name"]))
        current = parent_id
    return name, ", ".join(parts)


def candidate_nodes_for_phrase(
    conn: DbConnection,
    phrase: str,
    ancestor_ids: list[int],
) -> list[int] | Literal["new", "empty_intersection"]:
    """Active nodes matching a phrase, or special cases for drafts."""
    words = split_constraint_words(phrase)
    if not words:
        return "new"
    if all(word_unknown(conn, w) for w in words):
        return "new"
    if any(word_unknown(conn, w) for w in words):
        known_sets = [
            _nodes_covering_word(conn, w, status="active")
            for w in words
            if not word_unknown(conn, w)
        ]
        if not known_sets:
            return "new"
        nodes = _narrow_ancestors(conn, _intersect(known_sets), ancestor_ids)
        if len(nodes) == 0:
            return "empty_intersection"
        return sorted(nodes)
    per_word = [_nodes_covering_word(conn, w, status="active") for w in words]
    nodes = _narrow_ancestors(conn, _intersect(per_word), ancestor_ids)
    if len(nodes) == 0:
        return "empty_intersection"
    if len(nodes) == 1:
        return [next(iter(nodes))]
    return sorted(nodes)


def resolve_name_to_one(
    conn: DbConnection,
    phrase: str,
    ancestor_ids: list[int],
) -> int | None | Literal["ambiguous", "empty"]:
    words = split_constraint_words(phrase)
    if not words:
        return "empty"
    if any(word_unknown(conn, w) for w in words):
        return "empty"
    per_word = [_nodes_covering_word(conn, w, status="active") for w in words]
    nodes = _narrow_ancestors(conn, _intersect(per_word), ancestor_ids)
    if len(nodes) == 0:
        return "empty"
    if len(nodes) > 1:
        return "ambiguous"
    return next(iter(nodes))


def execute_find(
    conn: DbConnection,
    *,
    sought_phrase: str,
    synonyms: list[str],
    ancestor_ids: list[int],
    node_kind: str | None,
    synonym_cap: int,
    embedder: Embedder | None = None,
    rrf_k: int = 60,
    rrf_order: Callable[..., list[int]] | None = None,
) -> FindResult:
    syns = list(synonyms)
    if node_kind == "person":
        syns = []
    syns = syns[:synonym_cap]

    sought_words = split_constraint_words(sought_phrase)
    surface_words = surface_constraint_words(sought_phrase)
    union: set[int] = set()
    similar_mode = False
    unknown_in_sought = tuple(
        surface_words[i] for i, w in enumerate(sought_words) if word_unknown(conn, w)
    )

    # sought phrase contribution
    if not sought_words:
        pass
    elif unknown_in_sought:
        similar = _phrase_similar_set(conn, sought_words, ancestor_ids)
        union |= similar
        if similar:
            similar_mode = True
    else:
        exact = _phrase_exact_set(conn, sought_words, ancestor_ids)
        if exact is not None:
            union |= exact

    synonym_joined = False
    if embedder is None:
        for phrase in syns:
            words = split_constraint_words(phrase)
            if not words:
                continue
            if any(word_unknown(conn, w) for w in words):
                continue
            contrib = _phrase_exact_set(conn, words, ancestor_ids)
            if contrib:
                union |= contrib
                synonym_joined = True

    if not union:
        if sought_words and not unknown_in_sought and not synonym_joined:
            exact = _phrase_exact_set(conn, sought_words, ancestor_ids)
            if exact is not None and len(exact) == 0:
                retired = _retired_exact_set(conn, sought_words)
                if retired:
                    lines = tuple(_line_for_node(conn, nid) for nid in sorted(retired))
                    return FindResult(kind="retired", lines=lines)
        return FindResult(kind="nothing", lines=(), unknown_words=unknown_in_sought)

    if embedder is not None and rrf_order is not None:
        ordered_ids = rrf_order(
            conn,
            union,
            sought_phrase=sought_phrase,
            sought_words=sought_words,
            embedder=embedder,
            rrf_k=rrf_k,
            synonym_phrases=syns,
        )
    else:
        ordered_ids = sorted(union)
    lines = tuple(_line_for_node(conn, nid) for nid in ordered_ids)
    if similar_mode and unknown_in_sought:
        return FindResult(kind="similar", lines=lines, unknown_words=unknown_in_sought)
    if len(lines) == 1:
        return FindResult(kind="one", lines=lines)
    return FindResult(kind="several", lines=lines)
