import sqlite3

from backend.app.schemas.project import ProjectArchiveFilter, ProjectSortBy, SortOrder

PROJECT_COLUMNS = """
  localId, cloudId, userId, title, genre, tags, narrativePerspective, pace,
  targetLength, summary, defaultModelConfigId, currentStage, syncStatus,
  version, createdAt, updatedAt, deletedAt
"""

PROJECT_STATS_COLUMNS = """
  (SELECT COUNT(*) FROM background_items
    WHERE projectId = projects.localId AND stageId IS NULL AND deletedAt IS NULL)
    AS backgroundItemCount,
  (SELECT COUNT(*) FROM characters WHERE projectId = projects.localId AND deletedAt IS NULL)
    AS characterCount,
  (SELECT COUNT(*) FROM background_items
    WHERE projectId = projects.localId AND stageId IS NULL AND deletedAt IS NULL AND category = 'worldview')
    AS worldBuildingItemCount,
  (SELECT COUNT(*) FROM background_items
    WHERE projectId = projects.localId AND stageId IS NULL AND deletedAt IS NULL AND category = 'foreshadowing')
    AS foreshadowingCount,
  (SELECT COUNT(*) FROM chapter_plans WHERE projectId = projects.localId AND deletedAt IS NULL)
    AS plannedChapterCount,
  (SELECT COUNT(*) FROM chapter_drafts WHERE projectId = projects.localId AND deletedAt IS NULL)
    AS draftedChapterCount,
  (SELECT COUNT(*) FROM chapters
    WHERE projectId = projects.localId AND deletedAt IS NULL AND status = 'approved')
    AS completedChapterCount,
  (SELECT COUNT(*) FROM stages
    WHERE projectId = projects.localId AND deletedAt IS NULL AND status <> 'archived')
    AS stageCount
"""

PROJECT_PROGRESS_COLUMNS = """
  EXISTS(
    SELECT 1 FROM model_configs
    WHERE model_configs.localId = projects.defaultModelConfigId
      AND model_configs.deletedAt IS NULL
  ) AS modelConfigured,
  EXISTS(
    SELECT 1 FROM model_configs
    WHERE model_configs.localId = projects.defaultModelConfigId
      AND model_configs.deletedAt IS NULL
      AND model_configs.lastTestStatus = 'success'
  ) AS modelReady,
  EXISTS(
    SELECT 1 FROM messages
    WHERE messages.projectId = projects.localId
      AND messages.deletedAt IS NULL
      AND messages.role = 'user'
  ) AS conversationStarted,
  (
    EXISTS(
      SELECT 1 FROM project_plans
      WHERE project_plans.projectId = projects.localId
        AND project_plans.deletedAt IS NULL
    )
    OR EXISTS(
      SELECT 1 FROM background_items
      WHERE background_items.projectId = projects.localId
        AND background_items.deletedAt IS NULL
        AND background_items.confirmed = 1
    )
  ) AS projectPlanEstablished,
  EXISTS(
    SELECT 1 FROM stages
    WHERE stages.projectId = projects.localId
      AND stages.deletedAt IS NULL AND stages.status <> 'archived'
  ) AS stageCreated,
  EXISTS(
    SELECT 1 FROM stage_plans
    WHERE stage_plans.projectId = projects.localId
      AND stage_plans.stageId IS NOT NULL AND stage_plans.deletedAt IS NULL
  ) AS stagePlanningReady,
  EXISTS(
    SELECT 1 FROM chapter_plans
    WHERE chapter_plans.projectId = projects.localId
      AND chapter_plans.deletedAt IS NULL
  ) AS chapterPlanned,
  (
    EXISTS(
      SELECT 1 FROM chapter_revisions
      JOIN chapters ON chapters.localId = chapter_revisions.chapterId
      WHERE chapters.projectId = projects.localId
        AND chapters.deletedAt IS NULL
        AND TRIM(chapter_revisions.content) <> ''
    )
    OR EXISTS(
      SELECT 1 FROM chapter_drafts
      WHERE chapter_drafts.projectId = projects.localId
        AND chapter_drafts.deletedAt IS NULL
        AND TRIM(chapter_drafts.content) <> ''
    )
  ) AS draftGenerated,
  EXISTS(
    SELECT 1 FROM chapters
    WHERE chapters.projectId = projects.localId
      AND chapters.deletedAt IS NULL
      AND chapters.status = 'approved'
  ) AS chapterApproved
"""

SORT_COLUMNS = {
    ProjectSortBy.UPDATED_AT: "projects.updatedAt",
    ProjectSortBy.CREATED_AT: "projects.createdAt",
    ProjectSortBy.TITLE: "projects.title COLLATE NOCASE",
}


class ProjectRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list(
        self,
        query: str | None,
        archive_filter: ProjectArchiveFilter,
        sort_by: ProjectSortBy,
        sort_order: SortOrder,
    ) -> list[dict[str, object]]:
        conditions: list[str] = []
        params: list[object] = []
        if archive_filter == ProjectArchiveFilter.ACTIVE:
            conditions.append("projects.deletedAt IS NULL")
        elif archive_filter == ProjectArchiveFilter.ARCHIVED:
            conditions.append("projects.deletedAt IS NOT NULL")

        normalized_query = (query or "").strip()
        if normalized_query:
            escaped = normalized_query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            conditions.append(
                "(projects.title LIKE ? ESCAPE '\\' OR projects.genre LIKE ? ESCAPE '\\' "
                "OR projects.summary LIKE ? ESCAPE '\\')"
            )
            params.extend([f"%{escaped}%"] * 3)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        direction = "ASC" if sort_order == SortOrder.ASC else "DESC"
        rows = self.connection.execute(
            f"""
            SELECT {PROJECT_COLUMNS}, {PROJECT_STATS_COLUMNS}, {PROJECT_PROGRESS_COLUMNS}
            FROM projects
            {where_clause}
            ORDER BY {SORT_COLUMNS[sort_by]} {direction}, projects.localId ASC
            """,
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_active(self, local_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            f"""
            SELECT {PROJECT_COLUMNS}, {PROJECT_STATS_COLUMNS}, {PROJECT_PROGRESS_COLUMNS}
            FROM projects
            WHERE projects.localId = ? AND projects.deletedAt IS NULL
            """,
            (local_id,),
        ).fetchone()
        return dict(row) if row else None

    def active_model_exists(self, local_id: str) -> bool:
        return (
            self.connection.execute(
                "SELECT 1 FROM model_configs WHERE localId = ? AND deletedAt IS NULL",
                (local_id,),
            ).fetchone()
            is not None
        )

    def insert(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """
            INSERT INTO projects (
              localId, cloudId, userId, title, genre, tags, narrativePerspective,
              pace, targetLength, summary, defaultModelConfigId, currentStage,
              syncStatus, version, createdAt, updatedAt, deletedAt
            ) VALUES (?, NULL, NULL, ?, ?, ?, ?, ?, ?, ?, ?, 'project_created', 'local_only', 1, ?, ?, NULL)
            """,
            values,
        )

    def update(self, local_id: str, changes: dict[str, object], updated_at: str) -> None:
        assignments = [f"{key} = ?" for key in changes]
        values = list(changes.values())
        assignments.extend(["updatedAt = ?", "version = version + 1", "syncStatus = 'dirty'"])
        values.extend([updated_at, local_id])
        self.connection.execute(
            f"UPDATE projects SET {', '.join(assignments)} WHERE localId = ? AND deletedAt IS NULL",
            tuple(values),
        )

    def archive(self, local_id: str, archived_at: str) -> None:
        self.connection.execute(
            """
            UPDATE projects SET deletedAt = ?, updatedAt = ?, version = version + 1, syncStatus = 'dirty'
            WHERE localId = ? AND deletedAt IS NULL
            """,
            (archived_at, archived_at, local_id),
        )

    def restore(self, local_id: str, restored_at: str) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE projects SET deletedAt = NULL, updatedAt = ?, version = version + 1, syncStatus = 'dirty'
            WHERE localId = ? AND deletedAt IS NOT NULL
            """,
            (restored_at, local_id),
        )
        return cursor.rowcount == 1
