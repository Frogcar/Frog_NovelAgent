import json
import sqlite3


class ChapterBatchRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def insert_batch(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """INSERT INTO chapter_batch_jobs(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, status, instruction, selectedSkillIds, currentItemId, currentChildJobId,
              cancelRequested, completedCount, skippedCount, totalCount, errorSummary, startedAt, finishedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, 'queued', ?, ?, NULL, NULL,
              0, 0, ?, ?, NULL, NULL, NULL)""",
            values,
        )

    def insert_item(self, values: tuple[object, ...], status: str) -> None:
        self.connection.execute(
            """INSERT INTO chapter_batch_items(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              batchId, chapterId, position, status, generationJobId, revisionId, errorSummary,
              startedAt, finishedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, NULL, NULL, NULL, NULL, NULL)""",
            (*values, status),
        )

    def get(self, batch_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM chapter_batch_jobs WHERE localId = ? AND deletedAt IS NULL", (batch_id,)
        ).fetchone()
        return _batch_dict(row) if row else None

    def list_for_project(self, project_id: str, limit: int = 20) -> list[dict[str, object]]:
        rows = self.connection.execute(
            "SELECT * FROM chapter_batch_jobs WHERE projectId = ? AND deletedAt IS NULL "
            "ORDER BY createdAt DESC LIMIT ?",
            (project_id, limit),
        ).fetchall()
        return [_batch_dict(row) for row in rows]

    def list_items(self, batch_id: str) -> list[dict[str, object]]:
        rows = self.connection.execute(
            """SELECT items.*, chapters.chapterNumber, chapters.title AS chapterTitle
            FROM chapter_batch_items AS items JOIN chapters ON chapters.localId = items.chapterId
            WHERE items.batchId = ? AND items.deletedAt IS NULL ORDER BY items.position""",
            (batch_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def next_pending(self, batch_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM chapter_batch_items WHERE batchId = ? AND status = 'pending' ORDER BY position LIMIT 1",
            (batch_id,),
        ).fetchone()
        return dict(row) if row else None

    def set_batch_running(self, batch_id: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET status = 'running', startedAt = COALESCE(startedAt, ?), "
            "errorSummary = NULL, updatedAt = ?, version = version + 1 WHERE localId = ?",
            (now, now, batch_id),
        )

    def set_item_running(self, batch_id: str, item_id: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_batch_items SET status = 'running', startedAt = ?, updatedAt = ?, "
            "version = version + 1 WHERE localId = ?",
            (now, now, item_id),
        )
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET currentItemId = ?, currentChildJobId = NULL, updatedAt = ? "
            "WHERE localId = ?",
            (item_id, now, batch_id),
        )

    def set_child_job(self, batch_id: str, item_id: str, job_id: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_batch_items SET generationJobId = ?, updatedAt = ? WHERE localId = ?",
            (job_id, now, item_id),
        )
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET currentChildJobId = ?, updatedAt = ? WHERE localId = ?",
            (job_id, now, batch_id),
        )

    def complete_item(self, batch_id: str, item_id: str, revision_id: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_batch_items SET status = 'completed', revisionId = ?, finishedAt = ?, "
            "updatedAt = ?, version = version + 1 WHERE localId = ?",
            (revision_id, now, now, item_id),
        )
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET completedCount = completedCount + 1, currentItemId = NULL, "
            "currentChildJobId = NULL, updatedAt = ?, version = version + 1 WHERE localId = ?",
            (now, batch_id),
        )

    def pause_failed(self, batch_id: str, item_id: str, error: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_batch_items SET status = 'failed', errorSummary = ?, finishedAt = ?, "
            "updatedAt = ?, version = version + 1 WHERE localId = ?",
            (error, now, now, item_id),
        )
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET status = 'paused', errorSummary = ?, currentChildJobId = NULL, "
            "updatedAt = ?, version = version + 1 WHERE localId = ?",
            (error, now, batch_id),
        )

    def prepare_retry(self, batch_id: str, now: str) -> bool:
        failed = self.connection.execute(
            "SELECT localId FROM chapter_batch_items WHERE batchId = ? AND status = 'failed' LIMIT 1",
            (batch_id,),
        ).fetchone()
        if failed is None:
            return False
        self.connection.execute(
            "UPDATE chapter_batch_items SET status = 'pending', generationJobId = NULL, errorSummary = NULL, "
            "startedAt = NULL, finishedAt = NULL, updatedAt = ? WHERE localId = ?",
            (now, failed["localId"]),
        )
        return self._reset_batch(batch_id, now)

    def prepare_skip(self, batch_id: str, now: str) -> bool:
        failed = self.connection.execute(
            "SELECT localId FROM chapter_batch_items WHERE batchId = ? AND status = 'failed' LIMIT 1",
            (batch_id,),
        ).fetchone()
        if failed is None:
            return False
        self.connection.execute(
            "UPDATE chapter_batch_items SET status = 'skipped', finishedAt = ?, updatedAt = ?, "
            "version = version + 1 WHERE localId = ?",
            (now, now, failed["localId"]),
        )
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET skippedCount = skippedCount + 1 WHERE localId = ?", (batch_id,)
        )
        return self._reset_batch(batch_id, now)

    def request_cancel(self, batch_id: str, now: str) -> str | None:
        row = self.get(batch_id)
        if row is None or row["status"] not in {"queued", "running", "paused"}:
            return None
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET cancelRequested = 1, updatedAt = ?, version = version + 1 WHERE localId = ?",
            (now, batch_id),
        )
        return str(row.get("currentChildJobId") or "")

    def is_cancel_requested(self, batch_id: str) -> bool:
        row = self.connection.execute(
            "SELECT cancelRequested FROM chapter_batch_jobs WHERE localId = ?", (batch_id,)
        ).fetchone()
        return bool(row and row[0])

    def cancel_remaining(self, batch_id: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_batch_items SET status = 'cancelled', finishedAt = ?, updatedAt = ?, "
            "version = version + 1 WHERE batchId = ? AND status IN ('pending', 'running')",
            (now, now, batch_id),
        )
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET status = 'cancelled', currentItemId = NULL, currentChildJobId = NULL, "
            "finishedAt = ?, updatedAt = ?, version = version + 1 WHERE localId = ?",
            (now, now, batch_id),
        )

    def finish_completed(self, batch_id: str, now: str) -> None:
        self.connection.execute(
            "UPDATE chapter_batch_jobs SET status = 'completed', currentItemId = NULL, "
            "currentChildJobId = NULL, finishedAt = ?, updatedAt = ?, version = version + 1 WHERE localId = ?",
            (now, now, batch_id),
        )

    def _reset_batch(self, batch_id: str, now: str) -> bool:
        cursor = self.connection.execute(
            "UPDATE chapter_batch_jobs SET status = 'queued', currentItemId = NULL, currentChildJobId = NULL, "
            "errorSummary = NULL, cancelRequested = 0, updatedAt = ?, version = version + 1 "
            "WHERE localId = ? AND status = 'paused'",
            (now, batch_id),
        )
        return cursor.rowcount == 1


def _batch_dict(row: sqlite3.Row) -> dict[str, object]:
    value = dict(row)
    value["selectedSkillIds"] = json.loads(str(value.get("selectedSkillIds") or "[]"))
    value["cancelRequested"] = bool(value.get("cancelRequested"))
    return value
