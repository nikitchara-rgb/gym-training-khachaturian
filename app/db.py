import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / 'gym.db'


def connect():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


# добавить колонку
def _add_column_if_missing(conn, table, column, definition):
    existing = [row['name'] for row in conn.execute(f"PRAGMA table_info({table})")]
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {definition}")


# убрать колонку
def _drop_column_if_exists(conn, table, column):
    existing = [row['name'] for row in conn.execute(f"PRAGMA table_info({table})")]
    if column in existing:
        conn.execute(f'ALTER TABLE {table} DROP COLUMN {column}')


def _migrate_split_state(conn):
    cols = [row['name'] for row in conn.execute('PRAGMA table_info(user_state)')]
    if 'done_count' not in cols or 'day_started_on' not in cols:
        return  # база свежая, переносить нечего
    if conn.execute('SELECT 1 FROM split_state LIMIT 1').fetchone():
        return  # уже переносили
    conn.execute(
        'INSERT OR IGNORE INTO split_state '
        '(user_id, split_key, done_count, day_started_on) '
        'SELECT user_id, split_key, done_count, day_started_on FROM user_state '
        "WHERE split_key IS NOT NULL AND split_key <> ''"
    )


def init_db():
    conn = connect()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt          TEXT NOT NULL,
                created_at    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS profiles (
                user_id   INTEGER PRIMARY KEY,
                sex       TEXT,
                height_cm INTEGER,
                weight_kg REAL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token      TEXT PRIMARY KEY,
                user_id    INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_state (
                user_id   INTEGER PRIMARY KEY,
                split_key TEXT
            );

            CREATE TABLE IF NOT EXISTS split_state (
                user_id        INTEGER NOT NULL,
                split_key      TEXT NOT NULL,
                done_count     INTEGER NOT NULL DEFAULT 0,
                day_started_on TEXT,
                PRIMARY KEY (user_id, split_key)
            );

            CREATE TABLE IF NOT EXISTS workout_log (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,
                day_index    INTEGER NOT NULL,
                log_date     TEXT NOT NULL,
                status       TEXT NOT NULL,
                weights_json TEXT
            );

            CREATE TABLE IF NOT EXISTS exercise_cache (
                term       TEXT PRIMARY KEY,
                image_url  TEXT,
                fetched_at TEXT NOT NULL,
                info       TEXT
            );
            """
        )
        _add_column_if_missing(conn, 'exercise_cache', 'info', 'info TEXT')
        _migrate_split_state(conn)
        _drop_column_if_exists(conn, 'user_state', 'current_day')
        _drop_column_if_exists(conn, 'user_state', 'done_count')
        _drop_column_if_exists(conn, 'user_state', 'day_started_on')
        _drop_column_if_exists(conn, 'split_state', 'current_day')
        conn.commit()
    finally:
        conn.close()
