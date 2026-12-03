# ADR-0008. Lineage and catalog inside the same database

- Status: accepted
- Date: 2026-11-22
- Revision: 2026-12-02. Operational events in this version are `secret_refusal`, `draft_cancelled`, and `draft_expired`.

## Context

The trace has to show who placed a thing, who moved it, and who threw it out. The project is also an example of data engineering: lineage, catalog, semantic layer, and a hook for observability. Separate catalog and metrics platforms at the size of one household would demonstrate the tool, not the discipline.

A future agent needs a readable dictionary of kinds, not a guess at the schema from rows.

## Decision

Metadata lives in the same SQLite database as the household.

- Lineage is the log itself: actor, message, times, parsing AI model, utterance bundle, `cause_event_id`.
- The catalog is node kinds, the command and event lists, sensitivity class, validity, and source. The ontology in the project documentation is the human original of this catalog; the machine reads its reflection in the database.
- The semantic layer is the named projections ("where now", "what is inside", "what retired"), not a separate BI service.
- Observability is operational events apart from household events, so they can be counted without rewriting the thing log. In this version the kinds are `secret_refusal`, `draft_cancelled`, and `draft_expired`. There is no `clarification` row and no `search` row.

An external catalog export or an AIOps loop, if it appears, is an adapter over the log and the queue. DataHub, OpenLineage, and a metrics warehouse are not deployed now.

## Consequences

The author of a write exists from the first accepted command. It does not have to be added later.

Personal cards are marked and can be left out of a future export.

The data-engineering demonstration is that a fact has a class, a validity time, and lineage, and that projections are recomputed from the log. Moving metadata to another system would be a new ADR.
