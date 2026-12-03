# Product owner instruction

- Status: accepted, 2026-12-01
- Decision: [ADR-0040](../../adr/en/0040-product-owner-instruction.md)

The product owner reads this instruction. That role is a person. An agent does not execute a task from this file. It is not a reading packet.

The labels below are the Cursor interface labels on the [MCP](https://cursor.com/docs/mcp) page. If a label in the window differs from that page, the page wins.

## Turning on the project MCP servers

The live file is `.cursor/mcp.json` at the git root. It is a copy of `.cursor/mcp.json.example`. The live file is not in git. It names two servers and no token: `semgrep` and `snyk`. `snyk` starts through `scripts/mcp-snyk.sh`.

The window is open on the git root, the directory that contains `.cursor/mcp.json`.

1. In the sidebar, open Customize.
2. Keep the workspace scope.
3. Find the servers `semgrep` and `snyk`.
4. Turn each toggle on. A disabled server does not appear in chat.
5. Check: in the chat, the Available Tools list contains tools from the server `semgrep` and tools from the server `snyk`.
6. If a server does not come up: the Output panel (`Ctrl+Shift+U`), and MCP Logs in the dropdown.

Once per machine, before Snyk calls, run `snyk auth`. The CLI of that user stores the session, not a project file and not an `SNYK_TOKEN` variable.

Do not connect the hosted `https://semgrep.dev/api/mcp`. Do not add another server to the project's `.cursor/mcp.json`.

## What to check before starting the orchestrator

1. The orchestrator chat is local, in Agent mode. Do not use `/multitask`. Do not create a cloud Project for this role. [Orchestrator instruction](orchestrator.md).
2. Check that the project MCP servers are running. Section [Turning on the project MCP servers](#turning-on-the-project-mcp-servers).
3. The first task is slice 1. Its specification is accepted.

When a gate tool cannot be run, the orchestrator stops and asks the product owner. It does not write or install a substitute for that tool.
