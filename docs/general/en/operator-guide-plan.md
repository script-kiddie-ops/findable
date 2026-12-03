# Operator guide contents

- Status: contents only, 2026-11-22. The guide text does not exist.
- Who the text is for, once written: the person who installs Compose.
- When it must exist: before an instance joins a family chat. That is plane 4 of [safe use](security.md).

The guide is written in Russian and in English, in the application delivery tree, not instead of the project documentation. Until there is a delivery, this file only holds the contents so a chapter cannot fall out.

A future executor agent writes it. The agent must not invent steps that are not in the accepted deploy.

## Required chapters

| Chapter | Requirement from | State |
|---|---|---|
| What the frame checks and what it does not promise | [ADR-0011](../../adr/en/0011-security-baseline.md) | not written |
| Who is in the chat, where copies live, who can read the archive | ADR-0011 | not written |
| Personal data, after consent, is in the copies and in the S3 archive | ADR-0005, schema | not written |
| Process secret setup | [ADR-0013](../../adr/en/0013-process-secrets.md) | not written; scope below is fixed |
| Telegram holds the inbound queue, for at most 24 hours | [ADR-0014](../../adr/en/0014-telegram-channel.md) | not written |
| Copy rhythm and who starts a restore | [ADR-0015](../../adr/en/0015-runtime-and-stack.md) | not written |
| Protecting data on the machine, at the S3 provider, and in the archive settings | [ADR-0017](../../adr/en/0017-archive-encryption.md) | not written; scope below is fixed |
| Which routing AI model to prefer | [ADR-0025](../../adr/en/0025-routing-model-preference.md) | not written; scope below is fixed |
| One relation covers "located in" and "part of" | [ADR-0028](../../adr/en/0028-one-placed-in.md) | not written; scope below is fixed |

## Secrets chapter, scope already known

The agent who writes the guide includes every item. A missing item means the guide is not done.

- Copy `.env.example` to `.env`. The example holds only empty or obviously fake values. Do not put a real key in the example.
- Restrict reading of `.env` to the user who runs Compose.
- Three groups: the bot token (without it the bot does not start); the routing AI model key (optional when that AI model needs no key); the S3 key (if unset, Litestream does not start).
- These values reach the container as `/run/secrets` files and do not reach the service environment. The application does not see the S3 key. Litestream does not see the bot token or the AI model key.
- Settings names, secret file names, and initial values are the [settings catalog](settings.md). The guide uses those names and does not invent its own. A key inside a URL is rejected.
- Do not commit `.env`. Compose does not encrypt the file on disk.
- The guide does not call local copies, or S3 objects without SSE-C, encrypted by the application. Optional SSE-C is described in the data-protection chapter.

## Telegram queue chapter, scope already known

- Unconfirmed updates wait on Telegram's side for at most 24 hours. A longer downtime does not keep not-yet-pulled utterances in our database.
- Outbound instructions stay in the `outbox` until the Bot API accepts the send. The bot does not promise that the text reached a phone.
- A question that waits for an answer asks for a reply to that message within `draft_ttl`. The starting 24 hours can be changed. No answer expires the draft with no chat message. A reply after the deadline gets a thread refusal and is not executed ([ADR-0020](../../adr/en/0020-draft-reply-thread.md)).
- `interface_language` is `ru` or `en`, starting at `ru`. Only reply templates change. Utterances, names, and the database stay in the language in which they were spoken ([ADR-0021](../../adr/en/0021-interface-language.md)).
- A person starts a database restore. A down routing AI model, a broken S3 link, and a container restart are not reasons. The step order is in [ADR-0015](../../adr/en/0015-runtime-and-stack.md). Local copies are still not called encrypted.

## Routing AI model chapter, scope already known

The agent who writes the guide includes every item. A missing item means the guide is not done. The source is [ADR-0025](../../adr/en/0025-routing-model-preference.md).

This is a recommendation, not a condition of startup. Another name in `routing_ai_model` is allowed. The example list is not closed, and it does not promise that every build of every name passes all three points.

A preferred AI model has all three at once:

- Structured Outputs: the engine returns JSON constrained to the Pydantic schema.
- The request can turn reasoning off.
- The request can set a temperature. The client sets 0.

Examples:

- `Qwen3-8B` and other sizes of the Qwen3 family on vLLM, including quantized GPTQ or AWQ weights. The request asks for structured outputs, temperature 0, and `enable_thinking` false.
- The same Qwen3 family as a GGUF quantization on local Ollama. The request asks for a JSON schema, temperature 0, and reasoning off. Ollama cloud is not in this example.
- `Qwen2.5-Instruct` on vLLM, or as a GGUF quantization on local Ollama: a line with no separate reasoning channel, with temperature and structured outputs on that engine.
- A remote OpenAI-compatible address that accepts a JSON schema, a temperature, and a request with reasoning left off.

Search over accepted records does not depend on this AI model. The guide does not spell out how code proceeds when one of the three capabilities is missing.

## One relation chapter, scope already known

The agent who writes the guide includes every item. The source is [ADR-0028](../../adr/en/0028-one-placed-in.md).

- `placed-in` is the only parent relation. It covers both "is located in" and "is part of". A disk in a chassis and a crowbar in a box are recorded the same way.
- There is no separate part command. The reply says the node is in its parent.
- Moving a parent moves the path of what is in it, including what a person would call a part. The child's own edge is not rewritten.

## Not in the guide

Installing Semgrep, Snyk, Mypy, Bandit, or gitleaks, and any mention of OWASP ZAP. That is the development plane in [ADR-0016](../../adr/en/0016-agent-workspace.md), not the install of the bot for a family.

## Not in the secrets chapter

Choosing Vault, Lockbox, or SOPS as a required step. Another filler of the same `/run/secrets` files is allowed and is not part of the required path.

## Data-protection chapter, scope already known

The agent who writes the guide includes every item. A missing item means the guide is not done. The source is [ADR-0017](../../adr/en/0017-archive-encryption.md).

By default the application encrypts neither the working file, nor the snapshots beside it, nor the objects in S3. The path to S3 is HTTPS. Snapshots sit on the same volume as the database.

On the machine, including a VPS, the person turns on disk encryption when the provider offers it, and leaves the database directory readable only by the deploy user. The application does not do this.

At the S3 provider, whether or not SSE-C is used: the bucket is not public; the Litestream user can write and read and has no `s3:DeleteObject`; object lifetime on the provider side is not shorter than the accepted Litestream retention (snapshots 720 hours, fine increments 24 hours). Object Lock is a separate wish. It blocks Litestream from deleting old objects on its own schedule. If the person turns Lock on, deletion is the provider policy after the lock expires, not Litestream. The guide does not guess Compliance mode or a Governance bypass.

SSE-C is a setting that ships off. It is turned on only when the provider accepts a customer key. The key is a secret file for Litestream alone, not for the application. The person keeps a copy of the key off the server and out of the bucket. Losing the key while the disk is alive kills the S3 archive and does not touch the local database. Losing the disk and the paper copy together makes an SSE-C archive unreadable.

The person chooses the machine, the S3 provider, and the routing AI model, and watches whether the data in the database fits the laws that apply to them. The guide has no list of laws or countries.

Changing the SSE-C mode, changing the key itself, and changing the bucket do not rewrite objects already stored. The old prefix stays with the old key, and the new archive starts from an empty prefix. The guide forbids switching mode on a non-empty prefix. Turning S3 off stops the sidecar and does not delete the bucket. Turning S3 on starts the archive from the current file; earlier history exists only in local snapshots.
