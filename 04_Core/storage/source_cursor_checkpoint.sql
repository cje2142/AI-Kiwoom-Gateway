-- Synthetic/test-only source cursor schema add-on.
-- Do not apply to existing Storage v0.1 databases without an approved migration.
CREATE TABLE IF NOT EXISTS source_cursor_checkpoint (
    source_identity TEXT NOT NULL,
    collector_id TEXT NOT NULL,
    last_adapter_sequence INTEGER NOT NULL CHECK(last_adapter_sequence >= 0),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (source_identity, collector_id)
);
