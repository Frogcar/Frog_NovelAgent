from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.skill_repository import SkillRepository
from backend.app.schemas.skill import ProjectSkillSelection, SkillRead
from backend.app.services import skill_service
from backend.app.services.common import utc_now


def list_project_skills(project_id: str) -> list[SkillRead]:
    with get_connection() as connection:
        _require_project(connection, project_id)
        rows = SkillRepository(connection).list_for_project(project_id)
    return [skill_service.skill_from_row(row) for row in rows]


def replace_project_skills(project_id: str, payload: ProjectSkillSelection) -> list[SkillRead]:
    skill_service.load_selected_skills(payload.skillIds)
    with get_connection() as connection:
        _require_project(connection, project_id)
        repository = SkillRepository(connection)
        repository.replace_project_links(project_id, payload.skillIds, utc_now())
        rows = repository.list_for_project(project_id)
    return [skill_service.skill_from_row(row) for row in rows]


def _require_project(connection, project_id: str) -> None:
    if (
        connection.execute("SELECT 1 FROM projects WHERE localId = ? AND deletedAt IS NULL", (project_id,)).fetchone()
        is None
    ):
        raise HTTPException(status_code=404, detail="项目不存在或已归档")
