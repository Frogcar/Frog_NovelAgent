from fastapi import APIRouter

from backend.app.schemas.skill import ProjectSkillSelection, SkillRead
from backend.app.services import project_skill_service

router = APIRouter(prefix="/api/v1/projects", tags=["project-skills"])


@router.get("/{project_id}/skills", response_model=list[SkillRead])
def list_project_skills(project_id: str) -> list[SkillRead]:
    return project_skill_service.list_project_skills(project_id)


@router.put("/{project_id}/skills", response_model=list[SkillRead])
def replace_project_skills(project_id: str, payload: ProjectSkillSelection) -> list[SkillRead]:
    return project_skill_service.replace_project_skills(project_id, payload)
