# ADR-0011. Safe use across four planes

- Status: accepted
- Date: 2026-11-22

## Context

Findable stores where things are and, after consent, personal data. A family installs the instance themselves. Safety postponed until "real production" gives that person neither a frame nor a clear trust boundary.

Checks are needed before commit, in CI, on a running instance, and in a written guide. An executor agent needs the pre-commit run as a tool or MCP, or the guide stays unread.

Naming a scanner now is early. The plane is still mandatory without a brand.

## Decision

Safe use is a product property of the same rank as recording a fact. When they disagree, safe use stays.

Four planes are mandatory, in detail in [security.md](../../general/en/security.md):

1. Pre-commit: secrets in the tree and static analysis. For an agent this is a tool or MCP.
2. CI on push and on merge: dependencies, image, static analysis, tests. A failing build is not shipped.
3. A running instance, one frame in development and for the installer: the database is not published, the process is not root unless a later decision says so, logs have no secrets and no raw utterances, AI-model and S3 endpoints come from configuration.
4. An operator guide in the delivery: what was checked, what the frame does not promise, which controls stay human.

This ADR does not choose scanner products. Semgrep and Snyk from the librarian bot are prior art, not a requirement.

Encryption of snapshots and of the S3 archive is named in [ADR-0017](0017-archive-encryption.md). This ADR-0011 does not choose it.

The prompt-injection boundary is named in [ADR-0018](0018-replies-and-router-boundary.md) and does not widen the routing AI model's authority.

## Consequences

Work that changes instance behavior is not done until the pre-commit plane has a command and that command has been run. Until a command is chosen, inventing a standard scanner is forbidden; skipping the plane after a command exists is also forbidden.

Where process secrets live is decided in [ADR-0013](0013-process-secrets.md). The pre-commit brands are named in [ADR-0016](0016-agent-workspace.md). ADR-0011 does not itself choose them.
