# Settings

- Status: accepted, 2026-11-23. The decision is [ADR-0024](../../adr/en/0024-settings-catalog.md).
- English names in the tables are canonical. The same names are used in code and in files.
- Does not replace the [ontology](ontology.md), the [schema](schema.md), the [stack](stack.md), or [ADR-0013](../../adr/en/0013-process-secrets.md).

Non-secret fields live in one read-only YAML file. The path of that file is a delivery detail and is not a row below. Secrets are separate files. The person fills them in a host `.env`; the repository holds only empty or obviously fake values. A secret in the project documentation is the placeholder `<secret-value>`.

The process reads the YAML and the secret files when it starts. Environment variables may override non-secret keys, and only those. The explicit list of such keys is not named yet: decide later. A secret in the environment is not accepted as configuration. A key inside `base_url` is rejected.

**Initial value** is what the field ships with when the person leaves it unset. A dash means there is no starting value and the person sets the field. "Decide later" means the number or the key name is not accepted yet.

**Cold restart** is a new process reading the files again. A cell states only what is already decided about that change.

**Hot change** is a change applied to the already running process, including a future chat command or menu button. The mechanism is not chosen ([open questions](open-questions.md)). "Not decided yet" in that column is neither a ban nor a permission.

The `schema_meta` row in the database records the file already created. It is not a second settings field.

## Non-secret YAML

| Name | What | Initial value | Cold restart | Hot change |
|---|---|---|---|---|
| `routing_ai_model` | Routing AI model name | — | Not decided yet. That AI model being down does not make the container unhealthy: search over accepted records continues. Slice 8 receives the name as an argument and does not read this file ([0008](../../specs/en/0008-routing-ai-model.md)) | Not decided yet |
| `base_url` | OpenAI-compatible API address, with no key in the string | — | A key inside the URL is rejected. Any other effect of an empty or new address is not decided yet. Slice 8 receives the address as an argument and does not read this file ([0008](../../specs/en/0008-routing-ai-model.md)) | Not decided yet |
| `embedding_ai_model` | Embedding AI model name for `fastembed` | `intfloat/multilingual-e5-small` | The AI model cache is its own volume: a restart with that volume still in place does not download it again. This AI model starts at 384 dimensions, written to `schema_meta.embedding_dimensions`. Slice 6 writes that row on a new file and does not rebuild an existing one ([0006](../../specs/en/0006-vectors.md)). A different dimension: the process does not open the old file; the schema version and the `schema_meta` row have to match. What happens to the projection when the name changes is not decided yet ([open questions](open-questions.md)) | Not decided yet |
| `database_path` | Path of the working SQLite file | — | Startup opens this path. Liveness: the file opens and the schema version matches. What happens to the previous file when the path changes is not decided yet | Not decided yet |
| `allowed_chat_ids` | Telegram chat allowlist | — | The list is non-empty: an empty list fails the configuration check, and the process does not start. A message from a chat outside the list is not stored and gets no reply. Slice 7 receives the list as an argument and does not read this file ([0007](../../specs/en/0007-telegram.md)) | Not decided yet |
| `household_timezone` | Household time zone, an IANA name | — | The field is required: without it the configuration check fails. Code converts a new validity time to UTC in this zone. A UTC instant already stored stays. A per-actor zone and a time-zone question in the chat are not introduced | Not decided yet |
| `interface_language` | Reply-template language | `ru` | Allowed values are `ru` and `en`. Later replies use that language's catalog. The utterance, names, statements, and the database stay as spoken | Not decided yet |
| `draft_ttl` | Draft lifetime | 24 hours | A new lifetime is applied when a question is accepted: `expires_at = delivered_at + draft_ttl`. An `expires_at` already stored stays. A question that is never accepted is closed by the scheduler after the same lifetime from `created_at` | Not decided yet. An `expires_at` already stored stays |
| `rrf_k` | Rank-fusion constant for a set already kept. The query parameter is `:rrf_k` | 60 | The next ordering of such a set uses the number just read. Slice 6 receives it as an argument and does not read this file ([0006](../../specs/en/0006-vectors.md)) | Not decided yet |
| decide later | Similarity thresholds ("the same node") | decide later | Decide later. Numbers and key names are not accepted ([ADR-0022](../../adr/en/0022-similarity-thresholds-later.md)) | Not decided yet |
| `command_cap` | Cap on the command list in one utterance | 5 | A list longer than this is rejected and writes nothing ([0002](../../specs/en/0002-assert-and-batch.md)) | Not decided yet |
| `synonym_cap` | Cap on `synonyms` in one `find` | 4 | Phrases past this cap are dropped and the `find` still runs ([0003](../../specs/en/0003-coverage-and-find.md)) | Not decided yet |
| `scheduler_interval` | How often the scheduler looks for an expired validity | decide later | Not decided yet. This is an implementation parameter ([ADR-0007](../../adr/en/0007-outbox-and-scheduler.md)) | Not decided yet |
| `local_snapshot_min_interval` | Shortest gap between local snapshots | 15 minutes | If there have been writes since the previous snapshot, a new file no more often than this gap | Not decided yet |
| `local_snapshot_keep` | How many of those files to keep | 48 | That many of the newest quarter-hour files are kept | Not decided yet |
| `local_snapshot_daily_keep_days` | How many daily local snapshots to keep | 14 days | One file a day, for that many days | Not decided yet |
| `s3_endpoint` | S3 endpoint | — | No endpoint, and the Litestream sidecar does not start. An endpoint set, and the sidecar builds its file from that endpoint and the S3 secrets | Not decided yet |
| `s3_bucket` | S3 bucket | — | Changing the bucket leaves objects already stored under the previous setting. The new archive starts from an empty prefix | Not decided yet |
| `s3_region` | S3 region | — | Not decided yet | Not decided yet |
| `s3_prefix` | Object prefix in the bucket | decide later | Changing the prefix leaves objects already stored under the previous setting. The new archive starts from an empty prefix. SSE-C mode is not switched on a non-empty prefix | Not decided yet |
| `litestream_snapshot_retention` | How long replica snapshots are kept | 720 hours | The sidecar takes this retention when it starts | Not decided yet |
| `litestream_increment_retention` | How long fine replica increments are kept | 24 hours | The sidecar takes this retention when it starts | Not decided yet |
| `litestream_sync_interval` | Replica sync interval | on the order of a second | An exact number is not set. The interval stays on that order | Not decided yet |

Turning S3 off stops the sidecar and does not delete the bucket. Turning S3 on starts the archive from the current file; earlier history remains in local snapshots.

## Secret files

The person sets the value in the file. A delivery ships no starting secret. A service receives only its own files: the application receives the bot token and the routing AI model key, Litestream receives the S3 keys. They do not receive each other's values.

| Name | What | Initial value | Cold restart | Hot change |
|---|---|---|---|---|
| `/run/secrets/bot_token` | Bot token | — | No file, and the process does not start | Not decided yet |
| `/run/secrets/ai_api_key` | Routing AI model key | — | The file may be absent when the chosen AI model needs no key. When the file is present, the application reads it | Not decided yet |
| `/run/secrets/s3_access_key_id` | S3 access key id | — | No file, and the sidecar does not start. When the file is present, Litestream reads it. The application does not receive this key | Not decided yet |
| `/run/secrets/s3_secret_access_key` | S3 secret access key | — | Same as `/run/secrets/s3_access_key_id` | Not decided yet |
| `/run/secrets/s3_sse_customer_key` | SSE-C key, sidecar only | — | No file, and SSE-C is off: the sidecar field `sse-customer-key-path` is absent. Changing the key leaves objects already stored under the previous key. The new archive starts from an empty prefix. Mode is not switched on a non-empty prefix. Losing the key while the disk is alive makes the S3 archive unreadable; the local database stays | Not decided yet |

## Not fields in this catalog

Temperature 0 and Qwen thinking left off are routing-client behavior in the [stack](stack.md), not rows in the tables ([ADR-0025](../../adr/en/0025-routing-model-preference.md)). Cancel words are the closed list in [ADR-0023](../../adr/en/0023-cancel-command.md). Word coverage is [ADR-0019](../../adr/en/0019-word-coverage.md). E5 prefixes are added by the `embeddings` module.
