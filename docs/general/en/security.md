# Safe use

- Status: accepted, 2026-11-22
- Decision: [ADR-0011](../../adr/en/0011-security-baseline.md)

Safe use is a Findable property of the same rank as recording a fact. When a convenient phrasing and safe use disagree, safe use stays.

The household database stores where things are and, after an explicit yes, personal data. An instance sits with a family and is copied to whatever archive they configured. Texts that ship with the project documentation, and later with the app, give the person who installs the bot a plain minimum: what is already checked, what the frame does not promise, and which controls remain human.

## Four mandatory planes

All four work before an instance may join a family chat. Development and a lasting install share one frame.

1. **Pre-commit.** No secrets in the tree; the diff goes through static analysis. An executor, human or agent, is not done until this run has passed. In the development environment the same run is a tool or MCP, not only a paragraph in the instructions.
2. **CI.** On push and on a merge request: dependencies, container image, static analysis again, tests. A build that fails the plane is not a release artifact.
3. **Running instance.** The same checks in development and on a self-hosted Compose: the database file is not published, the process is not root unless a later decision says so, process logs contain neither secret values nor raw utterances, the AI-model endpoint and S3 come from configuration, not from the image.
4. **Operator guide.** Ships with the install. It states what the frame checks, what it does not guarantee, and what stays with the human: bot token, chat membership, where database copies sit, who can read the archive.

The pre-commit brands are named in [ADR-0016](../../adr/en/0016-agent-workspace.md): `ruff`, `mypy`, `pytest`, `bandit`, `gitleaks`, local Semgrep, and Snyk. OWASP ZAP is not among them: the instance has no inbound HTTP. This document still describes the planes. The command list lives in ADR-0016.

The prompt-injection boundary is [ADR-0018](../../adr/en/0018-replies-and-router-boundary.md). The routing AI model proposes a command from a closed list, code writes the reply, and a secret is not written to disk ([ontology](ontology.md), [schema](schema.md)). The ordinary log contains neither the request to the AI model nor the utterance text.

## What the schema already enforces

- A secret value is absent from the log, projections, drafts, full text, vectors, `ops_events`, and `outbox.body`.
- Personal data is in the database after consent. SQLite copies and the S3 archive contain it too. The operator guide says so in plain words.
- While personal data waits for confirmation it sits in `drafts`. A draft is part of the database file and travels with the same copies.
- A remote routing AI model sees the request text even when the secret is not stored. A local AI model does not cross that boundary. The choice stays in configuration.

The application encrypts neither the working file nor the local snapshots. S3 objects are unencrypted by default too. Optional SSE-C and the bucket advice are in [ADR-0017](../../adr/en/0017-archive-encryption.md). Delivery of process secrets into the container is decided in [ADR-0013](../../adr/en/0013-process-secrets.md) and does not by itself encrypt the files.

## Public text

The project documentation is written as if the repository were already public. There is no second, scrubbed copy. What cannot be shown outside is not in a tracked file. Raw conversations stay out of the published tree ([ADR-0034](../../adr/en/0034-one-repository.md)).
