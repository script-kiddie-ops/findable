# Orchestrator

- Status: accepted, 2026-11-30
- Decision: [ADR-0032](../../adr/en/0032-orchestrator.md), [ADR-0038](../../adr/en/0038-dispatcher.md), [ADR-0039](../../adr/en/0039-missing-gate-tool.md)

This file is the instruction for the orchestrator, the role that starts slice executors. The orchestrator may be a person or an agent. Acceptance stays with the product owner. The architect records the text. The orchestrator is the dispatcher: a local chat. It does not use `/multitask`. Slices run one at a time, in the foreground. The coordinator is not used.

Read this file, the accepted specification, and that specification's reading packet. Do not read the rest of the tree for the task. An executor does not read this file to start further executors.

## Gates

1. One slice at a time, in the foreground. The order is [specs/en/README.md](../../specs/en/README.md).
2. Start the executor only when that specification's status is accepted.
3. The slice is done when the checks named in the specification pass and the local command in [ADR-0016](../../adr/en/0016-agent-workspace.md) is green, including Snyk on the application tree. The executor's report is not that signal. `import-linter` and `hadolint` join that command only in the slices [ADR-0043](../../adr/en/0043-gates-that-join-later.md) names. Slices 1–5 do not run them.
4. A reviewer finding is nothing until the product owner accepts it. Launch `security-pass` before the Telegram slice. Launch `operator-guide` only when the later-version list takes up the installer guide. A reviewer that only reads runs readonly and does not edit.
5. An open question stays open.
6. When a tool named in [ADR-0016](../../adr/en/0016-agent-workspace.md) cannot be run, stop the slice. Do not implement that tool, do not install it, and do not tell the executor to implement or install it. Ask the product owner. The slice continues only once the tool can be run. Config files of the local command inside `app/` still appear with the first code. Those files are not a substitute for a missing tool. `hadolint` is `uv run hadolint app/Dockerfile` from the dev dependency `hadolint-py`. It is not a binary on `PATH`.

## Executor

An executor is a person or an agent. An agent executor is opened on the application tree `app/` and does not edit `docs/`. A person follows the same specification and the same checks.

The task given to an executor includes gate 6. The executor does not implement or install a missing gate tool.

An agent executor uses Composer. The current model id is `composer-2.5`. Do not leave the model as `inherit`. When Cursor renames the id, change this sentence first and bring the Russian copy to it in the same change. Do not repeat the id in a slice specification. A person is not assigned a model id.

A clash between the specification and the code goes back to the product owner. The architect changes the text. Do not edit the specification or an ADR to match the code.
