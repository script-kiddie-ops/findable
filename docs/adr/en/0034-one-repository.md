# ADR-0034. One public repository

- Status: accepted
- Date: 2026-11-29
- Revision: 2026-12-03. The documentation directory is `docs/`. Narrative files are under `docs/general/`.

## Context

The project documentation and the application code are published as one GitHub repository, so a colleague, an employer, a user, or a fork can continue from the same tree. [ADR-0010](0010-public-safe-docs.md) already required one public-safe tree and kept transcripts local. [ADR-0013](0013-process-secrets.md) keeps the host `.env` out of git. [ADR-0016](0016-agent-workspace.md) names `gitleaks` for known token formats. That check does not know a home path, a name, or an address.

The directory `docs` holds the project documentation. The documents are still called the project documentation ([ADR-0030](0030-project-documentation.md)).

## Decision

The git root is the parent of `docs`. One repository holds both trees.

| Path from the git root | Published | What |
|---|---|---|
| `docs/` | yes | Project documentation, except the row below |
| `docs/conversations/` | no | Transcripts and the local storage note. The whole directory |
| `app/` | yes | Application tree. Empty until a specification is accepted. The executor writes here and does not edit `docs/` |
| `.env`, `.env.*` except `.env.example` | no | Process secrets ([ADR-0013](0013-process-secrets.md)) |
| `.sensitive-denylist` | no | Literals that must not be published |
| `.cursor/mcp.json` | no | Live Cursor MCP config. The example `.cursor/mcp.json.example` is published ([ADR-0016](0016-agent-workspace.md), [ADR-0039](0039-missing-gate-tool.md)) |

`human_notes/` stays out of the agent's read set through `.cursorignore`. A committed note in that directory is published. The sensitive-data check is the gate for a literal on the denylist.

The executor's workspace is `app/`. A slice specification still names no further directories.

The sensitive-data check is `scripts/check-sensitive.sh`. It runs before a commit, on the staged files, and before a push, on the commits being pushed. It refuses an unpublished path from the table. When `.sensitive-denylist` exists, it also refuses those literals, matched without regard to case, and prints the file and the line number, not the line text. A denylist line shorter than 3 characters is ignored. A missing denylist does not fail the check: a fork has none. The machine that publishes keeps the file. Hooks live in `.githooks/` and are installed by `scripts/install-hooks.sh` into `.git/hooks`. The installer does not change git configuration.

Known token formats stay with `gitleaks` in the ADR-0016 command. This check is not a second scanner brand. The files of that command appear when `app/` gains code. This decision does not add them.

Russian prose says «дерево приложения» and «проверка чувствительных данных» and inflects them. The file name `.sensitive-denylist` stays as written.

## Consequences

[ADR-0010](0010-public-safe-docs.md) still requires a public-safe tree and no scrubbed second copy. Its sentence that only `conversations/private/` is untracked, and that the scheme is `conversations/README.md`, is withdrawn. The scheme is this decision. A clone does not restore transcripts.

[ADR-0015](0015-runtime-and-stack.md) no longer keeps application code out of the repository. The code is `app/`, and this decision does not fill it.

[ADR-0016](0016-agent-workspace.md) still does not write application code. The application tree is `app/`.

The glossary names the application tree and the sensitive-data check.

Accepting a specification still does not start code in `app/`.
