import json
import sqlite3


class WritingRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_chapters(self, project_id: str, stage_id: str | None = None) -> list[dict[str, object]]:
        stage_filter = "AND stage_plans.stageId = ?" if stage_id else ""
        params: tuple[object, ...] = (project_id, stage_id) if stage_id else (project_id,)
        rows = self.connection.execute(
            """SELECT chapters.*, chapter_revisions.content, chapter_revisions.summary,
              chapter_revisions.revisionNumber, chapter_revisions.origin,
              chapter_revisions.generationRunId, chapter_revisions.parentRevisionId,
              chapter_revisions.wordCount, chapter_revisions.createdAt AS revisionCreatedAt,
              chapter_revisions.updatedAt AS revisionUpdatedAt
            FROM chapters
            JOIN chapter_plans ON chapter_plans.localId = chapters.chapterPlanId
            JOIN stage_plans ON stage_plans.localId = chapter_plans.stagePlanId
            LEFT JOIN chapter_revisions
              ON chapter_revisions.localId = chapters.currentRevisionId
            WHERE chapters.projectId = ? AND chapters.deletedAt IS NULL """
            + stage_filter
            + " ORDER BY chapters.chapterNumber, chapters.localId",
            params,
        ).fetchall()
        return [dict(row) for row in rows]

    def get_chapter(self, chapter_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM chapters WHERE localId = ? AND deletedAt IS NULL", (chapter_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_revision(self, revision_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM chapter_revisions WHERE localId = ? AND deletedAt IS NULL", (revision_id,)
        ).fetchone()
        return dict(row) if row else None

    def list_revisions(self, chapter_id: str) -> list[dict[str, object]]:
        rows = self.connection.execute(
            "SELECT * FROM chapter_revisions WHERE chapterId = ? AND deletedAt IS NULL ORDER BY revisionNumber DESC",
            (chapter_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def ensure_from_plans(self, project_id: str, now: str, stage_id: str | None = None) -> None:
        stage_filter = "AND stage_plans.stageId = ?" if stage_id else ""
        params: tuple[object, ...] = (project_id, stage_id) if stage_id else (project_id,)
        plans = self.connection.execute(
            """SELECT chapter_plans.* FROM chapter_plans
            JOIN stage_plans ON stage_plans.localId = chapter_plans.stagePlanId
            WHERE chapter_plans.projectId = ? AND chapter_plans.status IN ('approved', 'writing', 'completed')
              AND chapter_plans.deletedAt IS NULL """
            + stage_filter
            + " ORDER BY chapter_plans.chapterNumber",
            params,
        ).fetchall()
        for plan in plans:
            chapter_id = f"chapter:{plan['localId']}"
            self.connection.execute(
                """INSERT OR IGNORE INTO chapters(
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
                  projectId, chapterPlanId, chapterNumber, title, status, currentRevisionId, approvedRevisionId
                ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, 'planned', NULL, NULL)""",
                (chapter_id, now, now, project_id, plan["localId"], plan["chapterNumber"], plan["title"]),
            )

    def next_revision_number(self, chapter_id: str) -> int:
        row = self.connection.execute(
            "SELECT COALESCE(MAX(revisionNumber), 0) + 1 FROM chapter_revisions WHERE chapterId = ?",
            (chapter_id,),
        ).fetchone()
        return int(row[0])

    def insert_revision(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """INSERT INTO chapter_revisions(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              chapterId, revisionNumber, content, summary, origin, generationRunId,
              parentRevisionId, wordCount
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?)""",
            values,
        )

    def update_revision(self, revision_id: str, content: str, summary: str, word_count: int, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_revisions SET content = ?, summary = ?, wordCount = ?, updatedAt = ?, "
            "version = version + 1, syncStatus = 'dirty' WHERE localId = ?",
            (content, summary, word_count, now, revision_id),
        )

    def set_current(self, chapter_id: str, revision_id: str, status: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapters SET currentRevisionId = ?, status = ?, updatedAt = ?, version = version + 1, "
            "syncStatus = 'dirty' WHERE localId = ?",
            (revision_id, status, now, chapter_id),
        )

    def get_plan(self, plan_id: str | None) -> dict[str, object] | None:
        if not plan_id:
            return None
        row = self.connection.execute("SELECT * FROM chapter_plans WHERE localId = ?", (plan_id,)).fetchone()
        return dict(row) if row else None

    def insert_candidate(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """INSERT INTO chapter_memory_candidates(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, chapterId, sourceRevisionId, kind, title, content, structuredPayload,
              status, acceptedTargetId, reviewedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, 'pending', NULL, NULL)""",
            values,
        )

    def list_candidates(self, chapter_id: str) -> list[dict[str, object]]:
        rows = self.connection.execute(
            "SELECT * FROM chapter_memory_candidates WHERE chapterId = ? AND deletedAt IS NULL ORDER BY createdAt",
            (chapter_id,),
        ).fetchall()
        return [{**dict(row), "structuredPayload": json.loads(row["structuredPayload"])} for row in rows]

    def review_candidate(self, candidate_id: str, status: str, target_id: str | None, now: str) -> bool:
        cursor = self.connection.execute(
            "UPDATE chapter_memory_candidates SET status = ?, acceptedTargetId = ?, reviewedAt = ?, "
            "updatedAt = ?, version = version + 1 WHERE localId = ? AND status = 'pending'",
            (status, target_id, now, now, candidate_id),
        )
        return cursor.rowcount == 1
