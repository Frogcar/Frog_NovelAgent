import sqlite3

VERSION = 6
NAME = "story_thread_compatibility"


def apply(connection: sqlite3.Connection) -> None:
    additions = {
        "type": "TEXT NOT NULL DEFAULT 'main'",
        "description": "TEXT NOT NULL DEFAULT ''",
        "introducedChapterId": "TEXT",
        "resolvedChapterId": "TEXT",
        "importance": "INTEGER NOT NULL DEFAULT 50",
    }
    existing = {row[1] for row in connection.execute("PRAGMA table_info(story_threads)")}
    for column, definition in additions.items():
        if column not in existing:
            connection.execute(f"ALTER TABLE story_threads ADD COLUMN {column} {definition}")
    if "summary" in existing:
        connection.execute(
            "UPDATE story_threads SET description = summary WHERE description = '' AND COALESCE(summary, '') <> ''"
        )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_story_threads_project_memory "
        "ON story_threads(projectId, status, importance DESC, updatedAt DESC)"
    )
