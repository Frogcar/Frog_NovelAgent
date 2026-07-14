import sqlite3

ACTIVE_STATUSES = (
    "queued",
    "preparing_context",
    "requesting_model",
    "streaming",
    "validating",
    "saving",
)

JOB_COLUMNS = """
  generation_jobs.localId, generation_jobs.projectId,
  generation_jobs.chapterId, generation_jobs.inputSummary,
  generation_jobs.conversationId, generation_jobs.sourceMessageId,
  generation_jobs.taskType, generation_jobs.status,
  generation_jobs.cancelRequested, generation_jobs.createdAt,
  generation_jobs.updatedAt,
  latest.localId AS latestRunId, latest.providerType, latest.model,
  latest.inputTokens, latest.outputTokens, latest.errorCode,
  latest.errorSummary, latest.startedAt, latest.finishedAt
"""

LATEST_RUN_JOIN = """
  LEFT JOIN generation_runs AS latest ON latest.localId = (
    SELECT run.localId FROM generation_runs AS run
    WHERE run.jobId = generation_jobs.localId
    ORDER BY run.createdAt DESC, run.localId DESC LIMIT 1
  )
"""


class GenerationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def insert_job(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """
            INSERT INTO generation_jobs (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
              deletedAt, projectId, chapterId, taskType, status, inputSummary,
              idempotencyKey, cancelRequested, conversationId, sourceMessageId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, NULL,
              'conversation_reply', 'queued', ?, NULL, 0, ?, ?)
            """,
            values,
        )

    def insert_chapter_job(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """INSERT INTO generation_jobs(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, chapterId, taskType, status, inputSummary, idempotencyKey,
              cancelRequested, conversationId, sourceMessageId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, 'chapter_draft',
              'queued', ?, NULL, 0, NULL, NULL)""",
            values,
        )

    def get(self, job_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            f"""
            SELECT {JOB_COLUMNS}
            FROM generation_jobs
            {LATEST_RUN_JOIN}
            WHERE generation_jobs.localId = ? AND generation_jobs.deletedAt IS NULL
            """,
            (job_id,),
        ).fetchone()
        return dict(row) if row else None

    def list_for_conversation(self, conversation_id: str, limit: int) -> list[dict[str, object]]:
        rows = self.connection.execute(
            f"""
            SELECT {JOB_COLUMNS}
            FROM generation_jobs
            {LATEST_RUN_JOIN}
            WHERE generation_jobs.conversationId = ? AND generation_jobs.deletedAt IS NULL
            ORDER BY generation_jobs.createdAt DESC, generation_jobs.localId DESC
            LIMIT ?
            """,
            (conversation_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    def set_status(self, job_id: str, status: str, updated_at: str) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE generation_jobs
            SET status = ?, updatedAt = ?, version = version + 1
            WHERE localId = ? AND deletedAt IS NULL
            """,
            (status, updated_at, job_id),
        )
        return cursor.rowcount == 1

    def request_cancel(self, job_id: str, updated_at: str) -> bool:
        placeholders = ", ".join("?" for _ in ACTIVE_STATUSES)
        cursor = self.connection.execute(
            f"""
            UPDATE generation_jobs
            SET cancelRequested = 1, updatedAt = ?, version = version + 1
            WHERE localId = ? AND status IN ({placeholders}) AND deletedAt IS NULL
            """,
            (updated_at, job_id, *ACTIVE_STATUSES),
        )
        return cursor.rowcount == 1

    def is_cancel_requested(self, job_id: str) -> bool:
        row = self.connection.execute(
            "SELECT cancelRequested FROM generation_jobs WHERE localId = ?",
            (job_id,),
        ).fetchone()
        return bool(row and row[0])

    def reset_for_retry(self, job_id: str, updated_at: str) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE generation_jobs
            SET status = 'queued', cancelRequested = 0, updatedAt = ?, version = version + 1
            WHERE localId = ? AND status IN ('failed', 'cancelled', 'interrupted')
              AND deletedAt IS NULL
            """,
            (updated_at, job_id),
        )
        return cursor.rowcount == 1

    def insert_run(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """
            INSERT INTO generation_runs (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
              deletedAt, jobId, projectId, contextSnapshotId, providerType,
              model, promptId, promptVersion, status, inputTokens, outputTokens,
              errorCode, errorSummary, startedAt, finishedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, NULL,
              ?, ?, ?, ?, 'running', NULL, NULL, NULL, NULL, ?, NULL)
            """,
            values,
        )

    def insert_chapter_run(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """INSERT INTO generation_runs(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              jobId, projectId, contextSnapshotId, providerType, model, promptId, promptVersion,
              status, inputTokens, outputTokens, errorCode, errorSummary, startedAt, finishedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?,
              'running', NULL, NULL, NULL, NULL, ?, NULL)""",
            values,
        )

    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        input_tokens: int | None,
        output_tokens: int | None,
        error_code: str | None,
        error_summary: str | None,
        finished_at: str,
    ) -> None:
        self.connection.execute(
            """
            UPDATE generation_runs
            SET status = ?, inputTokens = ?, outputTokens = ?, errorCode = ?,
              errorSummary = ?, finishedAt = ?, updatedAt = ?, version = version + 1
            WHERE localId = ?
            """,
            (
                status,
                input_tokens,
                output_tokens,
                error_code,
                error_summary,
                finished_at,
                finished_at,
                run_id,
            ),
        )

    def interrupt_active(self, interrupted_at: str) -> tuple[int, int]:
        placeholders = ", ".join("?" for _ in ACTIVE_STATUSES)
        jobs = self.connection.execute(
            f"""
            UPDATE generation_jobs
            SET status = 'interrupted', updatedAt = ?, version = version + 1
            WHERE status IN ({placeholders}) AND deletedAt IS NULL
            """,
            (interrupted_at, *ACTIVE_STATUSES),
        ).rowcount
        runs = self.connection.execute(
            """
            UPDATE generation_runs
            SET status = 'interrupted', finishedAt = ?, updatedAt = ?, version = version + 1,
              errorCode = 'interrupted', errorSummary = '应用重启时任务尚未完成。'
            WHERE status = 'running' AND deletedAt IS NULL
            """,
            (interrupted_at, interrupted_at),
        ).rowcount
        return jobs, runs
