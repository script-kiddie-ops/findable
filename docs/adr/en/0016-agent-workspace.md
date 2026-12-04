# ADR-0016. Executor agent workspace

- Status: accepted
- Date: 2026-11-22
- Revision: 2026-12-03. Two later tools and the tools that stay out are [ADR-0043](0043-gates-that-join-later.md). Slices 1–5 run the list below only.

## Context

[ADR-0011](0011-security-baseline.md) made the pre-commit plane mandatory and forbade naming a scanner brand before a separate conversation. That conversation has happened. The instance has no inbound HTTP, so a dynamic web-application proxy scanner has no target here.

## Decision

The agent writes code in the application tree and reads the project documentation. The workspace has no live bot, no bot token, and no family database file.

One local command is the same before a commit and in CI. It needs no account.

- `ruff`
- `mypy`, strict from the first commit. A dev dependency, invoked through `uv`
- `pytest`. The test database is a temporary file; a pipeline test needs neither the network nor Telegram
- `bandit`. A non-zero exit stops the task. The starting severity is medium, and the threshold lives in the repository config. A dev dependency, invoked through `uv`
- `gitleaks` with `--redact`. A clean run means "no known token formats"
- local `semgrep`. The ruleset lives in the repository; the starting point is `p/python`

Slices 1–5 run that list and do not run `import-linter` or `hadolint`. The slice that first adds a Python module other than `store` adds `import-linter`. Slice 6 adds the `embeddings` module, so that is the expected slice, and the addition does not slip past slice 7. Slice 9 adds `hadolint` on `Dockerfile`. The contract, the rejects, and the install are [ADR-0043](0043-gates-that-join-later.md). A missing binary for either tool does not stop an earlier slice.

Semgrep is available to the agent as a local MCP: command `semgrep`, argument `mcp`. The configuration has no token. The hosted `https://semgrep.dev/api/mcp` is not connected.

The Snyk MCP is started through the wrapper `scripts/mcp-snyk.sh`. The MCP server environment sets `SNYK_MCP_PROFILE=lite` and contains no token. The script changes to the repository root and runs the already installed global CLI as `snyk mcp -t stdio`. If `snyk` is not on `PATH`, the script stops and asks for a one-time `npm install -g snyk@latest`. The wrapper does not substitute a cold `npx`. Once per developer machine, `snyk auth` is run. The CLI of that user stores the session, not a project file and not an `SNYK_TOKEN` variable. The live `.cursor/mcp.json` is not committed. The example is `.cursor/mcp.json.example` ([ADR-0039](0039-missing-gate-tool.md)).

Image analysis is `snyk container`, in CI, once an image exists. It is not in the agent profile. `pip-audit` and `trivy` are not in this set. A Snyk repeat on a clean CI machine does not sign in by itself without a saved session. If CI needs its own secret, that secret is not written into `mcp.json` and does not become a bot-container secret.

`snyk code test` sends source to Snyk for analysis. Only the application tree is scanned. The run does not include `.env`, the database, snapshots, or transcripts. Snyk Code Local Engine is not required.

Slice 9 may still exit 1 when the only open findings are these two, and no others: Path Traversal in `findable/main.py` from the process argument that names the configuration file (`33f6e633-4149-4f7a-8927-b00f317a9894`), and SQL Injection in `findable/main.py` whose reported sink is `sqlite_vec.serialize_float32` (`7d7a1ff4-61ee-4d09-afa2-6d0a267f825c`). The argument is the operator's Compose path. It is rejected unless it is absolute and contains no `..`. The reported sink serializes a float vector. It is not a SQL string built from that path. No Snyk ignore is added, and the rule stays on. Any other finding still fails the slice.

OWASP ZAP is not in this set. The instance has no inbound HTTP, and a proxy is not placed on the path to Telegram or to the routing AI model.

The agent does not disable a rule and does not pass `--no-verify` to make a run green. Other project MCPs, toward the live database, Telegram, or the routing AI model, are not installed.

The files for this command appear when `app/` gains code ([ADR-0034](0034-one-repository.md)). Until then the tree is empty, and a second scanner is not added. Once the application tree has code, a change to its behavior is not done until the local command has been run and the agent has run Snyk on that tree.

## Consequences

The brands of the pre-commit plane are named here. [ADR-0011](0011-security-baseline.md) still describes the four planes and does not itself choose the brands.

The operator guide does not teach installing these tools and does not mention ZAP. This is the development plane, not the install of the bot for a family.

Encryption of snapshots and of the S3 archive is named in [ADR-0017](0017-archive-encryption.md).

This ADR does not write application code and does not write the first coding specification. The application tree is `app/` ([ADR-0034](0034-one-repository.md)). A specification may be written now.
