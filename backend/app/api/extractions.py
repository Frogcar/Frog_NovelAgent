from fastapi import APIRouter

from backend.app.schemas.extraction import (
    AcceptExtractedItems,
    ExtractedItemRead,
    ExtractedItemStatus,
    ExtractedItemUpdate,
    ExtractionCreate,
    ProjectPlanningRead,
)
from backend.app.services import extraction_service

router = APIRouter(prefix="/api/v1", tags=["extractions"])


@router.get("/projects/{project_id}/extracted-items", response_model=list[ExtractedItemRead])
def list_items(project_id: str, status: ExtractedItemStatus | None = None) -> list[ExtractedItemRead]:
    return extraction_service.list_extracted_items(project_id, status)


@router.post("/projects/{project_id}/extractions", response_model=list[ExtractedItemRead], status_code=201)
async def create_extraction(project_id: str, payload: ExtractionCreate) -> list[ExtractedItemRead]:
    return await extraction_service.create_extraction(project_id, payload)


@router.get("/stages/{stage_id}/extracted-items", response_model=list[ExtractedItemRead])
def list_stage_items(stage_id: str, status: ExtractedItemStatus | None = None) -> list[ExtractedItemRead]:
    return extraction_service.list_stage_extracted_items(stage_id, status)


@router.post("/stages/{stage_id}/extractions", response_model=list[ExtractedItemRead], status_code=201)
async def create_stage_extraction(stage_id: str, payload: ExtractionCreate) -> list[ExtractedItemRead]:
    return await extraction_service.create_stage_extraction(stage_id, payload)


@router.post("/stages/{stage_id}/extracted-items/accept", response_model=list[ExtractedItemRead])
def accept_stage_items(stage_id: str, payload: AcceptExtractedItems) -> list[ExtractedItemRead]:
    return extraction_service.accept_stage_extracted_items(stage_id, payload)


@router.get("/projects/{project_id}/project-planning", response_model=ProjectPlanningRead | None)
def get_project_planning(project_id: str) -> ProjectPlanningRead | None:
    return extraction_service.get_project_planning(project_id)


@router.post("/projects/{project_id}/extracted-items/accept", response_model=list[ExtractedItemRead])
def accept_items(project_id: str, payload: AcceptExtractedItems) -> list[ExtractedItemRead]:
    return extraction_service.accept_extracted_items(project_id, payload)


@router.patch("/extracted-items/{item_id}", response_model=ExtractedItemRead)
def update_item(item_id: str, payload: ExtractedItemUpdate) -> ExtractedItemRead:
    return extraction_service.update_extracted_item(item_id, payload)


@router.post("/extracted-items/{item_id}/reject", response_model=ExtractedItemRead)
def reject_item(item_id: str) -> ExtractedItemRead:
    return extraction_service.reject_extracted_item(item_id)
