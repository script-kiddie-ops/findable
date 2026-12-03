# Snapshot

- Status: stub, 2026-11-25
- Decision: [ADR-0031](../../adr/en/0031-snapshot.md)

The snapshot is the picture of the complex at the last fixation. Decisions stay in the ADRs. The logical schema stays in [schema](../../general/en/schema.md). The process and the libraries stay in [stack](../../general/en/stack.md).

A file here is a stub until its picture exists. A filled file is marked current as of a date. ADR statuses are not used on these files.

Diagram identifiers are English. Both languages are updated in the same change.

When the snapshot disagrees with the schema or with an ADR, correct the snapshot. It is not a requirements source. A coding packet does not include it. The packet `snapshot` is the set read to refresh the picture.

The snapshot is rewritten in the same change that fixes the published state of the main line, when that change alters a picture this layer keeps. A wording fix does not redraw it. There is no calendar pass.

## Files

| File | Picture | Source, when the picture is drawn |
|---|---|---|
| [c4-context.md](c4-context.md) | C4 Context | [architecture](../../general/en/architecture.md), section Instance; [context](../../general/en/context.md) |
| [c4-container.md](c4-container.md) | C4 Container | [architecture](../../general/en/architecture.md), section Instance; [stack](../../general/en/stack.md) |
| [deployment.md](deployment.md) | UML deployment | [stack](../../general/en/stack.md) |
| [physical-schema.md](physical-schema.md) | SQLite DDL | the slice script, in the fixation that first publishes it |

Sequence diagrams stay in the ADRs and in the ontology. Classes and tables stay in the logical schema.

Until the script exists in the application tree, [physical-schema.md](physical-schema.md) points at the logical schema and holds no DDL.
