-- Schema v2 -> v3 (ADR-0054): each chord's runner-up labels. Chords saved before this
-- have none, so the table starts empty. Must match the table in schema.sql.
CREATE TABLE chord_alternatives (
    chord_event_id   TEXT NOT NULL REFERENCES chord_events (id) ON DELETE CASCADE,
    rank             INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 3),
    root_pitch_class INTEGER NOT NULL CHECK (root_pitch_class BETWEEN 0 AND 11),
    quality          TEXT NOT NULL CHECK (length(quality) > 0 AND quality = lower(quality)),
    probability      REAL NOT NULL CHECK (probability BETWEEN 0 AND 1),
    PRIMARY KEY (chord_event_id, rank)
) STRICT;

PRAGMA user_version = 3;
