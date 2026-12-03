# ADR-0017. Encryption of copies and protection of the S3 archive

- Status: accepted
- Date: 2026-11-22

## Context

The working SQLite file, the local snapshots on the same volume, and the Litestream archive hold the same data, including personal data after consent. [ADR-0013](0013-process-secrets.md) delivers keys into the container and does not encrypt these files.

Encrypting a snapshot that sits beside the plaintext database adds no boundary: the same user can read it, and the key would live on the same machine. The copy that leaves for S3 is readable by the holder of the bucket key and by the storage operator. In transit it goes over HTTPS.

The Litestream 0.5 line has no age client-side encryption: from 0.5.1 that setting stops the process from starting. From 0.5.6 an S3 replica has SSE-C, a customer key on every request. Yandex Object Storage documents KMS, not SSE-C. One prefix cannot be read both with an SSE-C key and without it.

## Decision

The application encrypts neither the working file nor the local snapshots. The person encrypts the machine disk, including a VPS disk, when the provider offers that. The database directory stays readable only by the deploy user.

By default the application does not encrypt objects in S3. The holder of the bucket key and the storage operator can read them. The guide says so.

SSE-C is off. The person turns it on only when the provider accepts a customer key. The key is the file `/run/secrets/s3_sse_customer_key`, visible only to the Litestream sidecar. In the sidecar configuration that is `sse-customer-key-path`. The field is absent when the file is absent. The person keeps a copy of the key off the server and out of the bucket. Losing the key while the disk is alive makes the S3 archive unreadable and does not touch the local database. Losing the disk and the key copy together makes such an archive unreadable.

Whether or not SSE-C is used, the guide advises: the bucket is not public; the Litestream user can write and read and has no `s3:DeleteObject`; object lifetime at the provider is not shorter than 720 hours for snapshots and 24 hours for fine increments. Object Lock does not combine with Litestream deleting on its own schedule. If the person turns Lock on, the provider policy runs the lifetime after the lock expires. The application does not configure the bucket.

Changing the SSE-C mode, changing the key, and changing the bucket or prefix do not rewrite objects already stored. The new archive starts from an empty prefix. The old prefix is read only with the previous setting and the previous key, for as long as it is needed. Switching mode on a non-empty prefix is forbidden. Turning S3 off stops the sidecar and does not delete the bucket. Turning S3 on starts the archive from the current file. Earlier history remains only in local snapshots.

## Consequences

The data-protection chapter in the [operator guide contents](../../general/en/operator-guide-plan.md) says exactly this. It does not call local files, or objects without SSE-C, encrypted by the application. It does not promise SSE-C on a provider that does not accept a customer key.

The SSE-C key is not in the list in [ADR-0013](0013-process-secrets.md). It is an extra sidecar secret, and only when the setting is on.
