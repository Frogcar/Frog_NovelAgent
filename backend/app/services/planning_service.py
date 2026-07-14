import json
import sqlite3

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.db.connection import get_connection
from backend.app.prompts.chapter_planning import (
    PROMPT_ID as CHAPTER_PROMPT_ID,
)
from backend.app.prompts.chapter_planning import (
    PROMPT_VERSION,
    build_chapter_planning_prompt,
)
from backend.app.providers import ProviderConfig, ProviderError, create_provider
from backend.app.providers.types import TextGenerationRequest
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.planning_repository import PlanningRepository
from backend.app.repositories.skill_repository import SkillRepository
from backend.app.schemas.memory import ContextPreviewRequest, ContextSection
from backend.app.schemas.planning import (
    ChapterPlanGenerationRequest,
    ChapterPlanInput,
    ChapterPlanRead,
    ChapterPlanReorderRequest,
    GeneratedChapterPlanResult,
)
from backend.app.security.secrets import get_secret_store
from backend.app.services import memory_service
from backend.app.services.common import new_local_id, utc_now


def list_chapters(project_id: str, stage_id: str | None = None) -> list[ChapterPlanRead]:
    with get_connection() as connection:
        rows = PlanningRepository(connection).list_chapters(project_id, stage_id)
    return [ChapterPlanRead(**row) for row in rows]


def create_chapter(project_id: str, payload: ChapterPlanInput) -> ChapterPlanRead:
    now = utc_now()
    local_id = new_local_id()
    with get_connection() as connection:
        repository = PlanningRepository(connection)
        _validate_stage(repository, project_id, payload.stagePlanId)
        try:
            repository.insert_chapter(project_id, payload.model_dump(mode="json"), local_id, now)
        except sqlite3.IntegrityError as error:
            raise HTTPException(status_code=409, detail=f"第 {payload.chapterNumber} 章已存在") from error
        row = repository.get_chapter(local_id)
    if row is None:
        raise RuntimeError("章节规划创建后无法读取")
    return ChapterPlanRead(**row)


def update_chapter(chapter_id: str, payload: ChapterPlanInput) -> ChapterPlanRead:
    with get_connection() as connection:
        repository = PlanningRepository(connection)
        existing = repository.get_chapter(chapter_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="章节规划不存在")
        _validate_stage(repository, str(existing["projectId"]), payload.stagePlanId)
        try:
            repository.update_chapter(chapter_id, payload.model_dump(mode="json"), utc_now())
        except sqlite3.IntegrityError as error:
            raise HTTPException(status_code=409, detail=f"第 {payload.chapterNumber} 章已存在") from error
        row = repository.get_chapter(chapter_id)
    if row is None:
        raise RuntimeError("章节规划更新后无法读取")
    return ChapterPlanRead(**row)


def reorder_chapters(project_id: str, payload: ChapterPlanReorderRequest) -> list[ChapterPlanRead]:
    if len(set(payload.orderedChapterPlanIds)) != len(payload.orderedChapterPlanIds):
        raise HTTPException(status_code=422, detail="重排列表包含重复章节规划")
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        repository = PlanningRepository(connection)
        try:
            repository.reorder_chapters(
                project_id,
                payload.orderedChapterPlanIds,
                payload.startChapterNumber,
                utc_now(),
            )
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except sqlite3.IntegrityError as error:
            raise HTTPException(status_code=409, detail="目标章节编号已被其他规划占用") from error
        rows = repository.list_chapters(project_id)
    return [ChapterPlanRead(**row) for row in rows]


async def generate_chapters(project_id: str, payload: ChapterPlanGenerationRequest) -> list[ChapterPlanRead]:
    with get_connection() as connection:
        repository = PlanningRepository(connection)
        stage = repository.get_stage_plan(payload.stagePlanId, project_id)
        if stage is None:
            raise HTTPException(status_code=404, detail="阶段规划不存在")
        planned_numbers = set(range(payload.startChapterNumber, payload.startChapterNumber + payload.chapterCount))
        existing_numbers = {int(item["chapterNumber"]) for item in repository.list_chapters(project_id)}
        conflicts = sorted(planned_numbers & existing_numbers)
        if conflicts:
            raise HTTPException(status_code=409, detail=f"章节编号已存在：{conflicts}")
        project_skills = SkillRepository(connection).list_for_project(project_id)
        stage_backgrounds = connection.execute(
            """SELECT localId, name, category, summary, content FROM background_items
            WHERE stageId = ? AND deletedAt IS NULL AND status = 'approved'
            ORDER BY importance DESC, updatedAt DESC""",
            (stage["stageId"],),
        ).fetchall()
    context = memory_service.preview_context(
        project_id,
        ContextPreviewRequest(taskType=CHAPTER_PROMPT_ID, userInstruction=payload.instruction),
    )
    stage_content = "\n".join(
        f"{key}: {stage.get(key) or ''}"
        for key in (
            "stageGoal",
            "startState",
            "endState",
            "coreConflict",
            "mainLine",
            "mainCharacters",
            "keyEvents",
            "worldProgression",
            "foreshadowingPlan",
            "emotionCurve",
            "styleGuide",
            "endingHook",
            "chapterCount",
            "notes",
        )
    )
    stage_section = ContextSection(
        kind="stage_plan",
        title=str(stage["name"]),
        content=stage_content,
        entityRefs=[str(stage["localId"])],
        estimatedTokens=max(1, len(stage_content) // 4),
        included=True,
        reason="当前阶段规划",
    )
    if context.estimatedTokens + stage_section.estimatedTokens > context.inputBudget:
        raise HTTPException(status_code=422, detail="当前阶段规划超过可用上下文预算，请先精简阶段内容")
    with get_connection() as connection:
        PlanningRepository(connection).append_snapshot_section(
            context.snapshotId,
            stage_section.model_dump(),
            str(stage["localId"]),
            stage_section.estimatedTokens,
            utc_now(),
        )
    context.sections.append(stage_section)
    for background_row in stage_backgrounds:
        background = dict(background_row)
        content = "\n".join(
            part
            for part in (
                f"category: {background.get('category') or ''}",
                str(background.get("summary") or ""),
                str(background.get("content") or ""),
            )
            if part.strip()
        )
        background_section = ContextSection(
            kind="stage_background",
            title=str(background["name"]),
            content=content,
            entityRefs=[str(background["localId"])],
            estimatedTokens=max(1, len(content) // 4),
            included=True,
            reason="当前阶段已确认背景",
        )
        compiled_tokens = sum(item.estimatedTokens for item in context.sections)
        if compiled_tokens + background_section.estimatedTokens > context.inputBudget:
            raise HTTPException(status_code=422, detail="当前阶段背景超过可用上下文预算，请先精简背景内容")
        with get_connection() as connection:
            PlanningRepository(connection).append_snapshot_section(
                context.snapshotId,
                background_section.model_dump(),
                str(background["localId"]),
                background_section.estimatedTokens,
                utc_now(),
            )
        context.sections.append(background_section)
    for skill in project_skills:
        content = str(skill["content"])
        skill_section = ContextSection(
            kind="skill",
            title=f"项目 Skill · {skill['name']}",
            content=content,
            entityRefs=[str(skill["localId"])],
            estimatedTokens=max(1, len(content) // 4),
            included=True,
            reason="项目级启用 Skill，所有阶段自动继承",
        )
        if sum(item.estimatedTokens for item in context.sections) + skill_section.estimatedTokens > context.inputBudget:
            raise HTTPException(status_code=422, detail="项目 Skill 超出本次章节规划上下文预算")
        with get_connection() as connection:
            PlanningRepository(connection).append_snapshot_section(
                context.snapshotId,
                skill_section.model_dump(),
                str(skill["localId"]),
                skill_section.estimatedTokens,
                utc_now(),
            )
        context.sections.append(skill_section)
    model = _load_ready_model(project_id)
    try:
        result = GeneratedChapterPlanResult.model_validate(
            await _generate(
                model,
                CHAPTER_PROMPT_ID,
                context.model_dump(),
                GeneratedChapterPlanResult.model_json_schema(),
                {**payload.model_dump(), "stage": stage},
            )
        )
    except ValidationError as error:
        raise HTTPException(status_code=422, detail="模型返回的章节规划字段不完整，未写入任何数据") from error
    if len(result.chapters) != payload.chapterCount:
        raise HTTPException(
            status_code=422,
            detail=f"模型返回 {len(result.chapters)} 个章节规划，要求恰好 {payload.chapterCount} 个，未写入任何数据",
        )
    now, job_id, run_id = utc_now(), new_local_id(), new_local_id()
    ids = [new_local_id() for _ in result.chapters]
    with get_connection() as connection:
        repository = PlanningRepository(connection)
        for offset, (chapter_id, chapter) in enumerate(zip(ids, result.chapters, strict=True)):
            values = {
                **chapter.model_dump(),
                "stagePlanId": payload.stagePlanId,
                "chapterNumber": payload.startChapterNumber + offset,
                "status": "draft",
            }
            try:
                repository.insert_chapter(
                    project_id,
                    values,
                    chapter_id,
                    now,
                    source_type="generation_run",
                    source_id=run_id,
                    snapshot_id=context.snapshotId,
                    run_id=run_id,
                )
            except sqlite3.IntegrityError as error:
                raise HTTPException(status_code=409, detail="章节编号在写入时发生冲突，未写入任何规划") from error
        repository.create_generation_trace(
            project_id,
            CHAPTER_PROMPT_ID,
            context.snapshotId,
            str(model["providerType"]),
            str(model["model"]),
            CHAPTER_PROMPT_ID,
            PROMPT_VERSION,
            now,
            job_id,
            run_id,
            payload.model_dump(),
        )
        SkillRepository(connection).link_run(run_id, project_skills, now)
        rows = repository.list_chapters(project_id, payload.stagePlanId)
    generated = {chapter_id for chapter_id in ids}
    return [ChapterPlanRead(**row) for row in rows if row["localId"] in generated]


async def _generate(
    model: dict[str, object],
    prompt_id: str,
    context: dict[str, object],
    schema: dict[str, object],
    request_data: dict[str, object],
) -> dict[str, object]:
    if prompt_id != CHAPTER_PROMPT_ID:
        raise ValueError(f"不支持的规划提示词：{prompt_id}")
    prompt = build_chapter_planning_prompt(context, schema, request_data)
    provider = _create_provider(model)
    try:
        response = await provider.generate_text(
            TextGenerationRequest(
                messages=[{"role": "system", "content": prompt}],
                temperature=min(float(model.get("temperature") or 0.5), 0.7),
            )
        )
        value = response.text.strip()
        if value.startswith("```"):
            value = value.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        parsed = json.loads(value)
    except ProviderError:
        raise
    except (json.JSONDecodeError, ValueError) as error:
        raise HTTPException(status_code=422, detail="模型返回的规划结构无效，未写入任何规划") from error
    if not isinstance(parsed, dict):
        raise HTTPException(status_code=422, detail="模型返回的规划不是 JSON 对象")
    return parsed


def _load_ready_model(project_id: str) -> dict[str, object]:
    with get_connection() as connection:
        model = ConversationRepository(connection).get_ready_model(project_id)
    if model is None:
        raise HTTPException(status_code=422, detail="项目默认模型尚未通过连接测试")
    return model


def _create_provider(model: dict[str, object]):
    secret_ref = str(model.get("secretRef") or "")
    key = get_secret_store().get(secret_ref) if secret_ref else ""
    return create_provider(
        ProviderConfig(
            provider_type=str(model.get("providerType") or "custom"),
            base_url=str(model.get("baseUrl") or ""),
            api_key=key or "",
            model=str(model.get("model") or ""),
        )
    )


def _validate_stage(repository: PlanningRepository, project_id: str, stage_id: str | None) -> None:
    if stage_id and repository.get_stage_plan(stage_id, project_id) is None:
        raise HTTPException(status_code=422, detail="章节规划引用的阶段不存在")
