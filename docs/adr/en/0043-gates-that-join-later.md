# ADR-0043. Gates that join later

- Status: accepted
- Date: 2026-12-03

## Context

[ADR-0016](0016-agent-workspace.md) names the local command: `ruff`, strict `mypy`, `pytest`, `bandit` at medium, `gitleaks` with `--redact`, local Semgrep, and Snyk on the application tree. `snyk container` waits for an image and stays in CI. The same ADR already leaves `pip-audit` and `trivy` out.

Before slice 3 the application has no runtime dependency, no `Dockerfile`, and one module that sees `sqlite3`. [ADR-0039](0039-missing-gate-tool.md) stops a slice when a named tool cannot be run. A tool added to the command before its file exists stops slices that have nothing for it to check.

## Decision

The local command does not grow in slices 1–5. Two tools join later. The others stay out.

`import-linter` joins in the slice that first adds a Python module other than `store`. Slice 6 adds the `embeddings` module, so that slice adds the tool. The addition does not slip past slice 7, which adds `telegram`. It is a dev dependency, invoked through `uv`. A non-zero exit stops that slice and every later slice.

The contract is one forbidden list. Every module except `findable.store` is forbidden to import `sqlite3`. The slice that adds a module adds that module to the list in the same change. `app/tests` may import `sqlite3` to build the temporary file and is outside the contract. The stack has no layer framework, and this contract does not add one. The check is a direct import. `allow_indirect_imports` stays true: another module may call `store`, and `store` is the module that imports `sqlite3`. A module that imports `sqlite3` itself still fails.

The command is `uv run lint-imports` with the application tree on the import path, `PYTHONPATH=app`, the same path pytest already uses.

`hadolint` joins in slice 9, on the `Dockerfile` that slice adds. There is no PyPI package named `hadolint`. The dev dependency is `hadolint-py`. It provides the command `hadolint` and is invoked as `uv run hadolint app/Dockerfile`. It is not installed on the machine the way `gitleaks` is, and `uv sync --no-dev` keeps it out of the image. A non-zero exit stops slice 9. An ignore in the Dockerfile states its reason and does not waive the non-root user or the base image named in [ADR-0015](0015-runtime-and-stack.md).

A missing `import-linter` or `hadolint` binary does not stop an earlier slice. From the slice that adds the tool, [ADR-0039](0039-missing-gate-tool.md) applies.

| Tool | Decision | Reason |
|---|---|---|
| `pip-audit` | Out | The dependency list is empty until slice 6. Dependency CVEs stay with Snyk on the lockfile, the brand ADR-0016 already chose. A second advisory scanner is not added |
| `trivy` | Out | No image until slice 9. Image CVEs stay with `snyk container` in CI |
| Pyright | Out | Strict `mypy` is already the type gate. A second type checker is a second red line on the same tree |
| Vulture | Out | Dead-code findings are false while a later slice is the caller. This is not a security plane |
| `uv` | Already in | [ADR-0015](0015-runtime-and-stack.md). It runs the Python tools. It is not itself a scanner |
| Safety | Out | The advisory database needs an account. The local command does not. The finding class is the one Snyk already covers |
| `pytest-cov` | Out as a stopping gate | A slice is accepted on its "How to check" list. A coverage percentage asks for tests the specification does not |
| `import-linter` | Joins at the first module after `store`, expected in slice 6, no later than slice 7 | One contract: only `store` imports `sqlite3` |
| `hadolint` | Joins in slice 9 as the dev dependency `hadolint-py` | The `Dockerfile` appears in that slice. `uv run hadolint` checks the file. It does not replace `snyk container` |

## Consequences

[ADR-0016](0016-agent-workspace.md) keeps today's command and points here for the two later tools. Slices 6, 7, and 9 name the addition in their safety plane. `hadolint` arrives with the dev dependencies through `hadolint-py`, the same way `import-linter` does. The product owner does not install a separate `hadolint` binary.
