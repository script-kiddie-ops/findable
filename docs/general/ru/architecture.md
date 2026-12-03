# Архитектура

Статус на 2026-11-22: набросок принят, конкретный процесс и библиотеки — в [ADR-0015](../../adr/ru/0015-runtime-and-stack.md). Доменные правила, которые pipeline обязан выполнить, лежат в [онтологии](ontology.md). Мотивы — в [ADR](../../adr/ru/README.md).

## Экземпляр

Одно домохозяйство — один Docker Compose и один токен бота. Семья пишет в Telegram. Приложение само забирает сообщения (long polling), поэтому белый адрес для установки не требуется.

```mermaid
flowchart TB
  people["Семья"] --> telegram["Telegram"]
  telegram -->|"long polling"| app

  subgraph compose["Docker Compose: один экземпляр"]
    app["Findable: бот, pipeline, fastembed"]
    db[("volume SQLite: system of record")]
    copies["backup rotation"]
    side["Litestream, если в конфиге есть S3"]
    app --> db
    db --> copies
    db --> side
  end

  app --> chat["routing AI model по base_url"]
  side -.-> s3["MinIO, Yandex Object Storage или выключено"]
```

В файл базы пишет один процесс. Litestream читает журнал этого файла и, когда S3 задан, непрерывно архивирует его (point-in-time recovery). Локальные snapshot SQLite ротируются всегда. S3 не читается в обычном запросе и не служит второй базой.

routing AI model в container не входит. В конфигурации адрес, ключ и имя AI model: локальный Qwen (vLLM или Ollama) либо удалённый провайдер вроде Kimi. Какую AI model предпочесть — [ADR-0025](../../adr/ru/0025-routing-model-preference.md). Эмбеддинги считает `fastembed` внутри процесса, на CPU; в конфигурации поле `embedding_ai_model`. Имя связано с размерностью векторов. Что новое имя делает с уже существующим файлом, не решено ([открытые вопросы](open-questions.md)). Префиксы семейства E5 подставляет приложение.

Пустые поля S3 выключают sidecar Litestream. Несекретную конфигурацию задаёт файл, и переменные окружения могут её перекрывать. Секреты процесса в окружение container не попадают: код читает `/run/secrets` ([ADR-0013](../../adr/ru/0013-process-secrets.md)).

## Что берёт на себя Telegram

Канал — сам Telegram ([ADR-0014](../../adr/ru/0014-telegram-channel.md)). На нём лежат:

- Telegram update queue: обновления ждут на стороне Telegram, пока long polling не подтвердит `offset`; второй входящей очереди нет; неподтверждённое хранится не дольше 24 часов;
- учётная запись и сессия: регистрация, пароль и доказательство личности; `telegram_user_id` и `telegram_chat_id` приходят оттуда. Наш непустой список чатов только решает, каким чатам экземпляр отвечает;
- ключ idempotency `message_id` и порядок `update_id`;
- доставка на устройства и чат, который семья перечитывает, после того как Bot API принял отправку.

Исходящая очередь `outbox` кончается в момент этого принятия. Очередь single-writer только выстраивает записи в SQLite. Учёт пользователей, веб-интерфейс и шина входящих в экземпляр не входят.

## Pipeline одной фразы

Порядок обязателен: так секрет не оседает в черновике, а повторная доставка не двоит вещь. Смысл шагов — в онтологии.

```mermaid
flowchart TD
  inbound["Обновление Telegram"] --> seen{"Это message_id уже разобран?"}
  seen -->|да| stop["Останов без новой записи"]
  seen -->|нет| link{"Reply на открытый вопрос?"}
  link -->|да| continue["Закрытый вариант кодом или разбор внутри черновика"]
  link -->|просрочен| stale["Тред закрыт, без исполнения"]
  link -->|нет| parse["routing AI model: список command"]
  stale --> reply["Ответ в чат"]
  continue --> classify
  parse --> classify["Класс каждой command"]
  classify --> strip["Секреты вынуты из списка"]
  strip --> resolve["Имена сверяются с projection"]
  resolve --> run["Однозначные command по одной"]
  run --> ask["Первая развилка: черновик и хвост"]
  run --> events["Event и write-time projection"]
  ask --> reply["Ответ в чат"]
  events --> reply
```

Те же участники, в том же порядке. Порядок развилок остаётся на схеме выше. Эта картина шага не добавляет. Статусы черновика нарисованы в [ADR-0020](../../adr/ru/0020-draft-reply-thread.md).

```mermaid
sequenceDiagram
  actor Person as Человек
  participant TG as Telegram
  participant App as Findable
  participant AI as Routing AI model
  participant DB as SQLite

  Person->>TG: Фраза
  TG->>App: Update через long polling
  App->>DB: Этот message_id уже разобран?
  alt уже разобран
    Note over App: Останов. Новой записи нет и отправки нет
  else reply на expired или на вопрос, который этот черновик уже сменил
    App->>TG: Тред устарел или вопрос сменился. Command не исполняется
  else reply на ещё открытый вопрос
    alt закрытый вариант или слово отмены
      App->>DB: Код применяет его и не зовёт AI model
    else любой другой текст reply
      App->>AI: Этот текст и payload только этого черновика
      AI-->>App: Список command
      App->>App: Класс, затем секреты вынуты
      App->>DB: Имена сверены, затем применить или спросить дальше
    end
    App->>TG: Reply на это сообщение
  else не reply
    App->>AI: Фраза как произнесена, только schema
    AI-->>App: Список command
    App->>App: Класс, затем секреты вынуты
    App->>DB: Имена сверены
    alt однозначно
      App->>DB: Event и projection, по одной command
    else первая развилка
      App->>DB: Черновик и ещё не записанный хвост
    end
    App->>TG: Reply на сообщение человека
  end
```

Пока routing AI model недоступна, новые фразы не разбираются. Поиск по уже принятым записям работает: он зовёт локальный embedding AI model и projection, не routing AI model.

Планировщик сроков — второй вход в тот же домен. Он заводит системные event истечения и поручения уведомить чат. Поручение пишется в transactional outbox той же transaction, что и event.

## Что сознательно отложено

Тексты ответов бота, численные пороги «это тот же узел» и состав виртуалок homelab. Кто входит в ответ `find`, решает покрытие слов ([ADR-0019](../../adr/ru/0019-word-coverage.md)): пороги остаются для фразы, в которой ни одно слово никого не нашло, и для порядка уже отобранных узлов. Проверки агента назначены в [ADR-0016](../../adr/ru/0016-agent-workspace.md). Таблицы и форма hybrid search — в [схеме](schema.md). Требование безопасности — в [security.md](security.md). Граница routing AI model — [ADR-0018](../../adr/ru/0018-replies-and-router-boundary.md): она предлагает command из закрытого списка, ответ бота пишет код, сырой текст пользователя данными не командует.
