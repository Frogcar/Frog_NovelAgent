from fastapi import APIRouter, Response

from backend.app.schemas.skill import SkillImportRequest, SkillRead, SkillUpdateRequest
from backend.app.services import skill_service

router = APIRouter(prefix="/api/v1/skills", tags=["skills"])


@router.get("", response_model=list[SkillRead])
def list_skills(enabledOnly: bool = False) -> list[SkillRead]:
    return skill_service.list_skills(enabledOnly)


@router.post("/import", response_model=SkillRead, status_code=201)
def import_skill(payload: SkillImportRequest) -> SkillRead:
    return skill_service.import_skill(payload)


@router.patch("/{skill_id}", response_model=SkillRead)
def update_skill(skill_id: str, payload: SkillUpdateRequest) -> SkillRead:
    return skill_service.update_skill(skill_id, payload)


@router.delete("/{skill_id}", status_code=204)
def archive_skill(skill_id: str) -> Response:
    skill_service.archive_skill(skill_id)
    return Response(status_code=204)
