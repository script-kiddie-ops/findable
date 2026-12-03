# ADR-0033. Sequential slice development

- Status: accepted
- Date: 2026-11-29

## Context

The roles are named. The product owner accepts. The architect records. The orchestrator starts an executor. An executor carries out one slice. The checks and the local command are already decided. What was missing is one picture of that cycle: who acts, which artifact moves, and which gate has to pass.

## Decision

This way of working is sequential slice development. Russian prose says «последовательная разработка по срезу» and inflects it.

One pass through a slice is a slice cycle. Russian prose says «цикл среза». A gate is a pass that is decided by an artifact, not by an executor's report. Russian prose says «гейт» and inflects it. The gates in the [orchestrator instruction](../../general/en/orchestrator.md) are these gates.

The architect writes the slice specification from the accepted decisions. Its status starts as proposed. The specification states the behavior by example and names the checks. The product owner accepts it or returns it. The executor does not start while the status is proposed.

After acceptance, the orchestrator starts one executor, in the foreground. The executor may be a person or an agent. An agent executor writes the application code and the pytest for the checks named in the specification, in the application tree `app/`, and does not edit the project documentation. A person who is the executor follows the same specification and the same checks.

The slice is done when both gates pass: the named checks pass, and the local command in [ADR-0016](0016-agent-workspace.md) is green, including Snyk on the application tree. The executor's report is not a gate.

A clash between the code and the specification comes back to the product owner. The architect edits the text. The executor does not edit the specification to match the code. The slice is not done, and the executor runs again against the edited text. The clash does not by itself return the specification to proposed. The product owner decides that.

The architect starts the next specification when the previous one is accepted. The orchestrator starts the next executor when this slice is done and that next specification is accepted. One executor at a time.

The composition slice is the same cycle. [0009](../../specs/en/0009-composition-and-runtime.md) is accepted. Its executor waits until slice 8 is done. After slice 8 the process is not yet one container.

A reviewer reads a named packet and returns findings. Russian prose says «рецензент». The reviewer does not edit. A finding is not a decision until the product owner accepts it, and then the architect records the change. The orchestrator starts `security-pass` before the Telegram slice. It starts `operator-guide` only when the later-version list takes up the installer guide.

An open question stays open. The slice cycle does not close it.

```mermaid
flowchart TD
  draft["Architect writes the specification, status proposed"]
  accept{"Product owner accepts the specification"}
  draft --> accept
  accept -->|no| draft
  accept -->|yes| start["Orchestrator starts one executor, foreground"]
  start --> build["Executor writes the code and the pytest in the application tree `app/`"]
  build --> done{"Named checks pass and the ADR-0016 command is green"}
  done -->|no| clash["Clash returns to the product owner. The architect edits the text"]
  clash --> build
  done -->|yes| finished["Slice done"]
```

The next specification may be written once this one is accepted. The next executor waits until this slice is done and that specification is accepted.

```mermaid
sequenceDiagram
  participant PO as Product owner
  participant AR as Architect
  participant OR as Orchestrator
  participant EX as Executor
  loop until the specification is accepted
    AR->>PO: Proposed specification
    PO-->>AR: Accept or return
  end
  OR->>EX: Reading packet, one slice, foreground
  EX->>EX: Code and pytest in the application tree `app/`
  EX->>OR: Named checks and the ADR-0016 command
  alt both gates pass
    OR->>PO: Slice done
  else clash or a red command
    OR->>PO: Slice is not done
    PO->>AR: Decision
    AR->>EX: Edited specification
  end
```

```mermaid
sequenceDiagram
  participant PO as Product owner
  participant OR as Orchestrator
  participant RE as Reviewer
  participant AR as Architect
  OR->>RE: security-pass or operator-guide, readonly
  RE->>PO: Findings
  PO->>AR: An accepted finding
  AR->>AR: Edit the project documentation
```

## Consequences

The glossary names sequential slice development, the slice cycle, the gate, and the reviewer. The orchestrator instruction headings use the word gate.
