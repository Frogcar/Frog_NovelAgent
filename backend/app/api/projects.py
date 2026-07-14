from typing import Annotated

from fastapi import APIRouter, Query, Response

from backend.app.schemas.project import (
    ProjectArchiveFilter,
    ProjectCreate,
    ProjectRead,
    ProjectSortBy,
    ProjectUpdate,
    SortOrder,
)
from backend.app.services import project_service

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


@router.get("", response_model=list[ProjectRead])
def list_projects(
    query: Annotated[str | None, Query(max_length=200)] = None,
    archive_filter: Annotated[ProjectArchiveFilter, Query(alias="status")] = ProjectArchiveFilter.ACTIVE,
    sort_by: Annotated[ProjectSortBy, Query(alias="sortBy")] = ProjectSortBy.UPDATED_AT,
    sort_order: Annotated[SortOrder, Query(alias="sortOrder")] = SortOrder.DESC,
) -> list[ProjectRead]:
    return project_service.list_projects(query, archive_filter, sort_by, sort_order)


@router.post("", response_model=ProjectRead, status_code=201)
def create_project(payload: ProjectCreate) -> ProjectRead:
    return project_service.create_project(payload)


@router.get("/{local_id}", response_model=ProjectRead)
def get_project(local_id: str) -> ProjectRead:
    return project_service.get_project(local_id)


@router.patch("/{local_id}", response_model=ProjectRead)
def update_project(local_id: str, payload: ProjectUpdate) -> ProjectRead:
    return project_service.update_project(local_id, payload)


@router.delete("/{local_id}", status_code=204)
def archive_project(local_id: str) -> Response:
    project_service.archive_project(local_id)
    return Response(status_code=204)


@router.post("/{local_id}/restore", response_model=ProjectRead)
def restore_project(local_id: str) -> ProjectRead:
    return project_service.restore_project(local_id)
