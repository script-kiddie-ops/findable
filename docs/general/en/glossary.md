# Glossary

A row is a term the project documentation uses. The definition is the Findable use, not the whole industry scope.

**Russian prose** says which word the Russian copies write. `en` means the English term, with no case ending. `ru` means the Russian word stays. The bot's reply catalog is not rewritten from this table ([ADR-0026](../../adr/en/0026-english-terms-and-coding-copy.md)). There is no thesaurus beside this list and the ontology ([ADR-0029](../../adr/en/0029-no-thesaurus.md)). The industry-word list for people does not choose the word ([ADR-0041](../../adr/en/0041-industry-words.md)).

| Russian gloss | English | Russian prose | Use here |
|---|---|---|---|
| Самостоятельное размещение | Self-hosted | en | One Compose the household runs itself |
| Один арендатор | Single-tenant | en | One bot token and one database per household |
| Домохозяйство | Household | ru | The family and its places and things, remembered by one instance |
| Актор | Actor | ru | The acting party, the initiator of an event: a Telegram human or the scheduler system. Not a `person` node. A member of an allowed chat stays «участник» in Russian prose. The bot's empty-name reply is also «участник», which is `a member`. The table is `actors` |
| Порты и адаптеры | Ports and adapters | en | Domain in the center; Telegram, the routing AI model, the embedding AI model, and S3 are replaceable adapters |
| Конфигурация снаружи | Twelve-Factor config | en | Endpoints and secrets in a file and in `/run/secrets`, not in the image |
| Корень сборки | Composition root | en | Clients are built at startup from configuration |
| Конвейер | Pipeline | en | An utterance is parsed and executed in a fixed step order |
| Смысловой маршрутизатор | Semantic router | en | The routing AI model chooses intent and entities. That task is intent classification into the closed command list and slot filling of the command fields. The hierarchy slot is `placed-in`. An `assert` fills `predicate` and `value`: subject, predicate, and a text object, the RDF-triple shape. Structured outputs carries that JSON |
| Структурный вывод | Structured outputs | en | The engine constrains JSON to the Pydantic schema when it can. For the routing AI model that JSON is the command list and its slots |
| Детерминированная диспетчеризация | Deterministic dispatch | en | After parsing, code branches, not the AI model |
| AI-модель | AI model | en | A neural network. Bare "model" means a data model or a document |
| AI-модель маршрутизации | Routing AI model | en | Parses an utterance into commands |
| AI-модель эмбеддингов | Embedding AI model | en | Computes search vectors inside the process |
| Команда | Command | en | A request from the closed list |
| Закрытый список | Closed list | ru | The English identifiers a working column may store. A CHECK admits them. The application repeats the same identifiers as one closed type. Catalog tables are a machine reading and are not parents of those rows. [ADR-0035](../../adr/en/0035-closed-lists-by-check.md) |
| Событие | Event | en | An immutable fact written after a command is accepted |
| Журнал событий | Event log | en | Append-only history. Current state is the write-time projection in the same transaction |
| Проекция | Projection | en | The stored current "where", subtree, and active statements |
| Синхронная проекция | Write-time projection | en | The projection updates in the same transaction as the event |
| Список смежности | Adjacency list | en | A node stores one parent |
| Таблица замыканий | Closure table | en | Derived ancestors for "everything inside" |
| Находится в | placed-in | en | The only parent relation. Also covers "is part of". `locate` writes it. There is no `part-of` and no `attach` |
| Лежит в | placed-in | en | A thing rests in a container |
| Человек в контуре | Human-in-the-loop | en | The write waits for a person |
| Черновик | Draft | ru | A decision not yet an event. It continues by a reply to the bot's question |
| Тред черновика | Draft thread | ru | The bot's question and a reply to that message |
| Язык интерфейса | Interface language | ru | `interface_language`: `ru` or `en`. Reply templates only |
| Ответ бота | Reply | ru | Text the code sends to the chat. Not a person's answer and not an AI model's answer |
| Источник истины | System of record | en | The SQLite file |
| Один писатель | Single-writer | en | One writer connection per database file |
| Очередь входящих | Telegram update queue | en | Updates wait on Telegram until `offset`, at most 24 hours |
| Гибридный поиск | Hybrid search | en | Full text and vectors as two derived indexes. Inside one pass their lists merge by RRF. That merge is not an arm |
| Покрытие слов | Word coverage | ru | A word is found in the same node's name, alias, or current statement |
| Векторное плечо | Vector arm | ru | On `find`, the path that would add a near node to the union. It embeds the spoken object phrase and each query synonym. Near is the unset similarity threshold, so this arm adds no node. Russian prose says «векторное плечо» and inflects it; the same unused path is «плечо добавления». English says "vector arm"; slice 6 also says "add-arm" for that unused path. A full-text list is not an arm. Rank does not add a node from this arm. [ADR-0037](../../adr/en/0037-find-expands-the-set.md) |
| Плечо синонимов | Synonym arm | ru | On `find`, the path that adds nodes from query-synonym phrases through word coverage. It does not wait for the similarity threshold. Russian prose says «плечо синонимов». English says "synonym arm". [ADR-0037](../../adr/en/0037-find-expands-the-set.md) |
| Нет точного | Caveat | ru | The `find` reply when the phrase has both known and unknown words. The reply is the intersection of the known words and the sentence that there is no exact match. Those nodes are not the named thing. Not a slip of the tongue, and not a partial hit on the named thing. When the known words do not meet, this line is absent. [ADR-0019](../../adr/en/0019-word-coverage.md) |
| Слияние рангов | RRF | en | The order of a set already chosen. One `find` pass sums a full-text list and a vector list: nodes, then statements. The score is `1/(rrf_k+rank)`. This phase does not add a node and is not an arm. Not a similarity threshold |
| Составная ИИ-система | Compound AI system | en | Embedding AI model, routing AI model, SQL, and code do different jobs |
| Непрерывное архивирование | Continuous archiving | en | Litestream ships the SQLite log to S3 |
| Ротация копий | Backup rotation | en | Local snapshots of the database file |
| Снимок | Snapshot | en | One database file taken for backup |
| Восстановление | Restore | en | A person starts it. The process does not |
| Реплика архива | Replica | en | The Litestream copy in S3 |
| Сайдкар | Sidecar | en | Litestream as its own Compose service |
| Исходящая очередь | Transactional outbox | en | The event and the notify instruction commit together |
| Мягкое выбытие | Soft delete | en | The node leaves the active set; the trace remains |
| Время актуальности | Valid time | en | Until when a fact counts as true |
| Происхождение | Data lineage | en | Who, when, which utterance, which AI model, which causing event |
| Каталог данных | Data catalog | en | Kinds, fields, sensitivity, retention, source, inside this database |
| Семантический слой | Semantic layer | en | Named projections over the log |
| Наименьшие полномочия | Least privilege | en | The routing AI model proposes a command; code executes it |
| Идемпотентность | Idempotency | en | A repeated Telegram delivery does not repeat the write |
| Идемпотентный потребитель | Idempotent consumer | en | The code that makes that delivery idempotent |
| Понижение режима | Graceful degradation | en | Without S3, local copies remain; without the routing AI model, search still works |
| Безопасность использования | Safe use | ru | A product property of the same rank as recording a fact |
| Длинный опрос | Long polling | en | The process pulls updates. No inbound public address |
| Журнал упреждающей записи | WAL | en | SQLite mode Litestream reads |
| Транзакция | Transaction | en | Events and projections of one command commit together |
| Триггер | Trigger | en | `events` rejects update and delete |
| Первичный ключ | Primary key | en | The row id |
| Внешний ключ | Foreign key | en | `PRAGMA foreign_keys = ON` |
| Список допуска | Allowlist | en | The non-empty chat list |
| Живость | Liveness | en | The in-container check: the file opens and the schema version matches |
| Контейнер | Container | en | One application container, no published ports |
| Квантизация | Quantization | en | GPTQ, AWQ, or GGUF weights of the same AI model family |
| Температура | Temperature | en | The routing client sends 0. Not a settings field |
| Рассуждение | Reasoning | en | The client asks to turn it off. The trace does not enter the chat |
| Повтор | Retry | en | One more call when JSON is broken |
| Том | Volume | en | The database directory, or the embedding AI model cache |
| Связка | Correlation | en | One `correlation_id` for the events of one utterance |
| Каноническое имя | Canonical name | en | The stored nominative name |
| Псевдоним | Alias | en | A heard form or the canonical name copied into `node_aliases` |
| Сухой прогон | Dry-run | en | `restore` is tried before the file becomes the working database |
| Инкремент | Increment | en | A fine Litestream delta, kept 24 hours |
| Бакет | Bucket | en | The S3 bucket. Changing it does not rewrite old objects |
| Префикс | Prefix | en | The object prefix. A new archive starts from an empty one |
| Адаптер | Adapter | en | The replaceable edge: Telegram, the routing client, Litestream |
| Пакет чтения | Reading packet | en | The files for one task. Coding packets are English. The text stays in the source file |
| Повод правки проектной документации | Revision trigger | en | An ADR change, a specification change, an implemented slice, a noticed language clash, or a fixation of the published state that changes a snapshot picture. Not a calendar, and not the SQLite trigger |
| Слайс | Slice | ru | One specification and the code for it: from the input through the write and the reply. The next slice stays outside. The reading packet repeats that boundary. The code identifier stays `slice` |
| Вертикальная нарезка | Vertical slicing | en | Vertical slicing cuts a slice through the behavior, not as a layer of "all of the database, then all of Telegram" |
| Прогон | Walk | ru | A fictitious utterance followed through the rules. The ontology section "Прогон". Not the upward walk of edges, and not a dry-run |
| Суждение | Judgment | ru | A short conclusion of a walk, challengable in one paragraph. "Judgments from the walk" is the ontology section "Суждения прогона" |
| Спецификация на примерах | Specification by example | en | Specification by example states behavior as a concrete fictitious utterance and its outcome. The ontology walk is built that way |
| Разбор на карточках | Example Mapping | en | Example Mapping is a card session before scenarios: rules, examples, questions. The project documentation does not build specifications that way |
| Тезаурус | Thesaurus | ru | A shared list of preferred terms, synonyms, and broader or narrower terms. The project documentation has none, and the bot keeps none. A node's synonym is its alias. The human list of industry words does not choose the word. [ADR-0029](../../adr/en/0029-no-thesaurus.md), [ADR-0041](../../adr/en/0041-industry-words.md) |
| Синонимы запроса | Query synonyms | ru | Phrases the routing AI model adds on one `find` for the sought object. They are not stored and are not a thesaurus. [ADR-0037](../../adr/en/0037-find-expands-the-set.md) |
| Проектная документация | Project documentation | ru | These documents: the ADRs, the ontology, the schema, the specifications, and the snapshot. The operator-guide contents stay a separate outline. A forecast of work is outside this term. [ADR-0030](../../adr/en/0030-project-documentation.md) |
| Слепок | Snapshot | ru | The picture of the complex at the last fixation: C4 Context, C4 Container, UML deployment, and the physical SQLite DDL. The directory is `snapshot/`. It is not a requirements source. [ADR-0031](../../adr/en/0031-snapshot.md) |
| Владелец продукта | Product owner | ru | The person who accepts ADRs and specifications. The architect records them. The instruction for this person is not a reading packet. [ADR-0026](../../adr/en/0026-english-terms-and-coding-copy.md), [ADR-0032](../../adr/en/0032-orchestrator.md), [ADR-0040](../../adr/en/0040-product-owner-instruction.md) |
| Архитектор | Architect | ru | The chat that writes the project documentation and speaks Russian with the product owner. Acceptance stays with the product owner. [ADR-0009](../../adr/en/0009-languages-and-readers.md), [ADR-0032](../../adr/en/0032-orchestrator.md) |
| Оркестратор | Orchestrator | ru | Starts one slice executor after the specification is accepted. Does not accept ADRs or specifications. May be a person or an agent. Built as the dispatcher. When a gate tool cannot be run, stops and asks the product owner. [ADR-0032](../../adr/en/0032-orchestrator.md), [ADR-0038](../../adr/en/0038-dispatcher.md), [ADR-0039](../../adr/en/0039-missing-gate-tool.md) |
| Координатор | Coordinator | ru | The other named way to build the orchestrator: a cloud Project. Not used. [ADR-0032](../../adr/en/0032-orchestrator.md), [ADR-0038](../../adr/en/0038-dispatcher.md) |
| Диспетчер | Dispatcher | ru | The way the orchestrator is built: a local chat. It does not use `/multitask`. Slices run one at a time, in the foreground. [ADR-0038](../../adr/en/0038-dispatcher.md) |
| Исполнитель | Executor | ru | The person or agent who carries out one slice from the architect's documentation. An agent executor uses Composer. [ADR-0032](../../adr/en/0032-orchestrator.md) |
| Последовательная разработка по срезу | Sequential slice development | ru | One accepted slice specification, then one executor, then the next slice. The slice is done when its checks pass and the ADR-0016 command is green. [ADR-0033](../../adr/en/0033-sequential-slice-development.md) |
| Цикл среза | Slice cycle | ru | One pass from a proposed specification through acceptance, the executor, and the gates. [ADR-0033](../../adr/en/0033-sequential-slice-development.md) |
| Гейт | Gate | ru | A pass decided by an artifact. The executor's report is not a gate. [ADR-0033](../../adr/en/0033-sequential-slice-development.md) |
| Рецензент | Reviewer | ru | A person or agent who reads a named packet and returns findings, without editing. A finding is not a decision until the product owner accepts it. [ADR-0033](../../adr/en/0033-sequential-slice-development.md) |
| Дерево приложения | Application tree | ru | The directory `app/` at the repository root. The executor writes it and does not edit `docs/`. Empty until the executor writes an accepted slice. [ADR-0034](../../adr/en/0034-one-repository.md) |
| Проверка чувствительных данных | Sensitive-data check | ru | The local check before a commit and a push. It refuses `docs/conversations/`, a host `.env`, the live `.cursor/mcp.json`, and literals from the untracked `.sensitive-denylist`. Known token formats stay with `gitleaks`. [ADR-0034](../../adr/en/0034-one-repository.md), [ADR-0016](../../adr/en/0016-agent-workspace.md) |
| Composer | Composer | en | The model for an agent executor. The current id lives in the orchestrator instruction. [ADR-0032](../../adr/en/0032-orchestrator.md) |
