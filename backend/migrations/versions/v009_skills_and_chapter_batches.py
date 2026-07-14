import sqlite3

from backend.migrations.versions.v001_baseline import SYNC_COLUMNS

VERSION = 9
NAME = "safe_skills_and_chapter_batches"


def apply(connection: sqlite3.Connection) -> None:
    _add_skill_columns(connection)
    connection.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS generation_run_skill_links (
          runId TEXT NOT NULL,
          skillId TEXT NOT NULL,
          contentHash TEXT NOT NULL,
          estimatedTokens INTEGER NOT NULL DEFAULT 0 CHECK(estimatedTokens >= 0),
          createdAt TEXT NOT NULL,
          PRIMARY KEY(runId, skillId),
          FOREIGN KEY(runId) REFERENCES generation_runs(localId) ON DELETE CASCADE,
          FOREIGN KEY(skillId) REFERENCES skills(localId)
        );
        CREATE TABLE IF NOT EXISTS chapter_batch_jobs (
          {SYNC_COLUMNS},
          projectId TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'queued'
            CHECK(status IN ('queued', 'running', 'paused', 'completed', 'cancelled')),
          instruction TEXT NOT NULL DEFAULT '',
          selectedSkillIds TEXT NOT NULL DEFAULT '[]',
          currentItemId TEXT,
          currentChildJobId TEXT,
          cancelRequested INTEGER NOT NULL DEFAULT 0 CHECK(cancelRequested IN (0, 1)),
          completedCount INTEGER NOT NULL DEFAULT 0 CHECK(completedCount >= 0),
          skippedCount INTEGER NOT NULL DEFAULT 0 CHECK(skippedCount >= 0),
          totalCount INTEGER NOT NULL CHECK(totalCount > 0),
          errorSummary TEXT,
          startedAt TEXT,
          finishedAt TEXT,
          FOREIGN KEY(projectId) REFERENCES projects(localId),
          FOREIGN KEY(currentChildJobId) REFERENCES generation_jobs(localId)
        );
        CREATE TABLE IF NOT EXISTS chapter_batch_items (
          {SYNC_COLUMNS},
          batchId TEXT NOT NULL,
          chapterId TEXT NOT NULL,
          position INTEGER NOT NULL CHECK(position >= 0),
          status TEXT NOT NULL DEFAULT 'pending'
            CHECK(status IN ('pending', 'running', 'completed', 'failed', 'skipped', 'cancelled')),
          generationJobId TEXT,
          revisionId TEXT,
          errorSummary TEXT,
          startedAt TEXT,
          finishedAt TEXT,
          FOREIGN KEY(batchId) REFERENCES chapter_batch_jobs(localId) ON DELETE CASCADE,
          FOREIGN KEY(chapterId) REFERENCES chapters(localId),
          FOREIGN KEY(generationJobId) REFERENCES generation_jobs(localId),
          FOREIGN KEY(revisionId) REFERENCES chapter_revisions(localId),
          UNIQUE(batchId, chapterId),
          UNIQUE(batchId, position)
        );
        CREATE INDEX IF NOT EXISTS idx_skills_enabled ON skills(enabled, category, name);
        CREATE INDEX IF NOT EXISTS idx_run_skill_links_skill ON generation_run_skill_links(skillId, createdAt);
        CREATE INDEX IF NOT EXISTS idx_chapter_batches_project
          ON chapter_batch_jobs(projectId, status, createdAt DESC);
        CREATE INDEX IF NOT EXISTS idx_chapter_batch_items
          ON chapter_batch_items(batchId, position, status);
        """
    )


def _add_skill_columns(connection: sqlite3.Connection) -> None:
    columns = {
        "description": "TEXT NOT NULL DEFAULT ''",
        "contentHash": "TEXT NOT NULL DEFAULT ''",
        "sizeBytes": "INTEGER NOT NULL DEFAULT 0 CHECK(sizeBytes >= 0)",
        "sourceType": "TEXT NOT NULL DEFAULT 'markdown_import'",
        "securityWarnings": "TEXT NOT NULL DEFAULT '[]'",
        "importedAt": "TEXT",
    }
    existing = {row[1] for row in connection.execute("PRAGMA table_info(skills)")}
    for name, definition in columns.items():
        if name not in existing:
            connection.execute(f"ALTER TABLE skills ADD COLUMN {name} {definition}")
