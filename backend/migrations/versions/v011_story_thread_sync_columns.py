import sqlite3

VERSION = 11
NAME = "story_thread_sync_columns"


def apply(connection: sqlite3.Connection) -> None:
    additions = {
        "cloudId": "TEXT",
        "userId": "TEXT",
        "syncStatus": "TEXT NOT NULL DEFAULT 'local_only'",
        "version": "INTEGER NOT NULL DEFAULT 1",
    }
    existing = {row[1] for row in connection.execute("PRAGMA table_info(story_threads)")}
    for column, definition in additions.items():
        if column not in existing:
            connection.execute(f"ALTER TABLE story_threads ADD COLUMN {column} {definition}")
