# ADR-0013. Process secrets stay in a host file and reach the container only as `/run/secrets`

- Status: accepted
- Date: 2026-11-22

## Context

An instance has process secrets: the bot token, the routing AI model key, and the S3 access key. These are not household passwords. Those are never written to the database ([ADR-0005](0005-sensitivity-classes.md)).

One person installs Findable on one host. The contract with them has to stay short. The right contract is a `.env` file that is not in git, and a `.env.example` with empty or obviously fake values.

A container environment variable shows up in `docker inspect`, is inherited by child processes, and is easy to print in an error log. Docker Compose secrets on a single host, without Swarm, do not add encryption: the value stays plaintext on disk and arrives in the container as a file at `/run/secrets/<name>`. `inspect` then shows the path, not the value. Swarm's encrypted Raft store is not required: the instance has one writer.

A separate Vault, Lockbox, or SOPS is a different class. They fit when the same secret is needed on several machines or by several people, with audit and rotation. A Vault of its own is heavier than a family bot. An accidental commit of a key is closed by the pre-commit plane already accepted, not by a secret store.

## Decision

The person copies `.env.example` to `.env`, restricts reading to the deploy user, and fills secrets there. The repository holds only empty or obviously fake values.

A service does not declare secret values in its `environment`. Compose delivers them as files under `/run/secrets/...`. Code reads the files. The human source is one host `.env`; the exact YAML shape is a delivery detail, not a second storage method.

Secrets:

- the bot token — without it the process does not start;
- the routing AI model key — the file may be absent when the chosen AI model needs no key;
- the S3 access key (id and secret) — the files are absent when S3 is unset; the Litestream sidecar then does not start.

Non-secrets live in ordinary configuration: the AI model name, a `base_url` with no key in the string, the database path, the allowed chat, and the S3 endpoint, bucket, and region. A key inside a URL is rejected. Environment variables may override non-secret configuration. They may not carry secrets.

A service receives only its own secrets. The application receives the bot token and the AI model key. Litestream receives the S3 key. They do not receive each other's values.

Later another filler, such as Yandex Lockbox on a Yandex Cloud VM, may place the same files in `/run/secrets`. The application does not change for that. HashiCorp Vault, SOPS, and Lockbox are not components of Findable.

The host `.env` stays plaintext. It is protected by host permissions and by the ban on committing it, not by Compose encryption.

## Consequences

The operator guide must describe this setup before an instance joins a family chat. The scope is in the [guide contents](../../general/en/operator-guide-plan.md). The guide itself does not exist yet.

Encryption of snapshots and of the S3 archive does not appear with this decision. [ADR-0017](0017-archive-encryption.md) names it.

The architecture sketch in which any setting could arrive as a container environment variable no longer applies to secrets.
