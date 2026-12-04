PRAGMA foreign_keys = ON;

CREATE TABLE schema_meta (
    ontology_revision TEXT NOT NULL,
    embedding_ai_model TEXT,
    embedding_dimensions INTEGER
);

INSERT INTO schema_meta (ontology_revision) VALUES ('2026-11-23');

CREATE TABLE actors (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('human', 'system')),
    telegram_user_id TEXT,
    display_name TEXT,
    introduced_at TEXT NOT NULL
);

CREATE UNIQUE INDEX actors_telegram_user_id ON actors (telegram_user_id);
CREATE UNIQUE INDEX actors_one_system ON actors (kind) WHERE kind = 'system';

CREATE TABLE chats (
    id INTEGER PRIMARY KEY,
    telegram_chat_id TEXT NOT NULL,
    title TEXT,
    introduced_at TEXT NOT NULL
);

CREATE UNIQUE INDEX chats_telegram_chat_id ON chats (telegram_chat_id);

CREATE TABLE inbound_messages (
    id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL REFERENCES chats (id),
    telegram_message_id TEXT NOT NULL,
    reply_to_telegram_message_id TEXT,
    actor_id INTEGER NOT NULL REFERENCES actors (id),
    observed_at TEXT NOT NULL,
    received_at TEXT NOT NULL,
    UNIQUE (chat_id, telegram_message_id)
);

CREATE TABLE correlations (
    id INTEGER PRIMARY KEY,
    opening_message_id INTEGER REFERENCES inbound_messages (id),
    opened_at TEXT NOT NULL
);

CREATE UNIQUE INDEX correlations_opening_message ON correlations (opening_message_id)
WHERE opening_message_id IS NOT NULL;

CREATE TABLE events (
    id INTEGER PRIMARY KEY,
    correlation_id INTEGER NOT NULL REFERENCES correlations (id),
    cause_event_id INTEGER REFERENCES events (id),
    actor_id INTEGER NOT NULL REFERENCES actors (id),
    chat_id INTEGER NOT NULL REFERENCES chats (id),
    inbound_message_id INTEGER REFERENCES inbound_messages (id),
    command TEXT NOT NULL CHECK (command IN ('locate', 'retire', 'restore', 'assert', 'expire')),
    event_type TEXT NOT NULL CHECK (
        event_type IN (
            'node_introduced',
            'edge_set',
            'node_retired',
            'node_restored',
            'statement_set',
            'statement_expired',
            'alias_added'
        )
    ),
    parser_ai_model TEXT,
    observed_at TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    valid_until TEXT,
    node_id INTEGER,
    parent_node_id INTEGER,
    relation TEXT CHECK (relation IS NULL OR relation = 'placed-in'),
    node_kind TEXT CHECK (node_kind IS NULL OR node_kind IN ('place', 'thing', 'digital', 'person')),
    canonical_name TEXT,
    sensitivity TEXT CHECK (sensitivity IS NULL OR sensitivity IN ('ordinary', 'personal')),
    statement_predicate TEXT,
    statement_value TEXT,
    heard_alias TEXT,
    CHECK (
        (event_type = 'node_introduced'
            AND node_id IS NULL
            AND node_kind IS NOT NULL
            AND canonical_name IS NOT NULL
            AND sensitivity IS NOT NULL
            AND parent_node_id IS NULL
            AND relation IS NULL
            AND statement_predicate IS NULL
            AND statement_value IS NULL
            AND heard_alias IS NULL
            AND valid_until IS NULL)
        OR (event_type = 'edge_set'
            AND node_id IS NOT NULL
            AND parent_node_id IS NOT NULL
            AND relation IS NOT NULL
            AND node_kind IS NULL
            AND canonical_name IS NULL
            AND sensitivity IS NULL
            AND statement_predicate IS NULL
            AND statement_value IS NULL)
        OR (event_type = 'node_retired'
            AND node_id IS NOT NULL
            AND parent_node_id IS NULL
            AND relation IS NULL
            AND node_kind IS NULL
            AND canonical_name IS NULL
            AND sensitivity IS NULL
            AND statement_predicate IS NULL
            AND statement_value IS NULL
            AND heard_alias IS NULL)
        OR (event_type = 'node_restored'
            AND node_id IS NOT NULL
            AND parent_node_id IS NULL
            AND relation IS NULL
            AND node_kind IS NULL
            AND canonical_name IS NULL
            AND sensitivity IS NULL
            AND statement_predicate IS NULL
            AND statement_value IS NULL
            AND heard_alias IS NULL)
        OR (event_type = 'statement_set'
            AND node_id IS NOT NULL
            AND statement_predicate IS NOT NULL
            AND statement_value IS NOT NULL
            AND sensitivity IS NOT NULL
            AND parent_node_id IS NULL
            AND relation IS NULL
            AND node_kind IS NULL
            AND canonical_name IS NULL)
        OR (event_type = 'statement_expired'
            AND node_id IS NOT NULL
            AND statement_predicate IS NOT NULL
            AND statement_value IS NULL
            AND parent_node_id IS NULL
            AND relation IS NULL
            AND node_kind IS NULL
            AND canonical_name IS NULL
            AND sensitivity IS NULL
            AND heard_alias IS NULL)
        OR (event_type = 'alias_added'
            AND node_id IS NOT NULL
            AND heard_alias IS NOT NULL
            AND parent_node_id IS NULL
            AND relation IS NULL
            AND node_kind IS NULL
            AND canonical_name IS NULL
            AND sensitivity IS NULL
            AND statement_predicate IS NULL
            AND statement_value IS NULL)
    ),
    CHECK (
        command != 'expire'
        OR event_type IN ('node_retired', 'statement_expired')
    )
);

CREATE INDEX events_correlation_id ON events (correlation_id);
CREATE INDEX events_node_id ON events (node_id);
CREATE INDEX events_cause_event_id ON events (cause_event_id);
CREATE INDEX events_valid_until ON events (valid_until) WHERE valid_until IS NOT NULL;

CREATE TRIGGER events_append_only_update
BEFORE UPDATE ON events
BEGIN
    SELECT RAISE(ABORT, 'events are append-only');
END;

CREATE TRIGGER events_append_only_delete
BEFORE DELETE ON events
BEGIN
    SELECT RAISE(ABORT, 'events are append-only');
END;

CREATE TABLE nodes (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('place', 'thing', 'digital', 'person')),
    canonical_name TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (sensitivity IN ('ordinary', 'personal')),
    status TEXT NOT NULL CHECK (status IN ('active', 'retired')),
    introduced_event_id INTEGER NOT NULL UNIQUE REFERENCES events (id),
    status_event_id INTEGER NOT NULL REFERENCES events (id)
);

CREATE TABLE node_aliases (
    node_id INTEGER NOT NULL REFERENCES nodes (id),
    alias TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('canonical', 'heard')),
    created_event_id INTEGER NOT NULL REFERENCES events (id),
    PRIMARY KEY (node_id, alias)
);

CREATE TABLE edges (
    child_node_id INTEGER PRIMARY KEY REFERENCES nodes (id),
    parent_node_id INTEGER NOT NULL REFERENCES nodes (id),
    relation TEXT NOT NULL CHECK (relation = 'placed-in'),
    event_id INTEGER NOT NULL REFERENCES events (id),
    valid_until TEXT,
    CHECK (parent_node_id != child_node_id)
);

CREATE INDEX edges_parent_node_id ON edges (parent_node_id);

CREATE TABLE closure (
    ancestor_id INTEGER NOT NULL REFERENCES nodes (id),
    descendant_id INTEGER NOT NULL REFERENCES nodes (id),
    depth INTEGER NOT NULL CHECK (depth >= 0),
    PRIMARY KEY (ancestor_id, descendant_id),
    CHECK (ancestor_id != descendant_id OR depth = 0)
);

CREATE INDEX closure_descendant_id ON closure (descendant_id);

CREATE TABLE statements (
    subject_node_id INTEGER NOT NULL REFERENCES nodes (id),
    predicate TEXT NOT NULL,
    value TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (sensitivity IN ('ordinary', 'personal')),
    status TEXT NOT NULL CHECK (status IN ('active', 'expired')),
    valid_until TEXT,
    event_id INTEGER NOT NULL REFERENCES events (id),
    expired_event_id INTEGER REFERENCES events (id),
    PRIMARY KEY (subject_node_id, predicate),
  CHECK (
        (status = 'active' AND expired_event_id IS NULL)
        OR (status = 'expired' AND expired_event_id IS NOT NULL)
    )
);

CREATE TABLE catalog_node_kinds (
    code TEXT PRIMARY KEY CHECK (code IN ('place', 'thing', 'digital', 'person'))
);

INSERT INTO catalog_node_kinds (code) VALUES
    ('place'),
    ('thing'),
    ('digital'),
    ('person');

CREATE TABLE catalog_relations (
    code TEXT PRIMARY KEY CHECK (code = 'placed-in')
);

INSERT INTO catalog_relations (code) VALUES ('placed-in');

CREATE TABLE catalog_commands (
    code TEXT PRIMARY KEY CHECK (
        code IN ('locate', 'retire', 'restore', 'assert', 'find', 'cancel', 'expire')
    ),
    writes_event INTEGER NOT NULL CHECK (writes_event IN (0, 1)),
    in_router_schema INTEGER NOT NULL CHECK (in_router_schema IN (0, 1))
);

INSERT INTO catalog_commands (code, writes_event, in_router_schema) VALUES
    ('locate', 1, 1),
    ('retire', 1, 1),
    ('restore', 1, 1),
    ('assert', 1, 1),
    ('find', 0, 1),
    ('cancel', 0, 1),
    ('expire', 1, 0);

CREATE TABLE catalog_event_types (
    code TEXT PRIMARY KEY CHECK (
        code IN (
            'node_introduced',
            'edge_set',
            'node_retired',
            'node_restored',
            'statement_set',
            'statement_expired',
            'alias_added'
        )
    )
);

INSERT INTO catalog_event_types (code) VALUES
    ('node_introduced'),
    ('edge_set'),
    ('node_retired'),
    ('node_restored'),
    ('statement_set'),
    ('statement_expired'),
    ('alias_added');

CREATE TABLE catalog_sensitivity (
    code TEXT PRIMARY KEY CHECK (code IN ('ordinary', 'personal'))
);

INSERT INTO catalog_sensitivity (code) VALUES
    ('ordinary'),
    ('personal');

INSERT INTO actors (kind, telegram_user_id, display_name, introduced_at)
VALUES ('system', NULL, 'scheduler', '2026-01-01T00:00:00Z');

CREATE VIRTUAL TABLE node_fts USING fts5(
    node_id UNINDEXED,
    status UNINDEXED,
    text,
    tokenize='trigram'
);

CREATE VIRTUAL TABLE statement_fts USING fts5(
    subject_node_id UNINDEXED,
    predicate UNINDEXED,
    status UNINDEXED,
    text,
    tokenize='trigram'
);

CREATE TABLE outbox (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind = 'notify'),
    body TEXT NOT NULL,
    chat_id INTEGER NOT NULL REFERENCES chats (id),
    draft_id INTEGER,
    reply_to_telegram_message_id TEXT,
    sent_telegram_message_id TEXT,
    delivered_at TEXT,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT
);

CREATE TABLE drafts (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('open', 'resolved', 'cancelled', 'expired')),
    question_kind TEXT NOT NULL CHECK (
        question_kind IN (
            'which_node',
            'confirm_chain',
            'parent_conflict',
            'confirm_personal',
            'retire_children',
            'restore_parent'
        )
    ),
    correlation_id INTEGER NOT NULL REFERENCES correlations (id),
    payload_json TEXT NOT NULL,
    current_outbox_id INTEGER REFERENCES outbox (id),
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    closed_at TEXT
);

CREATE INDEX drafts_expires_at_open ON drafts (expires_at) WHERE status = 'open';

CREATE UNIQUE INDEX outbox_chat_sent ON outbox (chat_id, sent_telegram_message_id)
WHERE sent_telegram_message_id IS NOT NULL;

CREATE INDEX outbox_undelivered ON outbox (id) WHERE delivered_at IS NULL;

CREATE TABLE ops_events (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (
        kind IN ('secret_refusal', 'draft_cancelled', 'draft_expired')
    ),
    detail_json TEXT NOT NULL
);

CREATE VIRTUAL TABLE node_vec USING vec0(
    node_id INTEGER PRIMARY KEY,
    embedding float[384] distance_metric=cosine
);

CREATE VIRTUAL TABLE statement_vec USING vec0(
    subject_node_id INTEGER,
    predicate TEXT,
    embedding float[384] distance_metric=cosine
);