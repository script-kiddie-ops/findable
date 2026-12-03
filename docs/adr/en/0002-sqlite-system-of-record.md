# ADR-0002. SQLite is the system of record; S3 archives the log

- Status: accepted
- Date: 2026-11-22

## Context

One server process reads and writes. Clients are Telegram chats; phones do not keep their own copy. A household is thousands of nodes, not millions of vectors. The workload is point updates ("moved") and search by words and by meaning.

During development the object store is MinIO or a peer at home, or Yandex Object Storage. Another user may leave the store unset.

An early conversation called the shape local-first with bidirectional sync. For a bot with no offline clients that keep their own database, that name describes a different problem.

## Decision

The system of record is one SQLite file. It holds nodes, the log, projections, FTS5 full text, and `sqlite-vec` vectors. One application process writes it.

Full text and vectors are derived indexes of accepted records. Hybrid search merges their ranks with RRF.

Litestream continuously archives the file log to S3-compatible storage when the configuration has an endpoint and credentials. That is point-in-time recovery, not a second system of record and not a read path around SQLite.

Local rotation of SQLite snapshots is always on. Copy count and retention are set separately.

The application process computes embeddings with `fastembed`. Configuration names the embedding AI model.

## Consequences

Two writers to one file are not allowed: one application container replica.

Restore from S3 is a deliberate operation, not a background divergence of two databases.

An empty S3 block leaves a working instance with local snapshots.

Replacing the embedding AI model rebuilds vectors: the dimension is stored with the AI model choice.

PostgreSQL, Qdrant, and a separate vector server are not in the stack. The reason to add them is a measured limit of this file, by a new ADR.
