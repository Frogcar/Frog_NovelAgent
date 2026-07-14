from fastapi import APIRouter

from backend.app.schemas.planning import (
    ChapterPlanGenerationRequest,
    ChapterPlanInput,
    ChapterPlanRead,
    ChapterPlanReorderRequest,
)
from backend.app.services import planning_service

router = APIRouter(prefix="/api/v1/projects", tags=["planning"])


@router.get("/{project_id}/chapter-plans", response_model=list[ChapterPlanRead])
def list_chapter_plans(project_id: str, stagePlanId: str | None = None) -> list[ChapterPlanRead]:
    return planning_service.list_chapters(project_id, stagePlanId)


@router.post("/{project_id}/chapter-plans", response_model=ChapterPlanRead, status_code=201)
def create_chapter_plan(project_id: str, payload: ChapterPlanInput) -> ChapterPlanRead:
    return planning_service.create_chapter(project_id, payload)


@router.put("/chapter-plans/{chapter_id}", response_model=ChapterPlanRead)
def update_chapter_plan(chapter_id: str, payload: ChapterPlanInput) -> ChapterPlanRead:
    return planning_service.update_chapter(chapter_id, payload)


@router.post("/{project_id}/chapter-plans/reorder", response_model=list[ChapterPlanRead])
def reorder_chapter_plans(
    project_id: str,
    payload: ChapterPlanReorderRequest,
) -> list[ChapterPlanRead]:
    return planning_service.reorder_chapters(project_id, payload)


@router.post("/{project_id}/chapter-plans/generate", response_model=list[ChapterPlanRead], status_code=201)
async def generate_chapter_plans(
    project_id: str,
    payload: ChapterPlanGenerationRequest,
) -> list[ChapterPlanRead]:
    return await planning_service.generate_chapters(project_id, payload)
