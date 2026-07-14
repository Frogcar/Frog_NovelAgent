import json

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.chapter_batch_repository import ChapterBatchRepository
from backend.app.repositories.generation_repository import GenerationRepository
from backend.app.schemas.chapter_batch import ChapterBatchCreate, ChapterBatchItemRead, ChapterBatchRead
from backend.app.services import skill_service
from backend.app.services.common import new_local_id, utc_now


def create_batch(project_id: str, payload: ChapterBatchCreate) -> ChapterBatchRead:
    if len(payload.chapterIds) != len(set(payload.chapterIds)):
        raise HTTPException(status_code=422, detail="连续生成章节不能重复")
    skill_service.load_selected_skills(payload.selectedSkillIds)
    now, batch_id = utc_now(), new_local_id()
    with get_connection() as connection:
        placeholders = ", ".join("?" for _ in payload.chapterIds)
        rows = connection.execute(
            f"SELECT * FROM chapters WHERE projectId = ? AND localId IN ({placeholders}) AND deletedAt IS NULL",
            (project_id, *payload.chapterIds),
        ).fetchall()
        by_id = {str(row["localId"]): dict(row) for row in rows}
        if len(by_id) != len(payload.chapterIds):
            raise HTTPException(status_code=404, detail="存在不属于当前项目的章节")
        repository = ChapterBatchRepository(connection)
        skipped_count = sum(1 for chapter_id in payload.chapterIds if by_id[chapter_id]["status"] == "approved")
        repository.insert_batch(
            (
                batch_id,
                now,
                now,
                project_id,
                payload.instruction.strip(),
                json.dumps(payload.selectedSkillIds),
                skipped_count,
                len(payload.chapterIds),
            )
        )
        for position, chapter_id in enumerate(payload.chapterIds):
            status = "skipped" if by_id[chapter_id]["status"] == "approved" else "pending"
            repository.insert_item((new_local_id(), now, now, batch_id, chapter_id, position), status)
        if skipped_count == len(payload.chapterIds):
            repository.finish_completed(batch_id, now)
    return get_batch(batch_id)


def get_batch(batch_id: str) -> ChapterBatchRead:
    with get_connection() as connection:
        repository = ChapterBatchRepository(connection)
        row = repository.get(batch_id)
        if row is None:
            raise HTTPException(status_code=404, detail="连续生成任务不存在")
        items = repository.list_items(batch_id)
    return _batch_read(row, items)


def list_batches(project_id: str) -> list[ChapterBatchRead]:
    with get_connection() as connection:
        repository = ChapterBatchRepository(connection)
        rows = repository.list_for_project(project_id)
        return [_batch_read(row, repository.list_items(str(row["localId"]))) for row in rows]


def prepare_retry(batch_id: str) -> None:
    with get_connection() as connection:
        repository = ChapterBatchRepository(connection)
        row = repository.get(batch_id)
        if row is None:
            raise HTTPException(status_code=404, detail="连续生成任务不存在")
        if row["status"] != "paused" or not repository.prepare_retry(batch_id, utc_now()):
            raise HTTPException(status_code=409, detail="当前连续任务没有可重试的失败章节")


def prepare_skip(batch_id: str) -> None:
    with get_connection() as connection:
        repository = ChapterBatchRepository(connection)
        row = repository.get(batch_id)
        if row is None:
            raise HTTPException(status_code=404, detail="连续生成任务不存在")
        if row["status"] != "paused" or not repository.prepare_skip(batch_id, utc_now()):
            raise HTTPException(status_code=409, detail="当前连续任务没有可跳过的失败章节")


def request_cancel(batch_id: str) -> ChapterBatchRead:
    now = utc_now()
    with get_connection() as connection:
        repository = ChapterBatchRepository(connection)
        child_job_id = repository.request_cancel(batch_id, now)
        if child_job_id is None:
            raise HTTPException(status_code=409, detail="连续生成任务已结束或不存在")
        if child_job_id:
            GenerationRepository(connection).request_cancel(child_job_id, now)
        else:
            repository.cancel_remaining(batch_id, now)
    return get_batch(batch_id)


def recover_interrupted_batches() -> int:
    now = utc_now()
    with get_connection() as connection:
        repository = ChapterBatchRepository(connection)
        rows = connection.execute(
            "SELECT * FROM chapter_batch_jobs WHERE status = 'running' AND deletedAt IS NULL"
        ).fetchall()
        for row in rows:
            batch_id = str(row["localId"])
            if row["cancelRequested"]:
                repository.cancel_remaining(batch_id, now)
            elif row["currentItemId"]:
                repository.pause_failed(
                    batch_id,
                    str(row["currentItemId"]),
                    "应用重启时本章尚未完成，可重试或跳过。",
                    now,
                )
            else:
                connection.execute(
                    "UPDATE chapter_batch_jobs SET status = 'paused', errorSummary = ?, updatedAt = ?, "
                    "version = version + 1 WHERE localId = ?",
                    ("应用重启时连续任务尚未完成，可继续运行。", now, batch_id),
                )
    return len(rows)


def _batch_read(row: dict[str, object], items: list[dict[str, object]]) -> ChapterBatchRead:
    return ChapterBatchRead(
        **row,
        items=[ChapterBatchItemRead(**item) for item in items],
    )
