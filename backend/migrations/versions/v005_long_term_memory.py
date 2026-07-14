import sqlite3

from backend.migrations.versions.v001_baseline import SYNC_COLUMNS

VERSION = 5
NAME = "long_term_memory_and_context_compiler"


def apply(connection: sqlite3.Connection) -> None:
    _add_column(connection, "project_plans", "contentProhibitions", "TEXT NOT NULL DEFAULT ''")
    _add_column(
        connection,
        "background_items",
        "status",
        "TEXT NOT NULL DEFAULT 'approved' CHECK(status IN ('draft', 'approved', 'archived'))",
    )
    _add_column(connection, "background_items", "importance", "INTEGER NOT NULL DEFAULT 50")
    _add_column(connection, "characters", "aliases", "TEXT NOT NULL DEFAULT '[]'")
    _add_column(
        connection,
        "characters",
        "status",
        "TEXT NOT NULL DEFAULT 'approved' CHECK(status IN ('draft', 'approved', 'archived'))",
    )
    _add_column(connection, "characters", "importance", "INTEGER NOT NULL DEFAULT 50")
    connection.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS character_relationships (
          {SYNC_COLUMNS},
          projectId TEXT NOT NULL,
          fromCharacterId TEXT NOT NULL,
          toCharacterId TEXT NOT NULL,
          relationshipType TEXT NOT NULL,
          description TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'approved' CHECK(status IN ('draft', 'approved', 'archived')),
          sourceType TEXT NOT NULL DEFAULT 'manual',
          sourceId TEXT,
          FOREIGN KEY(projectId) REFERENCES projects(localId),
          FOREIGN KEY(fromCharacterId) REFERENCES characters(localId),
          FOREIGN KEY(toCharacterId) REFERENCES characters(localId)
        );
        CREATE TABLE IF NOT EXISTS story_threads (
          {SYNC_COLUMNS},
          projectId TEXT NOT NULL,
          type TEXT NOT NULL CHECK(type IN ('main', 'subplot', 'foreshadowing', 'promise')),
          title TEXT NOT NULL,
          description TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'planned' CHECK(status IN ('planned', 'active', 'resolved', 'abandoned')),
          introducedChapterId TEXT,
          resolvedChapterId TEXT,
          importance INTEGER NOT NULL DEFAULT 50 CHECK(importance BETWEEN 0 AND 100),
          FOREIGN KEY(projectId) REFERENCES projects(localId),
          FOREIGN KEY(introducedChapterId) REFERENCES chapters(localId),
          FOREIGN KEY(resolvedChapterId) REFERENCES chapters(localId)
        );
        CREATE TABLE IF NOT EXISTS timeline_events (
          {SYNC_COLUMNS},
          projectId TEXT NOT NULL,
          chapterId TEXT,
          sequence INTEGER NOT NULL DEFAULT 0,
          storyTime TEXT NOT NULL DEFAULT '',
          title TEXT NOT NULL,
          summary TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'candidate' CHECK(status IN ('candidate', 'confirmed')),
          sourceRevisionId TEXT,
          FOREIGN KEY(projectId) REFERENCES projects(localId),
          FOREIGN KEY(chapterId) REFERENCES chapters(localId),
          FOREIGN KEY(sourceRevisionId) REFERENCES chapter_revisions(localId)
        );
        CREATE TABLE IF NOT EXISTS character_states (
          {SYNC_COLUMNS},
          projectId TEXT NOT NULL,
          characterId TEXT NOT NULL,
          chapterId TEXT,
          location TEXT NOT NULL DEFAULT '',
          physicalState TEXT NOT NULL DEFAULT '',
          emotionalState TEXT NOT NULL DEFAULT '',
          knowledgeState TEXT NOT NULL DEFAULT '',
          inventoryState TEXT NOT NULL DEFAULT '',
          relationshipNotes TEXT NOT NULL DEFAULT '',
          sourceRevisionId TEXT,
          FOREIGN KEY(projectId) REFERENCES projects(localId),
          FOREIGN KEY(characterId) REFERENCES characters(localId),
          FOREIGN KEY(chapterId) REFERENCES chapters(localId),
          FOREIGN KEY(sourceRevisionId) REFERENCES chapter_revisions(localId)
        );
        CREATE INDEX IF NOT EXISTS idx_background_items_memory
          ON background_items(projectId, status, importance DESC, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_characters_memory
          ON characters(projectId, status, importance DESC, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_relationships_project
          ON character_relationships(projectId, status, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_story_threads_project
          ON story_threads(projectId, status, importance DESC, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_timeline_events_project
          ON timeline_events(projectId, status, sequence, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_character_states_project
          ON character_states(projectId, characterId, updatedAt DESC);
        """
    )


def _add_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
