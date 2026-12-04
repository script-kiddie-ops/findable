"""Embedding AI model: E5 prefixes and fastembed production embedder."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

EMBEDDING_DIMENSIONS = 384
PASSAGE_PREFIX = "passage: "
QUERY_PREFIX = "query: "
DEFAULT_EMBEDDING_MODEL = "intfloat/multilingual-e5-small"


class Embedder(Protocol):
    def __call__(self, text: str) -> list[float]: ...


def node_passage_body(canonical_name: str, aliases: list[str]) -> str:
    parts = [canonical_name]
    for alias in aliases:
        if alias != canonical_name:
            parts.append(alias)
    return "\n".join(parts)


def statement_passage_body(predicate: str, value: str) -> str:
    return f"{predicate}\n{value}"


def embed_passage(embedder: Embedder, body: str) -> list[float]:
    return embedder(f"{PASSAGE_PREFIX}{body}")


def embed_query(embedder: Embedder, phrase: str) -> list[float]:
    return embedder(f"{QUERY_PREFIX}{phrase}")


def make_fastembed_embedder(model_name: str) -> Callable[[str], list[float]]:
    from fastembed import TextEmbedding

    model = TextEmbedding(model_name)

    def _embed(text: str) -> list[float]:
        vectors = list(model.embed([text]))
        return list(vectors[0])

    return _embed


class EmbeddingDimensionError(ValueError):
    """Raised when an embedder returns the wrong vector width."""
