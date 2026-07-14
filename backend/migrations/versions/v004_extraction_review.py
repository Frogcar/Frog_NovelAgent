import sqlite3

VERSION = 4
NAME = "extraction_review_and_sources"


def apply(connection: sqlite3.Connection) -> None:
    _add_column(connection, "extracted_items", "acceptedTargetId", "TEXT")
    _add_column(connection, "extracted_items", "reviewedAt", "TEXT")
    _add_column(connection, "project_plans", "sourceType", "TEXT NOT NULL DEFAULT 'manual'")
    _add_column(connection, "project_plans", "sourceId", "TEXT")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS extracted_item_sources (
          extractedItemId TEXT NOT NULL,
          conversationId TEXT NOT NULL,
          messageId TEXT NOT NULL,
          createdAt TEXT NOT NULL,
          PRIMARY KEY(extractedItemId, messageId),
          FOREIGN KEY(extractedItemId) REFERENCES extracted_items(localId) ON DELETE CASCADE,
          FOREIGN KEY(conversationId) REFERENCES conversations(localId),
          FOREIGN KEY(messageId) REFERENCES messages(localId)
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_extracted_items_project_status "
        "ON extracted_items(projectId, status, createdAt DESC)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_extracted_item_sources_item ON extracted_item_sources(extractedItemId)"
    )


def _add_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
