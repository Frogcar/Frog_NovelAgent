from fastapi import APIRouter

from backend.app.schemas.planning import (
    StageWorkspacePlanGenerationRequest,
    StageWorkspacePlanInput,
    StageWorkspacePlanRead,
)
from backend.app.services import stage_planning_service

router = APIRouter(prefix="/api/v1/stages", tags=["stage-planning"])


@router.get("/{stage_id}/planning", response_model=StageWorkspacePlanRead | None)
def get_planning(stage_id: str) -> StageWorkspacePlanRead | None:
    return stage_planning_service.get_planning(stage_id)


@router.put("/{stage_id}/planning", response_model=StageWorkspacePlanRead)
def save_planning(stage_id: str, payload: StageWorkspacePlanInput) -> StageWorkspacePlanRead:
    return stage_planning_service.save_planning(stage_id, payload)


@router.post("/{stage_id}/planning/generate", response_model=StageWorkspacePlanRead)
async def generate_planning(stage_id: str, payload: StageWorkspacePlanGenerationRequest) -> StageWorkspacePlanRead:
    return await stage_planning_service.generate_planning(stage_id, payload)
