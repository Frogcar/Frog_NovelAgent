import sqlite3

VERSION = 7
NAME = "stage_and_chapter_planning_workflow"


def apply(connection: sqlite3.Connection) -> None:
    stage_columns = {
        "stageNumber": "INTEGER NOT NULL DEFAULT 0",
        "startChapterNumber": "INTEGER NOT NULL DEFAULT 0",
        "endChapterNumber": "INTEGER NOT NULL DEFAULT 0",
        "sourceType": "TEXT NOT NULL DEFAULT 'manual'",
        "sourceId": "TEXT",
        "contextSnapshotId": "TEXT",
        "generationRunId": "TEXT",
    }
    chapter_columns = {
        "foreshadowingPlan": "TEXT NOT NULL DEFAULT ''",
        "sourceType": "TEXT NOT NULL DEFAULT 'manual'",
        "sourceId": "TEXT",
        "contextSnapshotId": "TEXT",
        "generationRunId": "TEXT",
    }
    _add_columns(connection, "stage_plans", stage_columns)
    _add_columns(connection, "chapter_plans", chapter_columns)
    connection.execute(
        """WITH ranked AS (
          SELECT localId, ROW_NUMBER() OVER (
            PARTITION BY projectId ORDER BY createdAt, localId
          ) AS assignedNumber
          FROM stage_plans WHERE deletedAt IS NULL AND stageNumber = 0
        )
        UPDATE stage_plans
        SET stageNumber = (SELECT assignedNumber FROM ranked WHERE ranked.localId = stage_plans.localId)
        WHERE localId IN (SELECT localId FROM ranked)"""
    )
    connection.execute(
        """UPDATE stage_plans
        SET startChapterNumber = COALESCE(
              (SELECT MIN(chapterNumber) FROM chapter_plans
               WHERE chapter_plans.stagePlanId = stage_plans.localId AND chapter_plans.deletedAt IS NULL),
              1
            ),
            endChapterNumber = COALESCE(
              (SELECT MAX(chapterNumber) FROM chapter_plans
               WHERE chapter_plans.stagePlanId = stage_plans.localId AND chapter_plans.deletedAt IS NULL),
              CASE WHEN chapterCount > 0 THEN chapterCount ELSE 1 END
            )
        WHERE deletedAt IS NULL AND startChapterNumber = 0"""
    )
    chapter_existing = {row[1] for row in connection.execute("PRAGMA table_info(chapter_plans)")}
    if "foreshadowing" in chapter_existing:
        connection.execute(
            "UPDATE chapter_plans SET foreshadowingPlan = foreshadowing "
            "WHERE foreshadowingPlan = '' AND COALESCE(foreshadowing, '') <> ''"
        )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_chapter_plans_project_number_active "
        "ON chapter_plans(projectId, chapterNumber) WHERE deletedAt IS NULL"
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_stage_plans_project_number_active "
        "ON stage_plans(projectId, stageNumber) WHERE deletedAt IS NULL AND stageNumber > 0"
    )


def _add_columns(connection: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    for column, definition in columns.items():
        if column not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
