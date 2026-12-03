# Findable

One public repository ([ADR-0034](docs/adr/en/0034-one-repository.md)).

| Path | Published | What |
|---|---|---|
| [docs/](docs/README.en.md) | yes | Project documentation |
| `docs/conversations/` | no | Transcripts, the whole directory |
| [app/](app/README.en.md) | yes | Application tree. Empty for now |
| `.env` | no | Process secrets |
| `.cursor/mcp.json` | no | Live Cursor MCP config. The example `.cursor/mcp.json.example` is published |

Before a commit and a push, the hooks run `scripts/check-sensitive.sh`. On a new machine: `scripts/install-hooks.sh`, then a local `.sensitive-denylist` from `.sensitive-denylist.example`.
