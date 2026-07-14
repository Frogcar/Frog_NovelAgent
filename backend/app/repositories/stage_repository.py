import sqlite3

STAGE_COLUMNS = """
  stages.localId, stages.projectId, stages.stageNumber, stages.name, stages.summary,
  stages.coreTask, stages.expectedChapterCount, stages.transitionFrom, stages.transitionTo,
  stages.status, stages.sourceType, stages.sourceId, stages.contextSnapshotId,
  stages.generationRunId, stages.createdAt, stages.updatedAt, stages.deletedAt
"""

STAGE_STATS = """
  (SELECT COUNT(*) FROM conversations
    WHERE conversations.stageId = stages.localId AND conversations.deletedAt IS NULL) AS conversationCount,
  (SELECT COUNT(*) FROM background_items
    WHERE background_items.stageId = stages.localId AND background_items.deletedAt IS NULL
      AND background_items.status <> 'archived') AS backgroundCount,
  EXISTS(SELECT 1 FROM stage_plans
    WHERE stage_plans.stageId = stages.localId AND stage_plans.deletedAt IS NULL) AS planningReady,
  (SELECT COUNT(*) FROM chapter_plans
    JOIN stage_plans ON stage_plans.localId = chapter_plans.stagePlanId
    WHERE stage_plans.stageId = stages.localId AND chapter_plans.deletedAt IS NULL) AS plannedChapterCount,
  (SELECT COUNT(*) FROM chapters
    JOIN chapter_plans ON chapter_plans.localId = chapters.chapterPlanId
    JOIN stage_plans ON stage_plans.localId = chapter_plans.stagePlanId
    JOIN chapter_revisions ON chapter_revisions.localId = chapters.currentRevisionId
    WHERE stage_plans.stageId = stages.localId AND chapters.deletedAt IS NULL
      AND TRIM(chapter_revisions.content) <> '') AS draftedChapterCount
"""


class StageRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_active(self, project_id: str) -> list[dict[str, object]]:
        rows = self.connection.execute(
            f"""SELECT {STAGE_COLUMNS}, {STAGE_STATS}
            FROM stages
            WHERE stages.projectId = ? AND stages.deletedAt IS NULL AND stages.status <> 'archived'
            ORDER BY stages.stageNumber, stages.createdAt, stages.localId""",
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_active(self, stage_id: str, project_id: str | None = None) -> dict[str, object] | None:
        conditions = ["stages.localId = ?", "stages.deletedAt IS NULL", "stages.status <> 'archived'"]
        params: list[object] = [stage_id]
        if project_id:
            conditions.append("stages.projectId = ?")
            params.append(project_id)
        row = self.connection.execute(
            f"SELECT {STAGE_COLUMNS}, {STAGE_STATS} FROM stages WHERE {' AND '.join(conditions)}",
            tuple(params),
        ).fetchone()
        return dict(row) if row else None

    def next_number(self, project_id: str) -> int:
        row = self.connection.execute(
            "SELECT COALESCE(MAX(stageNumber), 0) + 1 FROM stages "
            "WHERE projectId = ? AND deletedAt IS NULL AND status <> 'archived'",
            (project_id,),
        ).fetchone()
        return int(row[0])

    def insert(self, project_id: str, values: dict[str, object], stage_id: str, now: str) -> None:
        self.connection.execute(
            """INSERT INTO stages(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, stageNumber, name, summary, coreTask, expectedChapterCount,
              transitionFrom, transitionTo, status, sourceType, sourceId, contextSnapshotId, generationRunId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                stage_id,
                now,
                now,
                project_id,
                values["stageNumber"],
                values["name"],
                values["summary"],
                values["coreTask"],
                values["expectedChapterCount"],
                values["transitionFrom"],
                values["transitionTo"],
                values["status"],
                values.get("sourceType", "manual"),
                values.get("sourceId"),
                values.get("contextSnapshotId"),
                values.get("generationRunId"),
            ),
        )

    def update(self, stage_id: str, changes: dict[str, object], now: str) -> bool:
        assignments = [f"{field} = ?" for field in changes]
        cursor = self.connection.execute(
            f"UPDATE stages SET {', '.join(assignments)}, updatedAt = ?, version = version + 1, "
            "syncStatus = 'dirty' WHERE localId = ? AND deletedAt IS NULL",
            (*changes.values(), now, stage_id),
        )
        return cursor.rowcount == 1

    def archive(self, stage_id: str, now: str) -> bool:
        cursor = self.connection.execute(
            """UPDATE stages SET status = 'archived', deletedAt = ?, updatedAt = ?,
              version = version + 1, syncStatus = 'dirty'
            WHERE localId = ? AND deletedAt IS NULL""",
            (now, now, stage_id),
        )
        return cursor.rowcount == 1
