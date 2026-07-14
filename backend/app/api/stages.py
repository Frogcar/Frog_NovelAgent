from fastapi import APIRouter, Response

from backend.app.schemas.stage import StageCreate, StageRead, StageUpdate
from backend.app.services import stage_service

router = APIRouter(prefix="/api/v1", tags=["stages"])


@router.get("/projects/{project_id}/stages", response_model=list[StageRead])
def list_stages(project_id: str) -> list[StageRead]:
    return stage_service.list_stages(project_id)


@router.post("/projects/{project_id}/stages", response_model=StageRead, status_code=201)
def create_stage(project_id: str, payload: StageCreate) -> StageRead:
    return stage_service.create_stage(project_id, payload)


@router.get("/stages/{stage_id}", response_model=StageRead)
def get_stage(stage_id: str) -> StageRead:
    return stage_service.get_stage(stage_id)


@router.patch("/stages/{stage_id}", response_model=StageRead)
def update_stage(stage_id: str, payload: StageUpdate) -> StageRead:
    return stage_service.update_stage(stage_id, payload)


@router.delete("/stages/{stage_id}", status_code=204)
def archive_stage(stage_id: str) -> Response:
    stage_service.archive_stage(stage_id)
    return Response(status_code=204)
