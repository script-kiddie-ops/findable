# Architecture

Status on 2026-11-22: the sketch is accepted, and the concrete process and libraries are in [ADR-0015](../../adr/en/0015-runtime-and-stack.md). Domain rules the pipeline must keep are in the [ontology](ontology.md). Motives are in the [ADRs](../../adr/en/README.md). Tables are in the [schema](schema.md).

## Instance

One household, one Docker Compose, one bot token. The family writes in Telegram. The application pulls updates itself (long polling), so an inbound public address is not part of install.

```mermaid
flowchart TB
  people["Family"] --> telegram["Telegram"]
  telegram -->|"long polling"| app

  subgraph compose["Docker Compose: one instance"]
    app["Findable: bot, pipeline, fastembed"]
    db[("SQLite volume: system of record")]
    copies["Local backup rotation"]
    side["Litestream, when S3 is configured"]
    app --> db
    db --> copies
    db --> side
  end

  app --> chat["Routing AI model via base_url"]
  side -.-> s3["MinIO, Yandex Object Storage, or off"]
```

One process writes the database file. Litestream reads that file's log and, when S3 is set, archives it continuously (point-in-time recovery). Local SQLite snapshots rotate regardless. Ordinary reads do not go to S3, and S3 is not a second database.

The routing AI model is not in the image. Configuration holds endpoint, credential, and AI model name: local Qwen on vLLM or Ollama, or a remote provider such as Kimi. Which AI model to prefer is [ADR-0025](../../adr/en/0025-routing-model-preference.md). Embeddings are computed in-process by `fastembed` on CPU; configuration holds the field `embedding_ai_model`. That name is tied to vector width. What a new name does to an existing file is not decided ([open questions](open-questions.md)). The application adds E5 family prefixes itself.

Empty S3 fields leave the Litestream sidecar off. A file sets non-secret configuration, and environment variables may override that. Process secrets do not enter the container environment: code reads `/run/secrets` ([ADR-0013](../../adr/en/0013-process-secrets.md)).

## What Telegram carries

The channel is Telegram itself ([ADR-0014](../../adr/en/0014-telegram-channel.md)). It carries:

- the inbound queue: updates wait on Telegram's side until long polling confirms `offset`; there is no second inbound queue; an unconfirmed update is kept for at most 24 hours;
- the account and the session: registration, the password, and the proof of identity; `telegram_user_id` and `telegram_chat_id` arrive from there. Our non-empty chat list only decides which chats this instance answers;
- the idempotency key `message_id` and the order of `update_id`;
- delivery to devices and the chat the family re-reads, after the Bot API accepts the send.

The `outbox` ends at that accept. The single-writer queue only lines up SQLite writes. An account directory, a web UI, and an inbound bus are not part of the instance.

## One utterance

Order is mandatory so a secret never lands in a draft and a redelivery never doubles a thing. Meaning of each step is in the ontology.

```mermaid
flowchart TD
  inbound["Telegram update"] --> seen{"message_id already handled?"}
  seen -->|yes| stop["Stop with no new write"]
  seen -->|no| link{"Reply to an open question?"}
  link -->|yes| continue["Closed option in code, or parse inside the draft"]
  link -->|expired| stale["Thread closed, no execution"]
  link -->|no| parse["Routing AI model: command list"]
  stale --> reply["Reply in chat"]
  continue --> classify
  parse --> classify["Class of each command"]
  classify --> strip["Secrets removed from the list"]
  strip --> resolve["Names matched to projections"]
  resolve --> run["Unambiguous commands, one by one"]
  run --> ask["First fork: draft and tail"]
  run --> events["Events and synchronous projections"]
  ask --> reply["Reply in chat"]
  events --> reply
```

The same parties, in that order. The flowchart above stays the branch order. This picture does not add a step. Draft statuses are drawn in [ADR-0020](../../adr/en/0020-draft-reply-thread.md).

```mermaid
sequenceDiagram
  actor Person
  participant TG as Telegram
  participant App as Findable
  participant AI as Routing AI model
  participant DB as SQLite

  Person->>TG: Utterance
  TG->>App: Update via long polling
  App->>DB: Seen this message_id?
  alt already handled
    Note over App: Stop. No new write and no send
  else reply to an expired question, or to one this draft has replaced
    App->>TG: Stale or replaced. No command runs
  else reply to a still-open question
    alt closed option or cancel word
      App->>DB: Code applies it and does not call the AI model
    else any other reply text
      App->>AI: That text and this draft payload only
      AI-->>App: Command list
      App->>App: Classify, then strip secrets
      App->>DB: Resolve names, then apply or ask the next question
    end
    App->>TG: Reply to that message
  else not a reply
    App->>AI: Utterance as spoken, schema only
    AI-->>App: Command list
    App->>App: Classify, then strip secrets
    App->>DB: Resolve names
    alt unambiguous
      App->>DB: Events and projections, one command at a time
    else first fork
      App->>DB: Draft, and the tail not yet written
    end
    App->>TG: Reply to the person's message
  end
```

While the routing AI model is down, new utterances are not parsed. Search over accepted records still works: it calls the local embedding AI model and the projections.

The validity scheduler is a second entry into the same domain. It writes system expire events and notify instructions. The instruction is committed in the same transaction as the event.

## Left for later

Reply wording, numeric "same node" thresholds, and the homelab VM layout. Who is in a `find` answer is word coverage ([ADR-0019](../../adr/en/0019-word-coverage.md)): the thresholds remain for a phrase whose words hit nothing, and for the order of nodes already kept. The agent checks are named in [ADR-0016](../../adr/en/0016-agent-workspace.md). The routing AI model boundary is [ADR-0018](../../adr/en/0018-replies-and-router-boundary.md): it proposes a command from a closed list, code writes the reply, and the user's raw text does not command the process. The safety requirement is in [security.md](security.md).
