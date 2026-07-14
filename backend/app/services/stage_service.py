import sqlite3

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.stage_repository import StageRepository
from backend.app.schemas.stage import StageCreate, StageRead, StageUpdate
from backend.app.services.common import new_local_id, utc_now


def list_stages(project_id: str) -> list[StageRead]:
    with get_connection() as connection:
        _require_project(connection, project_id)
        rows = StageRepository(connection).list_active(project_id)
    return [_stage_from_row(row) for row in rows]


def get_stage(stage_id: str) -> StageRead:
    with get_connection() as connection:
        row = StageRepository(connection).get_active(stage_id)
    if row is None:
        raise HTTPException(status_code=404, detail="阶段不存在或已归档")
    return _stage_from_row(row)


def create_stage(project_id: str, payload: StageCreate) -> StageRead:
    now = utc_now()
    stage_id = new_local_id()
    with get_connection() as connection:
        _require_project(connection, project_id)
        repository = StageRepository(connection)
        values = payload.model_dump(mode="json")
        values["stageNumber"] = payload.stageNumber or repository.next_number(project_id)
        _normalize_strings(values)
        try:
            repository.insert(project_id, values, stage_id, now)
        except sqlite3.IntegrityError as error:
            raise HTTPException(status_code=409, detail="阶段序号已存在") from error
        row = repository.get_active(stage_id, project_id)
    if row is None:
        raise RuntimeError("阶段创建后无法读取")
    return _stage_from_row(row)


def update_stage(stage_id: str, payload: StageUpdate) -> StageRead:
    changes = payload.model_dump(exclude_unset=True, mode="json")
    _normalize_strings(changes)
    with get_connection() as connection:
        repository = StageRepository(connection)
        if repository.get_active(stage_id) is None:
            raise HTTPException(status_code=404, detail="阶段不存在或已归档")
        if changes:
            try:
                repository.update(stage_id, changes, utc_now())
            except sqlite3.IntegrityError as error:
                raise HTTPException(status_code=409, detail="阶段序号已存在") from error
        row = repository.get_active(stage_id)
    if row is None:
        raise RuntimeError("阶段更新后无法读取")
    return _stage_from_row(row)


def archive_stage(stage_id: str) -> None:
    with get_connection() as connection:
        if not StageRepository(connection).archive(stage_id, utc_now()):
            raise HTTPException(status_code=404, detail="阶段不存在或已归档")


def _stage_from_row(row: dict[str, object]) -> StageRead:
    return StageRead(
        **{
            **row,
            "conversationCount": int(row.get("conversationCount") or 0),
            "backgroundCount": int(row.get("backgroundCount") or 0),
            "planningReady": bool(row.get("planningReady")),
            "plannedChapterCount": int(row.get("plannedChapterCount") or 0),
            "draftedChapterCount": int(row.get("draftedChapterCount") or 0),
        }
    )


def _require_project(connection: sqlite3.Connection, project_id: str) -> None:
    if (
        connection.execute("SELECT 1 FROM projects WHERE localId = ? AND deletedAt IS NULL", (project_id,)).fetchone()
        is None
    ):
        raise HTTPException(status_code=404, detail="项目不存在或已归档")


def _normalize_strings(values: dict[str, object]) -> None:
    for key, value in values.items():
        if isinstance(value, str):
            values[key] = value.strip()
