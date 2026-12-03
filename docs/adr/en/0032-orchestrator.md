# ADR-0032. Orchestrator and executors

- Status: accepted, partially superseded by [ADR-0038](0038-dispatcher.md)
- Date: 2026-11-26

## Context

The product owner accepts specifications. The architect records them. An executor, a person or an agent, carries out a slice. Two chats do not see each other's messages. The shared record is the files in git.

The project documentation is written so that an orchestrator and an executor can be a person who follows it.

A subagent's model defaults to the parent's model. The local command and the reading packet are already decided. Copying them into every specification would make a second list.

## Decision

The orchestrator reads an accepted specification and starts the executor for that slice. It does not accept or edit an ADR or a specification. Acceptance stays with the product owner. The architect records the text. A clash between the specification and the code goes back to the product owner, and the architect changes the text.

Russian prose says «оркестратор» and inflects it. An AI agent speaks Russian with the product owner.

How the orchestrator is built was open here. Two ways were named. The coordinator is a cloud Project: the model loop stays in the cloud, and file edits can run on the product owner's machine. The dispatcher is a local chat. [ADR-0038](0038-dispatcher.md) chooses the dispatcher. In this project the dispatcher does not use `/multitask`. Slices run one at a time, in the foreground.

One slice at a time. The executor starts only when that specification's status is accepted. The next slice stays closed until then. An agent executor is opened on the application tree `app/` and does not edit `docs/`. A slice specification names no further directories.

An agent executor uses Composer. The current model id is recorded in [general/en/orchestrator.md](../../general/en/orchestrator.md) and in the Russian copy of that instruction. The English sentence is edited first, and the Russian sentence is brought to it in the same change. A launch does not leave the model as `inherit`. The id is not repeated in a slice specification or in the glossary. A person who is the executor follows the same specification and the same checks and is not assigned a model id.

A reviewer that only reads runs readonly. A finding is not a decision until the product owner accepts it. `security-pass` and `operator-guide` are launched only at the moments already named: before the operator-guide text, and before the Telegram slice.

The slice is done when the checks named in its specification pass and the local command in [ADR-0016](0016-agent-workspace.md) is green, including Snyk on the application tree. The executor's own report is not that signal. The scanner list stays in ADR-0016. A specification points at that plane and does not repeat the brands.

A reading packet limits which files the task reads. It is not a lock on disk. Hidden notes stay behind `.cursorignore`. The executor's workspace is the directory `app/`. The project documentation in `docs/` stays outside that workspace. A slice specification does not list the paths the executor may edit. The shell sandbox is the product's own, bubblewrap on Linux and seatbelt on macOS, configured by the run mode and `.cursor/sandbox.json`. The specification does not tell the executor to wrap itself.

The orchestrator does not close an open question.

## Consequences

The instruction is [general/en/orchestrator.md](../../general/en/orchestrator.md) and [general/ru/orchestrator.md](../../general/ru/orchestrator.md). The packet is `orchestrator`. The glossary names the product owner, the architect, the orchestrator, the coordinator, the dispatcher, and the executor.
