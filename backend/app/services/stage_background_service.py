from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.memory_repository import MemoryRepository
from backend.app.schemas.memory import StageBackgroundInput, StageBackgroundRead
from backend.app.services.common import new_local_id, utc_now


def list_backgrounds(
    stage_id: str,
    query: str | None,
    status: str | None,
    category: str | None,
) -> list[StageBackgroundRead]:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _stage_project_id(repository, stage_id)
        rows = repository.list_stage_backgrounds(stage_id, query, status, category)
    return [StageBackgroundRead(**row) for row in rows]


def create_background(stage_id: str, payload: StageBackgroundInput) -> StageBackgroundRead:
    now = utc_now()
    local_id = new_local_id()
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        project_id = _stage_project_id(repository, stage_id)
        repository.insert_stage_background(
            project_id,
            stage_id,
            payload.model_dump(mode="json"),
            local_id,
            now,
        )
        row = repository.get_stage_background(local_id)
    if row is None:
        raise RuntimeError("阶段背景保存后无法读取")
    return StageBackgroundRead(**row)


def update_background(local_id: str, payload: StageBackgroundInput) -> StageBackgroundRead:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        if repository.get_stage_background(local_id) is None:
            raise HTTPException(status_code=404, detail="阶段背景不存在或已归档")
        repository.update_entity("background_items", local_id, payload.model_dump(mode="json"), utc_now())
        row = repository.get_stage_background(local_id)
    if row is None:
        raise RuntimeError("阶段背景更新后无法读取")
    return StageBackgroundRead(**row)


def archive_background(local_id: str) -> None:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        if repository.get_stage_background(local_id) is None:
            raise HTTPException(status_code=404, detail="阶段背景不存在或已归档")
        repository.archive_entity("background_items", local_id, utc_now())


def _stage_project_id(repository: MemoryRepository, stage_id: str) -> str:
    project_id = repository.get_stage_project_id(stage_id)
    if project_id is None:
        raise HTTPException(status_code=404, detail="阶段不存在或已归档")
    return project_id
