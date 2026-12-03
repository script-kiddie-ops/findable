# ADR-0038. The orchestrator is the dispatcher

- Status: accepted
- Date: 2026-11-30

## Context

[ADR-0032](0032-orchestrator.md) named two ways to build the orchestrator and left the choice open. The coordinator is a cloud Project. The dispatcher is a local chat. The slice specifications are accepted. The next step is one executor for slice 1, and that step needs one of the two ways.

## Decision

The orchestrator is the dispatcher: a local chat. It does not use `/multitask`. Slices run one at a time, in the foreground. The coordinator is not used, and no cloud Project is created for this role.

The rest of ADR-0032 stands. The orchestrator starts one executor after the specification is accepted, does not edit the project documentation, and does not accept an ADR or a specification. An agent executor uses Composer. The model id stays in the [orchestrator instruction](../../general/en/orchestrator.md).

## Consequences

The instruction states this choice. A launch of slice 1 does not wait on a cloud Project.

The local checks in [ADR-0016](0016-agent-workspace.md) are the development plane the executor runs when `app/` has code. This decision does not add a scanner, a bot token, or a live routing AI model.
