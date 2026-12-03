# ADR-0040. Product owner instruction

- Status: accepted
- Date: 2026-12-01

## Context

The product owner is a person. The architect records the text and speaks Russian with that person. The orchestrator and an executor may be a person or an agent. [ADR-0016](0016-agent-workspace.md) names the project MCP servers. Turning them on is a step in the Cursor window, on the machine, before a gate can use them. That step is not a slice and not a line in the orchestrator instruction.

The operator guide is for the person who installs the bot. [ADR-0016](0016-agent-workspace.md) keeps these tools out of that guide.

## Decision

The product owner instruction is [general/en/product-owner.md](../../general/en/product-owner.md) and [general/ru/product-owner.md](../../general/ru/product-owner.md). The product owner reads it. An agent does not execute a task from it. It is not a reading packet and not a row in the reading-packet registry. The human reading list names it.

The instruction says how to turn on the project MCP servers in the Cursor window and what to check before starting the orchestrator. The check that those servers are running points at that section. Button labels follow the Cursor MCP page. The page wins if a label in the window differs.

The instruction does not add a server, a token, or a scanner. It does not fill `app/`. It does not teach the family install.

## Consequences

The human reading list links the instruction. The glossary points the product owner row at it.

An agent on a slice or in the orchestrator role does not read this instruction to carry out the task.
