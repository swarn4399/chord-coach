-- The song library (ADR-0049; v2 adds file_hash, ADR-0051). Applied once by
-- repo.open_library to an empty database; changing anything here needs an ADR and a
-- bump to user_version (and to repo.SCHEMA_VERSION, which must match it).
--
-- Ids are UUID strings and timestamps ISO-8601 UTC text, as in engine/core/types.py.
-- Only what can't be recomputed is stored: the Simple view and the sections are derived
-- from the Detailed chords and beats on load, and frame probabilities aren't kept.

CREATE TABLE songs (
    id               TEXT PRIMARY KEY,
    title            TEXT NOT NULL CHECK (length(title) > 0),
    duration_seconds REAL NOT NULL CHECK (duration_seconds >= 0),
    created_at       TEXT NOT NULL,
    source           TEXT NOT NULL CHECK (source IN ('file', 'mic')),
    -- Relative to the library folder. Only mic recordings keep their audio: an uploaded
    -- file is already on the user's device and is picked again to reopen it.
    audio_path       TEXT,
    -- SHA-256 of the song's audio bytes, as lowercase hex: recognises a file that is
    -- uploaded again (ADR-0051).
    file_hash        TEXT NOT NULL UNIQUE CHECK (length(file_hash) = 64),
    CHECK ((source = 'mic') = (audio_path IS NOT NULL))
) STRICT;

CREATE TABLE analyses (
    id          TEXT PRIMARY KEY,
    song_id     TEXT NOT NULL REFERENCES songs (id) ON DELETE CASCADE,
    model_name  TEXT NOT NULL CHECK (length(model_name) > 0),
    created_at  TEXT NOT NULL,
    -- The beat grid the chords were segmented on, as little-endian float64 seconds;
    -- find_sections needs it (ADR-0045).
    beat_times  BLOB NOT NULL CHECK (length(beat_times) % 8 = 0)
) STRICT;

CREATE INDEX analyses_by_song ON analyses (song_id);

-- The Detailed chart, one row per ChordEvent.
CREATE TABLE chord_events (
    id               TEXT PRIMARY KEY,
    analysis_id      TEXT NOT NULL REFERENCES analyses (id) ON DELETE CASCADE,
    start_time       REAL NOT NULL CHECK (start_time >= 0),
    end_time         REAL NOT NULL,
    root_pitch_class INTEGER NOT NULL CHECK (root_pitch_class BETWEEN 0 AND 11),
    quality          TEXT NOT NULL CHECK (length(quality) > 0 AND quality = lower(quality)),
    bass_pitch_class INTEGER CHECK (bass_pitch_class BETWEEN 0 AND 11),
    is_passing       INTEGER NOT NULL CHECK (is_passing IN (0, 1)),
    confidence       REAL CHECK (confidence BETWEEN 0 AND 1),
    CHECK (end_time > start_time)
) STRICT;

CREATE INDEX chord_events_by_analysis ON chord_events (analysis_id, start_time);

-- A user's relabel of one chord as it was shown, in either view: "from start_time to
-- end_time the chord is the corrected one; the model showed the original". Kept apart
-- from the chart so the model's output is never overwritten (ADR-0008). Correcting the
-- same span again replaces the earlier correction.
CREATE TABLE corrections (
    id                         TEXT PRIMARY KEY,
    analysis_id                TEXT NOT NULL REFERENCES analyses (id) ON DELETE CASCADE,
    start_time                 REAL NOT NULL CHECK (start_time >= 0),
    end_time                   REAL NOT NULL,
    original_root_pitch_class  INTEGER NOT NULL CHECK (original_root_pitch_class BETWEEN 0 AND 11),
    original_quality           TEXT NOT NULL
        CHECK (length(original_quality) > 0 AND original_quality = lower(original_quality)),
    original_bass_pitch_class  INTEGER CHECK (original_bass_pitch_class BETWEEN 0 AND 11),
    corrected_root_pitch_class INTEGER NOT NULL CHECK (corrected_root_pitch_class BETWEEN 0 AND 11),
    corrected_quality          TEXT NOT NULL
        CHECK (length(corrected_quality) > 0 AND corrected_quality = lower(corrected_quality)),
    corrected_bass_pitch_class INTEGER CHECK (corrected_bass_pitch_class BETWEEN 0 AND 11),
    created_at                 TEXT NOT NULL,
    note                       TEXT,
    CHECK (end_time > start_time),
    UNIQUE (analysis_id, start_time, end_time)
) STRICT;

PRAGMA user_version = 2;
