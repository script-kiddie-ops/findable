# ADR-0039. A missing gate tool stops the orchestrator

- Status: accepted
- Date: 2026-12-01

## Context

[ADR-0016](0016-agent-workspace.md) names the gate tools and says the repository holds an example of the MCP config. It does not name the example path. The live `.cursor/mcp.json` is not committed. The wrapper is `scripts/mcp-snyk.sh`.

[ADR-0038](0038-dispatcher.md) makes the orchestrator a local chat that starts one executor at a time. The slice is done when the checks named in the specification pass and the local command in ADR-0016 is green, including Snyk. An agent that cannot run one of those tools can otherwise write or install a substitute and treat that as the gate.

## Decision

The example is `.cursor/mcp.json.example`. It is published. It names two servers and no token: local Semgrep, command `semgrep` with argument `mcp`, and Snyk through `scripts/mcp-snyk.sh` with `SNYK_MCP_PROFILE=lite`. The hosted Semgrep MCP is not in the example. No other server is in the example.

The live `.cursor/mcp.json` is not published. The sensitive-data check refuses that path. `.gitignore` lists it. On a developer machine the live file is a copy of the example. The copy is not a project secret and holds no token.

When a tool named in ADR-0016 cannot be run, the orchestrator stops the slice. It does not implement that tool, does not install it, and does not tell the executor to implement or install it. It asks the product owner. The slice continues only once that tool can be run.

Config files of the local command inside `app/` still appear with the first code. Those files are not a substitute for a missing tool. A scanner brand beyond ADR-0016 is still not added.

## Consequences

The [orchestrator instruction](../../general/en/orchestrator.md) states this stop. The task given to an executor includes it.

[ADR-0016](0016-agent-workspace.md) names the example path. The publication table in [ADR-0034](0034-one-repository.md) includes the live path.

This decision does not add a scanner, a bot token, or a live routing AI model. It does not fill `app/`.
