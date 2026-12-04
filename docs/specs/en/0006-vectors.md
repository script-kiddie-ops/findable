# Slice 6. Vectors

- Status: accepted, 2026-11-30. This acceptance does not fill `app/`. The executor waits until slice 5 is done. The orchestrator starts it.
- Revision: 2026-12-03. This slice adds `import-linter` with the `embeddings` module ([ADR-0043](../../adr/en/0043-gates-that-join-later.md)).
- Revision: 2026-12-04. The `vec0` embedding columns use cosine distance.
- Sources: derived indexes [ADR-0002](../../adr/en/0002-sqlite-system-of-record.md), the stack [ADR-0015](../../adr/en/0015-runtime-and-stack.md), word coverage [ADR-0019](../../adr/en/0019-word-coverage.md), thresholds [ADR-0022](../../adr/en/0022-similarity-thresholds-later.md), the `find` union [ADR-0037](../../adr/en/0037-find-expands-the-set.md), vector tables in the [schema](../../general/en/schema.md), `rrf_k` in the [settings catalog](../../general/en/settings.md).
- Checks, once the application tree exists: [ADR-0016](../../adr/en/0016-agent-workspace.md). This file adds no scanner.

Commands arrive as a structure. Nothing in this slice polls Telegram, calls a routing AI model, or reads a settings file. The database is a temporary SQLite file. One connection writes it and loads `sqlite-vec` 0.1.9. The function receives `embedding_ai_model`, `rrf_k`, and an embedder. Tests pass a stand-in embedder and do not download an AI model. The production embedder is `fastembed` 0.9.x on CPU, in the `embeddings` module, which is the only place that adds an E5 prefix.

This slice stores vectors for accepted text and orders the `find` set that slice 3 already chose. It does not add a node by nearness. It does not say what happens when `embedding_ai_model` changes on an existing file.

## In this slice

1. A new file has one `schema_meta` row: `ontology_revision` `2026-11-23`, `embedding_ai_model` the argument, `embedding_dimensions` 384. `node_vec` and `statement_vec` are created at that dimension. The same SQL script as slices 1–5 gains these tables and the two embedding columns. A file created by an earlier script is not migrated.
2. Accepted text is embedded in the same transaction as its full-text update. The embedder sees `passage: ` plus that text. The stored vector is the floats it returned. The prefix is not stored.
3. `find` orders the active union by RRF with the passed `rrf_k`. The starting value is 60. The query embedder sees `query: ` plus the spoken phrase. Every node slice 3 kept stays. No other node joins.
4. A width other than 384 aborts that transaction. No event is written.

## Not in this slice

- A cosine cutoff, a rank cutoff, or the high / medium / low bands ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)). The vector arm of ADR-0037 still adds no node.
- Rebuilding vector tables, or any other effect, when `embedding_ai_model` on an existing file changes. That remains the open question.
- Long polling, sockets, and the routing AI model.
- A `find` reply whose content is a statement value. The answer is still the place path.
- Changing who the retirement trace names. Synonyms and vectors stay out of it. Its order stays ascending `nodes.id`.

## What is embedded

The body keeps stored spelling. Casefold stays a full-text concern.

A node body is the canonical name, then each alias whose text differs from that name, in ascending `node_aliases.id`, joined by a newline. A statement body is the predicate, a newline, and the value.

`node_vec` holds one vector per active node. `statement_vec` holds one vector per unexpired statement whose subject is active. The statement key is `subject_node_id`, `predicate`.

The same transaction that introduces or replaces that text writes the vector. An unchanged place or an unchanged statement does not call the embedder. Retire removes the node's vector and its statements' vectors. Restore computes them again. An expired statement leaves `statement_vec`. A secret is still removed before any write, and the embedder is not called with its value.

The raw utterance is not embedded.

## Order

Rank uses the spoken phrase only. A synonym is embedded with `query: ` so the unused add-arm is visible to the test, and its neighbors are discarded. `node.kind = person` still clears synonyms before that call.

Four lists, each containing only nodes already in the slice-3 union:

1. Node full text. Kept nodes whose name the phrase hits, best FTS5 rank first. Equal rank: ascending `nodes.id`.
2. Node vectors. Kept nodes that have a `node_vec` row, higher cosine similarity to the query vector first. Equal cosine: ascending `nodes.id`.
3. Statement full text. Kept nodes whose unexpired statement the phrase hits, best FTS5 rank first, one row per subject. Equal rank: ascending `nodes.id`.
4. Statement vectors. Those statements that have a `statement_vec` row, higher cosine first, one row per subject. Equal cosine: ascending `nodes.id`.

A node's score on a list is `1 / (rrf_k + rank)` when it appears, and 0 when it does not. Rank starts at 1. The node-pass score is list 1 plus list 2. The statement-pass score is list 3 plus list 4. The order score is the sum of the two passes.

The reply lists the union by that score descending, then `nodes.id` ascending. Rank does not drop a node in the union. On a write, rank still does not add a node. Cosine sorts these lists. The `vec0` embedding columns declare cosine distance, so `ORDER BY distance` is higher cosine first. No cosine value is a cutoff.

## Worked example

One active parent `полка`. Three leaves, created in this order, so their ids increase: `а монтировка`, `б монтировка`, `в монтировка`. Each name's only indexed word is `монтировка`. A fourth leaf `гвоздодёр` shares no word with that phrase.

The stand-in is a function of the prefixed string and returns 384 floats. The first three components are:

| Prefixed text | First components |
|---|---|
| `passage: а монтировка` | `1, 0, 0` |
| `passage: б монтировка` | `0, 1, 0` |
| `passage: в монтировка` | `0, 0, 1` |
| `passage: гвоздодёр` | `0.1, 0.01, 1` |
| `query: монтировка` | `0.1, 0.01, 1` |
| `query: гвоздодёр` | `0.1, 0.01, 1` |

The remaining components are 0.

`find` for `монтировка` with synonym `гвоздодёр` and `rrf_k` 60 keeps the three crowbars and not the nail puller. Full-text ranks tie, so that list is the id order `а`, `б`, `в`. Cosine order is `в`, `а`, `б`. No statement list contains them. The scores are `а` = `1/61 + 1/62`, `б` = `1/62 + 1/63`, `в` = `1/63 + 1/61`. The reply lines are `а монтировка`, `в монтировка`, `б монтировка`.

## Forbidden

- Adding a node because its vector is near, or dropping a node the union already kept.
- Storing a prefix, a raw utterance, or a secret in a vector table or in `schema_meta`.
- Freezing a cosine, or reading a similarity cutoff.
- Rebuilding `node_vec`, `statement_vec`, or `schema_meta` because the embedding AI model name changed.
- Calling Telegram, the network, or a routing AI model from this slice's tests.
- Downloading `fastembed` weights in the test. The test passes the stand-in.
- Deleting or updating `events`. A failed embedder rolls the transaction back.
- A chat reply whose wording is not the catalog row. This slice changes only the order of the repeated lines.

## How to check

Pytest, temporary file, no network. The stand-in above. `rrf_k` 60. `embedding_ai_model` `intfloat/multilingual-e5-small`.

1. The new file has one `schema_meta` row with that name and dimension 384. Each leaf write calls the embedder with `passage: ` plus the name. The stored vector equals the stand-in's floats. The table text does not contain `passage:`.
2. The worked `find` returns the three crowbars in the order `а`, `в`, `б`, and does not return `гвоздодёр`. The embedder was called with `query: монтировка` and `query: гвоздодёр`.
3. The same three names with no synonym stay the same set. Order uses only `query: монтировка`.
4. An assert of `цвет` / `синий` on `б монтировка` calls the embedder with `passage: цвет` plus a newline plus `синий`, and inserts that `statement_vec` key. Expiring the statement removes the row. The node stays active.
5. Retire of `а монтировка` removes its `node_vec` row. Restore inserts it again and calls the embedder with `passage: а монтировка`.
6. A password command whose value is `<secret-value>` does not call the embedder with that value, and no vector table contains it.
7. An embedder that returns 383 floats on a new leaf aborts the transaction. The leaf's `events` count stays 0.
8. Update and delete on `events` abort.

## Safety plane

When this slice is implemented in the application tree, the change is not done until the local command from ADR-0016 has run: `ruff`, `mypy` strict, `pytest` on a temporary database, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep `p/python`, and Snyk on that tree. This repository of project documentation does not grow a second scanner. The command does not need a token, Telegram, or a live AI model. This slice adds the `embeddings` module, so it adds `import-linter` and the contract in [ADR-0043](../../adr/en/0043-gates-that-join-later.md). `hadolint` is not in this command.
