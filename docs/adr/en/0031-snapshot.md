# ADR-0031. Snapshot of the current complex

- Status: accepted
- Date: 2026-11-25

## Context

Decisions sit in separate ADRs, and the working descriptions move when a decision moves. A reader who wants the complex as it stands has to assemble that picture. The project documentation had no place that holds only that picture and is rewritten when a state is published.

## Decision

The directory `snapshot/` is the snapshot: the picture of the complex at the last fixation. Russian prose says «слепок» and inflects it. The packet identifier is `snapshot`.

Four files in each language: `c4-context.md`, `c4-container.md`, `deployment.md`, `physical-schema.md`. They start as stubs. A stub names the picture and the source document and does not draw it.

A stub is marked `stub`. A file that holds its picture is marked `current as of` and a date. The Russian copy uses «заглушка» and «сверено» for the same two states. Those words are not ADR statuses.

The pictures are C4 Context, C4 Container, a UML deployment diagram, and the physical SQLite DDL. The physical DDL follows the system of record, SQLite. Sequence diagrams stay in the ADRs and in the ontology. Classes and tables stay in the logical schema.

The snapshot is rewritten in the change that fixes the published state of the main line, when that change alters one of those pictures. A wording fix does not redraw it. This is a revision trigger ([ADR-0027](0027-adr-groups-and-reading-packets.md)). There is no calendar pass.

The snapshot is not a requirements source. When it disagrees with the schema or with an ADR, correct the snapshot. A coding packet does not include it. The packet `snapshot` is the set read to refresh the picture.

Both languages are updated in the same change. Identifiers on the diagrams stay English.

Until a SQL script exists in the application tree, `physical-schema.md` points at the logical schema and holds no DDL. The script is copied into the snapshot in the fixation that first publishes it.

## Consequences

The glossary names «слепок». The human reading list opens with the snapshot. The registry lists the English snapshot files under `snapshot`, and this ADR under `plan-revision` and `snapshot`.
