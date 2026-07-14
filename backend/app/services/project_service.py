import json

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.project_repository import ProjectRepository
from backend.app.schemas.project import (
    ProjectArchiveFilter,
    ProjectCreate,
    ProjectProgress,
    ProjectRead,
    ProjectSortBy,
    ProjectUpdate,
    SortOrder,
)
from backend.app.services.common import new_local_id, utc_now


def list_projects(
    query: str | None = None,
    archive_filter: ProjectArchiveFilter = ProjectArchiveFilter.ACTIVE,
    sort_by: ProjectSortBy = ProjectSortBy.UPDATED_AT,
    sort_order: SortOrder = SortOrder.DESC,
) -> list[ProjectRead]:
    with get_connection() as connection:
        rows = ProjectRepository(connection).list(query, archive_filter, sort_by, sort_order)
    return [_project_from_row(row) for row in rows]


def get_project(local_id: str) -> ProjectRead:
    with get_connection() as connection:
        row = ProjectRepository(connection).get_active(local_id)
    if row is None:
        raise HTTPException(status_code=404, detail="项目不存在或已删除")
    return _project_from_row(row)


def create_project(payload: ProjectCreate) -> ProjectRead:
    normalized_title = payload.title.strip()
    if not normalized_title:
        raise HTTPException(status_code=422, detail="作品标题不能为空")

    now = utc_now()
    local_id = new_local_id()
    with get_connection() as connection:
        repository = ProjectRepository(connection)
        _validate_default_model(repository, payload.defaultModelConfigId)
        repository.insert(
            (
                local_id,
                normalized_title,
                payload.genre,
                json.dumps(payload.tags, ensure_ascii=False),
                payload.narrativePerspective,
                payload.pace,
                payload.targetLength,
                payload.summary,
                payload.defaultModelConfigId,
                now,
                now,
            )
        )
        row = repository.get_active(local_id)
    if row is None:
        raise RuntimeError("项目创建后无法读取")
    return _project_from_row(row)


def update_project(local_id: str, payload: ProjectUpdate) -> ProjectRead:
    data = payload.model_dump(exclude_unset=True)
    with get_connection() as connection:
        repository = ProjectRepository(connection)
        if repository.get_active(local_id) is None:
            raise HTTPException(status_code=404, detail="项目不存在或已删除")
        if not data:
            row = repository.get_active(local_id)
        else:
            if "defaultModelConfigId" in data:
                _validate_default_model(repository, data["defaultModelConfigId"])
            if "title" in data and isinstance(data["title"], str):
                data["title"] = data["title"].strip()
                if not data["title"]:
                    raise HTTPException(status_code=422, detail="作品标题不能为空")
            if "tags" in data:
                data["tags"] = json.dumps(data["tags"], ensure_ascii=False)
            repository.update(local_id, data, utc_now())
            row = repository.get_active(local_id)
    if row is None:
        raise RuntimeError("项目更新后无法读取")
    return _project_from_row(row)


def archive_project(local_id: str) -> None:
    with get_connection() as connection:
        repository = ProjectRepository(connection)
        if repository.get_active(local_id) is None:
            raise HTTPException(status_code=404, detail="项目不存在或已删除")
        repository.archive(local_id, utc_now())


def restore_project(local_id: str) -> ProjectRead:
    with get_connection() as connection:
        repository = ProjectRepository(connection)
        if not repository.restore(local_id, utc_now()):
            raise HTTPException(status_code=404, detail="归档项目不存在或已经恢复")
        row = repository.get_active(local_id)
    if row is None:
        raise RuntimeError("项目恢复后无法读取")
    return _project_from_row(row)


def _project_from_row(row: dict[str, object]) -> ProjectRead:
    raw_tags = row.get("tags")
    tags = json.loads(str(raw_tags)) if raw_tags else []
    progress = _progress_from_row(row)
    return ProjectRead(
        **{
            **row,
            "tags": tags,
            "backgroundItemCount": int(row.get("backgroundItemCount") or 0),
            "characterCount": int(row.get("characterCount") or 0),
            "worldBuildingItemCount": int(row.get("worldBuildingItemCount") or 0),
            "foreshadowingCount": int(row.get("foreshadowingCount") or 0),
            "plannedChapterCount": int(row.get("plannedChapterCount") or 0),
            "draftedChapterCount": int(row.get("draftedChapterCount") or 0),
            "completedChapterCount": int(row.get("completedChapterCount") or 0),
            "stageCount": int(row.get("stageCount") or 0),
            "progress": progress,
        }
    )


def _progress_from_row(row: dict[str, object]) -> ProjectProgress:
    values = {
        "projectCreated": True,
        "modelConfigured": bool(row.get("modelConfigured")),
        "modelReady": bool(row.get("modelReady")),
        "conversationStarted": bool(row.get("conversationStarted")),
        "projectPlanEstablished": bool(row.get("projectPlanEstablished")),
        "stageCreated": bool(row.get("stageCreated")),
        "stagePlanningReady": bool(row.get("stagePlanningReady")),
        "chapterPlanned": bool(row.get("chapterPlanned")),
        "draftGenerated": bool(row.get("draftGenerated")),
        "chapterApproved": bool(row.get("chapterApproved")),
    }
    completion_keys = (
        "projectCreated",
        "modelReady",
        "conversationStarted",
        "projectPlanEstablished",
        "stageCreated",
        "stagePlanningReady",
        "draftGenerated",
        "chapterApproved",
    )
    return ProjectProgress(
        **values,
        completedSteps=sum(bool(values[key]) for key in completion_keys),
        totalSteps=len(completion_keys),
    )


def _validate_default_model(repository: ProjectRepository, local_id: object) -> None:
    if local_id is None:
        return
    if not isinstance(local_id, str) or not local_id.strip():
        raise HTTPException(status_code=422, detail="默认模型配置无效")
    if not repository.active_model_exists(local_id):
        raise HTTPException(status_code=422, detail="默认模型配置不存在或已归档")
