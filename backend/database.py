"""
SQLite database connection management, schema creation, and helpers.
"""

import sqlite3
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS games (
    id              TEXT PRIMARY KEY,
    database_id     INTEGER,
    title           TEXT NOT NULL,
    sort_title      TEXT,
    platform        TEXT DEFAULT 'MS-DOS',
    developer       TEXT,
    publisher       TEXT,
    genre           TEXT,
    series          TEXT,
    source          TEXT,
    release_date    TEXT,
    release_type    TEXT,
    rating          TEXT,
    community_rating REAL,
    community_votes  INTEGER,
    play_mode       TEXT,
    max_players     INTEGER,
    description     TEXT,
    video_url       TEXT,
    wikipedia_url   TEXT,
    manual_path     TEXT,
    application_path TEXT,
    root_folder     TEXT,
    status          TEXT,
    clone_of        TEXT,
    region          TEXT,
    version         TEXT,
    is_favorite     INTEGER DEFAULT 0,
    play_count      INTEGER DEFAULT 0,
    play_time       INTEGER DEFAULT 0,
    is_broken       INTEGER DEFAULT 0,
    is_hidden       INTEGER DEFAULT 0,
    is_completed    INTEGER DEFAULT 0,
    game_zip_path   TEXT,
    last_played     TEXT,
    metadata_import_date TEXT
);

CREATE INDEX IF NOT EXISTS idx_games_title ON games(title);
CREATE INDEX IF NOT EXISTS idx_games_genre ON games(genre);
CREATE INDEX IF NOT EXISTS idx_games_year ON games(release_date);
CREATE INDEX IF NOT EXISTS idx_games_rating ON games(community_rating DESC);

CREATE TABLE IF NOT EXISTS game_extras (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id     TEXT NOT NULL REFERENCES games(id),
    extra_type  TEXT NOT NULL,
    file_path   TEXT NOT NULL,
    zip_path    TEXT NOT NULL,
    file_size   INTEGER
);

CREATE INDEX IF NOT EXISTS idx_extras_game ON game_extras(game_id);
CREATE INDEX IF NOT EXISTS idx_extras_type ON game_extras(extra_type);

CREATE TABLE IF NOT EXISTS covers (
    game_id     TEXT PRIMARY KEY REFERENCES games(id),
    source      TEXT NOT NULL,
    file_path   TEXT,
    extracted_at TEXT
);

CREATE TABLE IF NOT EXISTS playlists (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS playlist_games (
    playlist_id TEXT NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    game_id     TEXT NOT NULL REFERENCES games(id),
    added_at    TEXT NOT NULL,
    PRIMARY KEY (playlist_id, game_id)
);
"""


def _make_connection(db_path: Path) -> sqlite3.Connection:
    """Create a connection and enable WAL mode + foreign keys."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables and indexes if they don't exist, apply migrations."""
    conn.executescript(SCHEMA_SQL)
    # Check/set schema version
    row = conn.execute(
        "SELECT version FROM schema_version ORDER BY version DESC LIMIT 1"
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,)
        )
        conn.commit()
        logger.info("Database initialized at schema version %d", SCHEMA_VERSION)
    elif row["version"] < SCHEMA_VERSION:
        _apply_migrations(conn, row["version"])
        conn.execute(
            "INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,)
        )
        conn.commit()
        logger.info("Database migrated to schema version %d", SCHEMA_VERSION)


def _apply_migrations(conn: sqlite3.Connection, from_version: int) -> None:
    """Apply any pending schema migrations."""
    if from_version < 2:
        try:
            conn.execute("ALTER TABLE games ADD COLUMN last_played TEXT")
            conn.commit()
            logger.info("Migration v2: added last_played column")
        except sqlite3.OperationalError:
            pass  # column already exists


# -- global connection registry (set by main.py at startup) --

_connection: sqlite3.Connection | None = None


def set_connection(conn: sqlite3.Connection) -> None:
    """Store the global DB connection (called from main.py startup)."""
    global _connection
    _connection = conn


def get_connection() -> sqlite3.Connection | None:
    """Return the global DB connection or None if not yet initialized."""
    return _connection
