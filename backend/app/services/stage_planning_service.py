import json

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.db.connection import get_connection
from backend.app.prompts.stage_planning import (
    PROMPT_ID,
    PROMPT_VERSION,
    build_stage_planning_prompt,
)
from backend.app.providers import ProviderConfig, ProviderError, create_provider
from backend.app.providers.types import TextGenerationRequest
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.planning_repository import PlanningRepository
from backend.app.repositories.skill_repository import SkillRepository
from backend.app.schemas.planning import (
    GeneratedStageWorkspacePlanResult,
    StageWorkspacePlanGenerationRequest,
    StageWorkspacePlanInput,
    StageWorkspacePlanRead,
)
from backend.app.security.secrets import get_secret_store
from backend.app.services.common import new_local_id, utc_now

TASK_TYPE = PROMPT_ID


def get_planning(stage_id: str) -> StageWorkspacePlanRead | None:
    with get_connection() as connection:
        _require_stage(connection, stage_id)
        row = PlanningRepository(connection).get_workspace_plan(stage_id)
    return StageWorkspacePlanRead(**row) if row else None


def save_planning(stage_id: str, payload: StageWorkspacePlanInput) -> StageWorkspacePlanRead:
    with get_connection() as connection:
        stage = _require_stage(connection, stage_id)
        repository = PlanningRepository(connection)
        plan_id = repository.upsert_workspace_plan(stage, payload.model_dump(mode="json"), new_local_id(), utc_now())
        row = repository.get_workspace_plan(stage_id)
    if row is None or row["localId"] != plan_id:
        raise RuntimeError("阶段规划保存后无法读取")
    return StageWorkspacePlanRead(**row)


async def generate_planning(stage_id: str, payload: StageWorkspacePlanGenerationRequest) -> StageWorkspacePlanRead:
    with get_connection() as connection:
        stage = _require_stage(connection, stage_id)
        project_id = str(stage["projectId"])
        model = ConversationRepository(connection).get_ready_model(project_id)
        if model is None:
            raise HTTPException(status_code=422, detail="项目默认模型尚未通过连接测试")
        context = _build_context(connection, stage_id, project_id, payload.instruction)
        skills = SkillRepository(connection).list_for_project(project_id)
    schema = GeneratedStageWorkspacePlanResult.model_json_schema()
    prompt = build_stage_planning_prompt(stage, context, skills, payload.instruction, schema)
    try:
        response = await _provider(model).generate_text(
            TextGenerationRequest(
                messages=[{"role": "system", "content": prompt}],
                temperature=min(float(model.get("temperature") or 0.4), 0.7),
            )
        )
        result = GeneratedStageWorkspacePlanResult.model_validate(_json_object(response.text))
    except ProviderError:
        raise
    except (ValueError, json.JSONDecodeError, ValidationError) as error:
        raise HTTPException(status_code=422, detail="模型返回的阶段规划结构无效，未写入数据") from error

    now = utc_now()
    snapshot_id, job_id, run_id, plan_id = (new_local_id() for _ in range(4))
    values = {
        **result.planning.model_dump(mode="json"),
        "userInstruction": payload.instruction,
        "status": "draft",
    }
    with get_connection() as connection:
        repository = PlanningRepository(connection)
        stage = _require_stage(connection, stage_id)
        _save_snapshot(connection, snapshot_id, stage, context, now)
        repository.create_generation_trace(
            str(stage["projectId"]),
            TASK_TYPE,
            snapshot_id,
            str(model.get("providerType") or "custom"),
            str(model["model"]),
            TASK_TYPE,
            PROMPT_VERSION,
            now,
            job_id,
            run_id,
            payload.model_dump(),
            stage_id,
        )
        repository.upsert_workspace_plan(
            stage,
            values,
            plan_id,
            now,
            source_type="generation_run",
            source_id=run_id,
            snapshot_id=snapshot_id,
            run_id=run_id,
        )
        SkillRepository(connection).link_run(run_id, skills, now)
        row = repository.get_workspace_plan(stage_id)
    if row is None:
        raise RuntimeError("阶段规划生成后无法读取")
    return StageWorkspacePlanRead(**row)


def _build_context(connection, stage_id: str, project_id: str, instruction: str) -> dict[str, object]:
    conversations = connection.execute(
        """SELECT messages.role, messages.content FROM messages
        JOIN conversations ON conversations.localId = messages.conversationId
        WHERE conversations.stageId = ? AND conversations.deletedAt IS NULL
          AND messages.deletedAt IS NULL AND messages.status = 'completed'
        ORDER BY messages.createdAt DESC LIMIT 100""",
        (stage_id,),
    ).fetchall()
    backgrounds = connection.execute(
        """SELECT name, category, summary, content FROM background_items
        WHERE stageId = ? AND deletedAt IS NULL AND status = 'approved'
        ORDER BY importance DESC, updatedAt DESC""",
        (stage_id,),
    ).fetchall()
    project_plan = connection.execute(
        "SELECT * FROM project_plans WHERE projectId = ? AND deletedAt IS NULL", (project_id,)
    ).fetchone()
    project_worldview = connection.execute(
        """SELECT name, category, summary, content FROM background_items
        WHERE projectId = ? AND stageId IS NULL AND deletedAt IS NULL AND status = 'approved'
        ORDER BY importance DESC, updatedAt DESC""",
        (project_id,),
    ).fetchall()
    project_characters = connection.execute(
        """SELECT name, aliases, roleType, summary, coreGoal, conflict, growthArc,
          secretOrTwist, extraNotes FROM characters
        WHERE projectId = ? AND deletedAt IS NULL AND status = 'approved'
        ORDER BY importance DESC, updatedAt DESC""",
        (project_id,),
    ).fetchall()
    project_relationships = connection.execute(
        """SELECT source.name AS fromCharacter, target.name AS toCharacter,
          relationships.relationshipType, relationships.description
        FROM character_relationships AS relationships
        JOIN characters AS source ON source.localId = relationships.fromCharacterId
        JOIN characters AS target ON target.localId = relationships.toCharacterId
        WHERE relationships.projectId = ? AND relationships.deletedAt IS NULL
          AND relationships.status = 'approved'
          AND source.deletedAt IS NULL AND source.status = 'approved'
          AND target.deletedAt IS NULL AND target.status = 'approved'
        ORDER BY relationships.updatedAt DESC""",
        (project_id,),
    ).fetchall()
    project_threads = connection.execute(
        """SELECT type, title, description, status FROM story_threads
        WHERE projectId = ? AND deletedAt IS NULL AND status IN ('planned', 'active')
        ORDER BY importance DESC, updatedAt DESC""",
        (project_id,),
    ).fetchall()
    return {
        "projectPlanning": dict(project_plan) if project_plan else None,
        "projectWorldview": [dict(row) for row in project_worldview],
        "projectCharacters": [dict(row) for row in project_characters],
        "projectCharacterRelationships": [dict(row) for row in project_relationships],
        "projectStoryThreads": [dict(row) for row in project_threads],
        "stageConversations": [dict(row) for row in reversed(conversations)],
        "confirmedBackgrounds": [dict(row) for row in backgrounds],
        "userInstruction": instruction,
    }


def _provider(model):
    secret_ref = str(model.get("secretRef") or "")
    key = get_secret_store().get(secret_ref) if secret_ref else ""
    return create_provider(
        ProviderConfig(
            provider_type=str(model.get("providerType") or "custom"),
            base_url=str(model.get("baseUrl") or ""),
            api_key=key or "",
            model=str(model["model"]),
        )
    )


def _json_object(text: str) -> dict[str, object]:
    value = text.strip()
    if value.startswith("```"):
        value = value.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise ValueError("阶段规划结果不是对象")
    return parsed


def _save_snapshot(connection, snapshot_id: str, stage, context, now: str) -> None:
    serialized = json.dumps(context, ensure_ascii=False)
    connection.execute(
        """INSERT INTO context_snapshots(
          localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
          projectId, stageId, taskType, entityRefs, compiledSections, estimatedTokens,
          wasTruncated, compilerVersion
        ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 0, 'stage-v2')""",
        (
            snapshot_id,
            now,
            now,
            stage["projectId"],
            stage["localId"],
            TASK_TYPE,
            json.dumps([stage["localId"]]),
            serialized,
            max(1, len(serialized) // 4),
        ),
    )


def _require_stage(connection, stage_id: str) -> dict[str, object]:
    row = connection.execute(
        "SELECT * FROM stages WHERE localId = ? AND deletedAt IS NULL AND status <> 'archived'",
        (stage_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="阶段不存在或已归档")
    return dict(row)
