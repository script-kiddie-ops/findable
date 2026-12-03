# Findable

Один публичный репозиторий ([ADR-0034](docs/adr/ru/0034-one-repository.md)).

| Путь | Публикуется | Что |
|---|---|---|
| [docs/](docs/README.md) | да | Проектная документация |
| `docs/conversations/` | нет | Переписки, каталог целиком |
| [app/](app/README.md) | да | Дерево приложения. Пока пусто |
| `.env` | нет | Секреты процесса |
| `.cursor/mcp.json` | нет | Живая конфигурация MCP для Cursor. Пример `.cursor/mcp.json.example` публикуется |

Перед коммитом и пушем хуки вызывают `scripts/check-sensitive.sh`. На новой машине: `scripts/install-hooks.sh`, затем свой `.sensitive-denylist` по образцу `.sensitive-denylist.example`.
