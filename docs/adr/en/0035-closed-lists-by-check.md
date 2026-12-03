# ADR-0035. Closed lists stay a CHECK

- Status: accepted
- Date: 2026-11-30

## Context

SQLite has no ENUM type. The logical schema stores an English identifier in the working column and repeats the allowed values in a `CHECK`. Catalog tables hold the same codes. Working columns do not reference those tables. [ADR-0012](0012-logical-schema.md) accepts that schema. The ontology remains the meaning of a code ([ADR-0012](0012-logical-schema.md)).

A foreign key to a dictionary looks as if it would keep the picture connected, give delete and update actions, and teach a person or an agent the ontology from SQLite alone.

## Decision

A closed list is a `CHECK` on the working column. The value stored is the English identifier. Catalog tables stay a machine reading of those codes. A working column does not reference a catalog with a foreign key. A catalog has no `ON DELETE` and no `ON UPDATE` toward the log or a projection.

The log is append-only. A cascade from a renamed or deleted code would rewrite or remove history. Blocking a delete of a code that is in use does not record a household fact. The code in the row is the fact, and a reader of that row does not join a dictionary to see it.

Some checks are a subset of the catalog. `events.command` allows `locate`, `retire`, `restore`, `assert`, and `expire`. The command catalog also contains `find` and `cancel`, which write no event. A foreign key to the catalog would allow those two into the log. The subset stays a `CHECK`.

The row shape of an event depends on `event_type`: other columns are required or empty. A dictionary of codes cannot say that. Those checks remain.

A new code is a change to the ontology, then to both schema copies, to the catalog seed, and to the application type, in one change. An inserted catalog row would let one database file grow a code the running application does not know. `schema_meta.ontology_revision` moves with the schema, not with a household insert.

Meaning stays in the ontology. A foreign key does not carry it. Catalogs do not gain a description column. Reply wording stays the reply catalog ([ADR-0021](0021-interface-language.md)).

In the application tree, each closed list that a `CHECK` names is one closed type, an `Enum` or a `Literal`, with the same identifiers. The routing AI model schema is that type for commands. The process does not load the allowed codes from the catalog tables at startup. Columns that are not the code, `writes_event` and `in_router_schema`, are read from `catalog_commands` and are not copied onto the event. There is no second dictionary type beside that closed type.

Russian prose says «закрытый список» and inflects it. `CHECK`, `Enum`, and `Literal` stay as written.

## Consequences

The catalog section of the logical schema points here. [ADR-0012](0012-logical-schema.md) still holds: the log and the write-time projections stay, and this decision neither adds those foreign keys nor removes a `CHECK`.

The glossary names the closed list.

A slice specification keeps naming these identifiers. It does not replace a `CHECK` with a dictionary table.
