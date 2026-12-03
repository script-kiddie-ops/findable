# ADR-0022. Similarity thresholds after a development database

- Status: accepted, partially superseded by [ADR-0037](0037-find-expands-the-set.md)
- Date: 2026-11-23

## Context

Word coverage already decides who is in the set when at least one word hits ([ADR-0019](0019-word-coverage.md)). Numeric similarity thresholds remain for a phrase whose words hit nothing, for the order of nodes already kept, and, on `find`, for near nodes that join the union ([ADR-0037](0037-find-expands-the-set.md)). There is no live database on which those numbers can be seen.

## Decision

Similarity thresholds are not set in the project documentation and do not enter the first coding specification as numbers. They are agreed later, during development, against a database that already holds events and nodes. That database is fictitious, not a person's household.

Until that check, code may keep the thresholds as configuration keys with no accepted cutoffs. The starting `:rrf_k` of 60, when a number is needed earlier, stays as in [ADR-0015](0015-runtime-and-stack.md) and is not a similarity threshold.

## Consequences

A specification that freezes a cosine, a rank, or the high / medium / low bands conflicts with this decision. On `find`, the same unset number also decides which near nodes join the union ([ADR-0037](0037-find-expands-the-set.md)). Until the number exists, that arm adds no node.
