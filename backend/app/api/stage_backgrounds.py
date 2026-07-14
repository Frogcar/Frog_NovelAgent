from typing import Annotated

from fastapi import APIRouter, Query, Response

from backend.app.schemas.memory import StageBackgroundInput, StageBackgroundRead
from backend.app.services import stage_background_service

router = APIRouter(prefix="/api/v1", tags=["stage-backgrounds"])


@router.get("/stages/{stage_id}/background-items", response_model=list[StageBackgroundRead])
def list_backgrounds(
    stage_id: str,
    query: Annotated[str | None, Query(max_length=200)] = None,
    status: Annotated[str | None, Query(pattern="^(draft|approved|archived)$")] = None,
    category: Annotated[
        str | None,
        Query(pattern="^(worldview|rule|foreshadowing|character|style|note)$"),
    ] = None,
) -> list[StageBackgroundRead]:
    return stage_background_service.list_backgrounds(stage_id, query, status, category)


@router.post(
    "/stages/{stage_id}/background-items",
    response_model=StageBackgroundRead,
    status_code=201,
)
def create_background(stage_id: str, payload: StageBackgroundInput) -> StageBackgroundRead:
    return stage_background_service.create_background(stage_id, payload)


@router.put("/stage-background-items/{local_id}", response_model=StageBackgroundRead)
def update_background(local_id: str, payload: StageBackgroundInput) -> StageBackgroundRead:
    return stage_background_service.update_background(local_id, payload)


@router.delete("/stage-background-items/{local_id}", status_code=204)
def archive_background(local_id: str) -> Response:
    stage_background_service.archive_background(local_id)
    return Response(status_code=204)
