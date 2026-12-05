-- AI-Kiwoom-Gateway local storage schema v0.1
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sequence_allocator (
    name TEXT PRIMARY KEY,
    next_value INTEGER NOT NULL CHECK(next_value >= 0)
);

INSERT OR IGNORE INTO sequence_allocator(name, next_value)
VALUES ('store_sequence', 1);

CREATE TABLE IF NOT EXISTS capture_session (
    session_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    gateway_version TEXT NOT NULL,
    gateway_commit TEXT,
    config_hash TEXT NOT NULL,
    host_instance_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK(status IN ('RUNNING','CLOSED','CRASHED')),
    notes TEXT
);

CREATE TABLE IF NOT EXISTS raw_capture (
    capture_id TEXT PRIMARY KEY,
    store_sequence INTEGER NOT NULL UNIQUE,
    session_id TEXT NOT NULL,
    collector_id TEXT NOT NULL,
    collector_sequence INTEGER NOT NULL,
    source TEXT NOT NULL,
    source_channel TEXT NOT NULL,
    source_endpoint TEXT NOT NULL,
    transport TEXT NOT NULL,
    capture_type TEXT NOT NULL,
    asset_class TEXT,
    market TEXT,
    symbol TEXT,
    request_id TEXT,
    subscription_id TEXT,
    source_time_raw TEXT,
    source_time TEXT,
    source_time_quality TEXT NOT NULL,
    received_at TEXT NOT NULL,
    capture_completed_at TEXT,
    capture_fidelity TEXT NOT NULL
        CHECK(capture_fidelity IN ('WIRE_EXACT','STRUCTURED_NATIVE')),
    request_context_json TEXT,
    payload_encoding TEXT NOT NULL
        CHECK(payload_encoding IN ('JSON','UTF8_TEXT','BASE64_BYTES')),
    payload_raw BLOB NOT NULL,
    payload_sha256 TEXT NOT NULL,
    payload_size_bytes INTEGER NOT NULL CHECK(payload_size_bytes >= 0),
    transport_status TEXT NOT NULL,
    validation_json TEXT,
    metadata_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY(session_id) REFERENCES capture_session(session_id)
);

CREATE INDEX IF NOT EXISTS idx_raw_capture_store_seq
ON raw_capture(store_sequence);

CREATE INDEX IF NOT EXISTS idx_raw_capture_session
ON raw_capture(session_id, store_sequence);

CREATE INDEX IF NOT EXISTS idx_raw_capture_endpoint
ON raw_capture(source_endpoint, store_sequence);

CREATE INDEX IF NOT EXISTS idx_raw_capture_symbol
ON raw_capture(symbol, store_sequence);

CREATE INDEX IF NOT EXISTS idx_raw_capture_received
ON raw_capture(received_at);

CREATE TABLE IF NOT EXISTS raw_segment (
    segment_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    source TEXT NOT NULL,
    source_channel TEXT NOT NULL,
    source_endpoint TEXT NOT NULL,
    market TEXT,
    symbol TEXT,
    file_path TEXT NOT NULL UNIQUE,
    format TEXT NOT NULL,
    first_store_sequence INTEGER NOT NULL,
    last_store_sequence INTEGER,
    first_received_at TEXT NOT NULL,
    last_received_at TEXT,
    event_count INTEGER NOT NULL DEFAULT 0 CHECK(event_count >= 0),
    file_size_bytes INTEGER CHECK(file_size_bytes IS NULL OR file_size_bytes >= 0),
    segment_sha256 TEXT,
    status TEXT NOT NULL
        CHECK(status IN ('OPEN','CLOSED','VERIFIED','RECOVERED','CORRUPT','ARCHIVED')),
    created_at TEXT NOT NULL,
    closed_at TEXT,
    FOREIGN KEY(session_id) REFERENCES capture_session(session_id)
);

CREATE INDEX IF NOT EXISTS idx_raw_segment_session
ON raw_segment(session_id, first_store_sequence);

CREATE INDEX IF NOT EXISTS idx_raw_segment_endpoint_symbol
ON raw_segment(source_endpoint, symbol, first_store_sequence);

CREATE TABLE IF NOT EXISTS replay_run (
    replay_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    source_session_id TEXT,
    selector_json TEXT NOT NULL,
    store_schema_version TEXT NOT NULL,
    field_map_version TEXT NOT NULL,
    normalizer_version TEXT NOT NULL,
    quality_policy_version TEXT NOT NULL,
    feature_version TEXT,
    gateway_commit TEXT,
    replay_mode TEXT NOT NULL
        CHECK(replay_mode IN ('FAST','RECEIVED_TIME_PACED','SOURCE_TIME_PACED','STEP','SINGLE_CAPTURE')),
    clock_mode TEXT NOT NULL CHECK(clock_mode = 'VIRTUAL'),
    speed_factor REAL CHECK(speed_factor IS NULL OR speed_factor > 0),
    status TEXT NOT NULL
        CHECK(status IN ('CREATED','RUNNING','COMPLETED','FAILED','CANCELLED')),
    started_at TEXT,
    finished_at TEXT,
    processed_count INTEGER NOT NULL DEFAULT 0 CHECK(processed_count >= 0),
    error_count INTEGER NOT NULL DEFAULT 0 CHECK(error_count >= 0),
    result_summary_json TEXT
);

CREATE TABLE IF NOT EXISTS replay_checkpoint (
    replay_id TEXT PRIMARY KEY,
    last_store_sequence INTEGER NOT NULL,
    virtual_time TEXT,
    processed_count INTEGER NOT NULL CHECK(processed_count >= 0),
    updated_at TEXT NOT NULL,
    FOREIGN KEY(replay_id) REFERENCES replay_run(replay_id)
);

CREATE TABLE IF NOT EXISTS storage_audit (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at TEXT NOT NULL,
    action TEXT NOT NULL,
    session_id TEXT,
    segment_id TEXT,
    capture_id TEXT,
    severity TEXT NOT NULL,
    details_json TEXT
);

INSERT OR REPLACE INTO schema_meta(key, value)
VALUES ('storage_schema_version', '0.2');

-- Durable Adapter source cursor. Cursor identity spans capture sessions.
CREATE TABLE IF NOT EXISTS source_cursor_checkpoint (
    source_identity TEXT NOT NULL,
    collector_id TEXT NOT NULL,
    last_adapter_sequence INTEGER NOT NULL CHECK(last_adapter_sequence >= 0),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (source_identity, collector_id)
);
