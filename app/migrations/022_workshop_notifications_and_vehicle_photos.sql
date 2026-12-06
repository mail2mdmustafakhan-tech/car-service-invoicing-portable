CREATE TABLE notification_reads (
    kind TEXT NOT NULL,
    source_id INTEGER NOT NULL,
    event_key TEXT NOT NULL,
    read_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (kind, source_id, event_key)
);

CREATE TABLE vehicle_photos (
    vehicle_id INTEGER PRIMARY KEY REFERENCES vehicles(id) ON DELETE CASCADE,
    mime TEXT NOT NULL CHECK (mime IN ('image/jpeg', 'image/png', 'image/webp')),
    data BLOB NOT NULL,
    version TEXT NOT NULL
);
