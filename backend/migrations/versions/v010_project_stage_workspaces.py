import sqlite3

from backend.migrations.versions.v001_baseline import SYNC_COLUMNS
from backend.migrations.versions.v005_long_term_memory import apply as ensure_long_term_memory_schema

VERSION = 10
NAME = "project_stage_workspaces"


def apply(connection: sqlite3.Connection) -> None:
    # Some early development databases recorded v5 while missing its optional
    # timeline/state tables. Re-applying the idempotent v5 DDL repairs those
    # databases before v10 clears legacy writing data.
    ensure_long_term_memory_schema(connection)
    _remove_legacy_stage_writing_data(connection)
    connection.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS stages (
          {SYNC_COLUMNS},
          projectId TEXT NOT NULL,
          stageNumber INTEGER NOT NULL CHECK(stageNumber > 0),
          name TEXT NOT NULL,
          summary TEXT NOT NULL DEFAULT '',
          coreTask TEXT NOT NULL DEFAULT '',
          expectedChapterCount INTEGER NOT NULL DEFAULT 0 CHECK(expectedChapterCount >= 0),
          transitionFrom TEXT NOT NULL DEFAULT '',
          transitionTo TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'draft'
            CHECK(status IN ('draft', 'active', 'completed', 'archived')),
          sourceType TEXT NOT NULL DEFAULT 'manual',
          sourceId TEXT,
          contextSnapshotId TEXT,
          generationRunId TEXT,
          FOREIGN KEY(projectId) REFERENCES projects(localId),
          FOREIGN KEY(contextSnapshotId) REFERENCES context_snapshots(localId),
          FOREIGN KEY(generationRunId) REFERENCES generation_runs(localId)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS uq_stages_project_number_active
          ON stages(projectId, stageNumber) WHERE deletedAt IS NULL AND status <> 'archived';
        CREATE INDEX IF NOT EXISTS idx_stages_project_status
          ON stages(projectId, status, stageNumber, updatedAt DESC);

        CREATE TABLE IF NOT EXISTS project_skill_links (
          projectId TEXT NOT NULL,
          skillId TEXT NOT NULL,
          createdAt TEXT NOT NULL,
          PRIMARY KEY(projectId, skillId),
          FOREIGN KEY(projectId) REFERENCES projects(localId) ON DELETE CASCADE,
          FOREIGN KEY(skillId) REFERENCES skills(localId)
        );
        CREATE INDEX IF NOT EXISTS idx_project_skill_links_skill
          ON project_skill_links(skillId, projectId);
        """
    )
    _add_column(connection, "conversations", "stageId", "TEXT REFERENCES stages(localId)")
    _add_column(connection, "background_items", "stageId", "TEXT REFERENCES stages(localId)")
    _add_column(connection, "extracted_items", "stageId", "TEXT REFERENCES stages(localId)")
    _add_column(connection, "stage_plans", "stageId", "TEXT REFERENCES stages(localId)")
    _add_column(connection, "stage_plans", "startState", "TEXT NOT NULL DEFAULT ''")
    _add_column(connection, "stage_plans", "endState", "TEXT NOT NULL DEFAULT ''")
    _add_column(connection, "stage_plans", "coreConflict", "TEXT NOT NULL DEFAULT ''")
    _add_column(connection, "stage_plans", "foreshadowingPlan", "TEXT NOT NULL DEFAULT ''")
    _add_column(connection, "stage_plans", "styleGuide", "TEXT NOT NULL DEFAULT ''")
    _add_column(connection, "stage_plans", "notes", "TEXT NOT NULL DEFAULT ''")
    _add_column(connection, "stage_plans", "userInstruction", "TEXT NOT NULL DEFAULT ''")
    _add_column(connection, "generation_jobs", "stageId", "TEXT REFERENCES stages(localId)")
    _add_column(connection, "context_snapshots", "stageId", "TEXT REFERENCES stages(localId)")
    connection.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_conversations_stage
          ON conversations(stageId, deletedAt, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_background_items_stage
          ON background_items(stageId, status, category, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_extracted_items_stage
          ON extracted_items(stageId, status, createdAt DESC);
        CREATE UNIQUE INDEX IF NOT EXISTS uq_stage_plans_stage_active
          ON stage_plans(stageId) WHERE stageId IS NOT NULL AND deletedAt IS NULL;
        CREATE INDEX IF NOT EXISTS idx_generation_jobs_stage
          ON generation_jobs(stageId, status, updatedAt DESC);
        CREATE INDEX IF NOT EXISTS idx_context_snapshots_stage
          ON context_snapshots(stageId, createdAt DESC);
        """
    )


def _remove_legacy_stage_writing_data(connection: sqlite3.Connection) -> None:
    connection.execute("DELETE FROM background_item_chapter_links")
    connection.execute("DELETE FROM chapter_batch_items")
    connection.execute("DELETE FROM chapter_batch_jobs")
    connection.execute("DELETE FROM chapter_memory_candidates")
    connection.execute("DELETE FROM timeline_events WHERE chapterId IS NOT NULL OR sourceRevisionId IS NOT NULL")
    connection.execute("DELETE FROM character_states WHERE chapterId IS NOT NULL OR sourceRevisionId IS NOT NULL")
    connection.execute("UPDATE story_threads SET introducedChapterId = NULL, resolvedChapterId = NULL")
    connection.execute("UPDATE chapters SET currentRevisionId = NULL, approvedRevisionId = NULL")
    connection.execute("DELETE FROM chapter_revisions")
    connection.execute("DELETE FROM chapters")
    connection.execute("DELETE FROM chapter_drafts")
    connection.execute(
        """DELETE FROM generation_run_skill_links
        WHERE runId IN (
          SELECT generation_runs.localId FROM generation_runs
          JOIN generation_jobs ON generation_jobs.localId = generation_runs.jobId
          WHERE generation_jobs.chapterId IS NOT NULL
             OR generation_jobs.taskType IN ('stage_plan_generation', 'chapter_plan_generation', 'chapter_draft')
        )"""
    )
    connection.execute(
        """DELETE FROM generation_runs
        WHERE jobId IN (
          SELECT localId FROM generation_jobs
          WHERE chapterId IS NOT NULL
             OR taskType IN ('stage_plan_generation', 'chapter_plan_generation', 'chapter_draft')
        )"""
    )
    connection.execute(
        """DELETE FROM generation_jobs
        WHERE chapterId IS NOT NULL
           OR taskType IN ('stage_plan_generation', 'chapter_plan_generation', 'chapter_draft')"""
    )
    connection.execute("DELETE FROM chapter_plans")
    connection.execute("DELETE FROM stage_plans")
    connection.execute(
        "DELETE FROM context_snapshots WHERE taskType IN "
        "('stage_plan_generation', 'chapter_plan_generation', 'chapter_draft')"
    )


def _add_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
