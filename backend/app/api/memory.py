from typing import Annotated

from fastapi import APIRouter, Query, Response

from backend.app.schemas.memory import (
    CanonEntryInput,
    CanonEntryRead,
    CharacterInput,
    CharacterRead,
    CharacterRelationshipInput,
    CharacterRelationshipRead,
    ContextPreviewRead,
    ContextPreviewRequest,
    ProjectPlanningRead,
    ProjectPlanningUpdate,
    StoryThreadInput,
    StoryThreadRead,
)
from backend.app.services import memory_service

router = APIRouter(prefix="/api/v1/projects", tags=["long-term-memory"])


@router.get("/{project_id}/planning", response_model=ProjectPlanningRead | None)
def get_planning(project_id: str) -> ProjectPlanningRead | None:
    return memory_service.get_project_plan(project_id)


@router.put("/{project_id}/planning", response_model=ProjectPlanningRead)
def update_planning(project_id: str, payload: ProjectPlanningUpdate) -> ProjectPlanningRead:
    return memory_service.update_project_plan(project_id, payload)


@router.get("/{project_id}/canon-entries", response_model=list[CanonEntryRead])
def list_canon_entries(
    project_id: str,
    query: Annotated[str | None, Query(max_length=200)] = None,
    status: Annotated[str | None, Query(pattern="^(draft|approved|archived)$")] = None,
) -> list[CanonEntryRead]:
    return memory_service.list_canon(project_id, query, status)


@router.post("/{project_id}/canon-entries", response_model=CanonEntryRead, status_code=201)
def create_canon_entry(project_id: str, payload: CanonEntryInput) -> CanonEntryRead:
    return memory_service.create_canon(project_id, payload)


@router.put("/canon-entries/{local_id}", response_model=CanonEntryRead)
def update_canon_entry(local_id: str, payload: CanonEntryInput) -> CanonEntryRead:
    return memory_service.update_canon(local_id, payload)


@router.delete("/canon-entries/{local_id}", status_code=204)
def delete_canon_entry(local_id: str) -> Response:
    memory_service.delete_canon(local_id)
    return Response(status_code=204)


@router.get("/{project_id}/characters", response_model=list[CharacterRead])
def list_characters(
    project_id: str,
    query: Annotated[str | None, Query(max_length=200)] = None,
    status: Annotated[str | None, Query(pattern="^(draft|approved|archived)$")] = None,
) -> list[CharacterRead]:
    return memory_service.list_characters(project_id, query, status)


@router.post("/{project_id}/characters", response_model=CharacterRead, status_code=201)
def create_character(project_id: str, payload: CharacterInput) -> CharacterRead:
    return memory_service.create_character(project_id, payload)


@router.put("/characters/{local_id}", response_model=CharacterRead)
def update_character(local_id: str, payload: CharacterInput) -> CharacterRead:
    return memory_service.update_character(local_id, payload)


@router.delete("/characters/{local_id}", status_code=204)
def delete_character(local_id: str) -> Response:
    memory_service.delete_character(local_id)
    return Response(status_code=204)


@router.get("/{project_id}/relationships", response_model=list[CharacterRelationshipRead])
def list_relationships(project_id: str) -> list[CharacterRelationshipRead]:
    return memory_service.list_relationships(project_id)


@router.post("/{project_id}/relationships", response_model=CharacterRelationshipRead, status_code=201)
def create_relationship(project_id: str, payload: CharacterRelationshipInput) -> CharacterRelationshipRead:
    return memory_service.create_relationship(project_id, payload)


@router.put("/relationships/{local_id}", response_model=CharacterRelationshipRead)
def update_relationship(local_id: str, payload: CharacterRelationshipInput) -> CharacterRelationshipRead:
    return memory_service.update_relationship(local_id, payload)


@router.delete("/relationships/{local_id}", status_code=204)
def delete_relationship(local_id: str) -> Response:
    memory_service.delete_relationship(local_id)
    return Response(status_code=204)


@router.get("/{project_id}/story-threads", response_model=list[StoryThreadRead])
def list_story_threads(project_id: str) -> list[StoryThreadRead]:
    return memory_service.list_threads(project_id)


@router.post("/{project_id}/story-threads", response_model=StoryThreadRead, status_code=201)
def create_story_thread(project_id: str, payload: StoryThreadInput) -> StoryThreadRead:
    return memory_service.create_thread(project_id, payload)


@router.put("/story-threads/{local_id}", response_model=StoryThreadRead)
def update_story_thread(local_id: str, payload: StoryThreadInput) -> StoryThreadRead:
    return memory_service.update_thread(local_id, payload)


@router.delete("/story-threads/{local_id}", status_code=204)
def delete_story_thread(local_id: str) -> Response:
    memory_service.delete_thread(local_id)
    return Response(status_code=204)


@router.post("/{project_id}/context-preview", response_model=ContextPreviewRead)
def preview_context(project_id: str, payload: ContextPreviewRequest) -> ContextPreviewRead:
    return memory_service.preview_context(project_id, payload)
