from fastapi import APIRouter, Response

from backend.app.schemas.model_config import (
    ModelConfigCreate,
    ModelConfigRead,
    ModelConfigUpdate,
    ModelConnectionTestRead,
)
from backend.app.services import model_config_service

router = APIRouter(prefix="/api/v1/model-configs", tags=["model-configs"])


@router.get("", response_model=list[ModelConfigRead])
def list_model_configs() -> list[ModelConfigRead]:
    return model_config_service.list_model_configs()


@router.post("", response_model=ModelConfigRead, status_code=201)
def create_model_config(payload: ModelConfigCreate) -> ModelConfigRead:
    return model_config_service.create_model_config(payload)


@router.get("/{local_id}", response_model=ModelConfigRead)
def get_model_config(local_id: str) -> ModelConfigRead:
    return model_config_service.get_model_config(local_id)


@router.patch("/{local_id}", response_model=ModelConfigRead)
def update_model_config(local_id: str, payload: ModelConfigUpdate) -> ModelConfigRead:
    return model_config_service.update_model_config(local_id, payload)


@router.post("/{local_id}/test", response_model=ModelConnectionTestRead)
async def test_model_config(local_id: str) -> ModelConnectionTestRead:
    return await model_config_service.test_model_config(local_id)


@router.delete("/{local_id}", status_code=204)
def archive_model_config(local_id: str) -> Response:
    model_config_service.archive_model_config(local_id)
    return Response(status_code=204)
