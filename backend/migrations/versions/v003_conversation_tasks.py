import sqlite3

VERSION = 3
NAME = "conversation_streaming_tasks"


def apply(connection: sqlite3.Connection) -> None:
    _add_column(
        connection,
        "messages",
        "status",
        "TEXT NOT NULL DEFAULT 'completed' CHECK(status IN ('completed', 'failed', 'cancelled'))",
    )
    _add_column(
        connection,
        "messages",
        "generationRunId",
        "TEXT REFERENCES generation_runs(localId)",
    )
    _add_column(
        connection,
        "generation_jobs",
        "conversationId",
        "TEXT REFERENCES conversations(localId)",
    )
    _add_column(
        connection,
        "generation_jobs",
        "sourceMessageId",
        "TEXT REFERENCES messages(localId)",
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_generation_jobs_conversation ON generation_jobs(conversationId, createdAt DESC)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_generation_run "
        "ON messages(generationRunId) WHERE generationRunId IS NOT NULL"
    )


def _add_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
