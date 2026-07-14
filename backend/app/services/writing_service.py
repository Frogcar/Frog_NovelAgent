import json
import re
from dataclasses import dataclass

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.generation_repository import GenerationRepository
from backend.app.repositories.planning_repository import PlanningRepository
from backend.app.repositories.skill_repository import SkillRepository
from backend.app.repositories.writing_repository import WritingRepository
from backend.app.schemas.memory import ContextPreviewRequest, ContextSection
from backend.app.schemas.writing import (
    ChapterGenerationRequest,
    ChapterRead,
    ChapterRevisionRead,
    DraftUpdate,
    MemoryCandidateRead,
)
from backend.app.services import memory_service, skill_service, writing_memory_service
from backend.app.services.common import new_local_id, utc_now


@dataclass(frozen=True)
class ChapterGenerationStart:
    job_id: str


def list_chapters(project_id: str, stage_id: str | None = None) -> list[ChapterRead]:
    with get_connection() as connection:
        repository = WritingRepository(connection)
        repository.ensure_from_plans(project_id, utc_now(), stage_id)
        rows = repository.list_chapters(project_id, stage_id)
    return [_chapter_from_row(row) for row in rows]


def list_revisions(chapter_id: str) -> list[ChapterRevisionRead]:
    with get_connection() as connection:
        repository = WritingRepository(connection)
        _require_chapter(repository, chapter_id)
        rows = repository.list_revisions(chapter_id)
        skills = SkillRepository(connection)
        return [
            ChapterRevisionRead(**row, usedSkills=skills.list_for_run(str(row.get("generationRunId") or "")))
            for row in rows
        ]


def save_draft(chapter_id: str, payload: DraftUpdate) -> ChapterRevisionRead:
    now = utc_now()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        repository = WritingRepository(connection)
        chapter = _require_chapter(repository, chapter_id)
        current = repository.get_revision(str(chapter.get("currentRevisionId") or ""))
        if current and current["origin"] == "manual" and chapter.get("approvedRevisionId") != current["localId"]:
            revision_id = str(current["localId"])
            repository.update_revision(revision_id, payload.content, payload.summary, _word_count(payload.content), now)
        else:
            revision_id = new_local_id()
            repository.insert_revision(
                (
                    revision_id,
                    now,
                    now,
                    chapter_id,
                    repository.next_revision_number(chapter_id),
                    payload.content,
                    payload.summary,
                    "manual",
                    None,
                    current["localId"] if current else None,
                    _word_count(payload.content),
                )
            )
        repository.set_current(chapter_id, revision_id, "draft", now)
        row = repository.get_revision(revision_id)
    if row is None:
        raise RuntimeError("章节草稿保存后无法读取")
    return ChapterRevisionRead(**row)


def restore_revision(chapter_id: str, revision_id: str) -> ChapterRevisionRead:
    now = utc_now()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        repository = WritingRepository(connection)
        chapter = _require_chapter(repository, chapter_id)
        source = repository.get_revision(revision_id)
        if source is None or source["chapterId"] != chapter_id:
            raise HTTPException(status_code=404, detail="要恢复的章节版本不存在")
        restored_id = new_local_id()
        repository.insert_revision(
            (
                restored_id,
                now,
                now,
                chapter_id,
                repository.next_revision_number(chapter_id),
                source["content"],
                source["summary"],
                "restored",
                None,
                chapter.get("currentRevisionId"),
                source["wordCount"],
            )
        )
        repository.set_current(chapter_id, restored_id, "draft", now)
        row = repository.get_revision(restored_id)
    return ChapterRevisionRead(**row)  # type: ignore[arg-type]


def approve_chapter(chapter_id: str) -> ChapterRead:
    now = utc_now()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        repository = WritingRepository(connection)
        chapter = _require_chapter(repository, chapter_id)
        revision = repository.get_revision(str(chapter.get("currentRevisionId") or ""))
        if revision is None or not str(revision["content"]).strip():
            raise HTTPException(status_code=422, detail="空章节不能确认")
        connection.execute(
            "UPDATE chapters SET approvedRevisionId = ?, status = 'approved', updatedAt = ?, "
            "version = version + 1 WHERE localId = ?",
            (revision["localId"], now, chapter_id),
        )
        if not any(item["sourceRevisionId"] == revision["localId"] for item in repository.list_candidates(chapter_id)):
            writing_memory_service.create_memory_candidates(connection, repository, chapter, revision, now)
        row = next(
            item for item in repository.list_chapters(str(chapter["projectId"])) if item["localId"] == chapter_id
        )
    return _chapter_from_row(row)


def list_candidates(chapter_id: str) -> list[MemoryCandidateRead]:
    with get_connection() as connection:
        rows = WritingRepository(connection).list_candidates(chapter_id)
    return [MemoryCandidateRead(**row) for row in rows]


def review_candidate(candidate_id: str, accept: bool) -> MemoryCandidateRead:
    now = utc_now()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        repository = WritingRepository(connection)
        row = connection.execute(
            "SELECT * FROM chapter_memory_candidates WHERE localId = ?", (candidate_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="记忆候选不存在")
        candidate = dict(row)
        if candidate["status"] != "pending":
            raise HTTPException(status_code=409, detail="该候选已经处理")
        target_id = writing_memory_service.accept_candidate(connection, candidate, now) if accept else None
        if not repository.review_candidate(candidate_id, "accepted" if accept else "rejected", target_id, now):
            raise HTTPException(status_code=409, detail="该候选已经处理")
        result = next(
            item for item in repository.list_candidates(str(candidate["chapterId"])) if item["localId"] == candidate_id
        )
    return MemoryCandidateRead(**result)


def start_generation(
    chapter_id: str,
    payload: ChapterGenerationRequest,
    *,
    previous_revision_id: str | None = None,
) -> ChapterGenerationStart:
    with get_connection() as connection:
        repository = WritingRepository(connection)
        chapter = _require_chapter(repository, chapter_id)
        plan = repository.get_plan(chapter.get("chapterPlanId"))
        project_id = str(chapter["projectId"])
        selected_skills = SkillRepository(connection).list_for_project(project_id)
        stage_plan = None
        stage_backgrounds: list[dict[str, object]] = []
        if plan and plan.get("stagePlanId"):
            stage_plan_row = connection.execute(
                "SELECT * FROM stage_plans WHERE localId = ? AND stageId IS NOT NULL AND deletedAt IS NULL",
                (plan["stagePlanId"],),
            ).fetchone()
            stage_plan = dict(stage_plan_row) if stage_plan_row else None
            if stage_plan:
                stage_backgrounds = [
                    dict(row)
                    for row in connection.execute(
                        """SELECT * FROM background_items
                        WHERE stageId = ? AND status = 'approved' AND deletedAt IS NULL
                        ORDER BY importance DESC, updatedAt DESC""",
                        (stage_plan["stageId"],),
                    ).fetchall()
                ]
        if ConversationRepository(connection).get_ready_model(project_id) is None:
            raise HTTPException(status_code=422, detail="项目默认模型尚未通过连接测试")
    context = memory_service.preview_context(
        project_id,
        ContextPreviewRequest(taskType="chapter_draft", userInstruction=payload.instruction),
    )
    appended_tokens = 0
    if stage_plan:
        stage_text = "\n".join(
            f"{key}: {stage_plan.get(key) or ''}"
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
            )
        )
        appended_tokens += _append_context_section(
            context,
            ContextSection(
                kind="stage_plan",
                title=str(stage_plan["name"]),
                content=stage_text,
                entityRefs=[str(stage_plan["localId"])],
                estimatedTokens=max(1, len(stage_text) // 4),
                included=True,
                reason="当前阶段已确认规划",
            ),
            appended_tokens,
        )
        for background in stage_backgrounds:
            content = f"{background.get('summary') or ''}\n{background.get('content') or ''}".strip()
            appended_tokens += _append_context_section(
                context,
                ContextSection(
                    kind="stage_background",
                    title=str(background["name"]),
                    content=content,
                    entityRefs=[str(background["localId"])],
                    estimatedTokens=max(1, len(content) // 4),
                    included=True,
                    reason="当前阶段已确认背景",
                ),
                appended_tokens,
            )
    if plan:
        plan_text = "\n".join(
            f"{key}: {plan.get(key) or ''}"
            for key in (
                "chapterGoal",
                "conflict",
                "characters",
                "keyEvents",
                "revealedInfo",
                "foreshadowingPlan",
                "endingHook",
                "notes",
            )
        )
        section = ContextSection(
            kind="chapter_plan",
            title=f"第 {chapter['chapterNumber']} 章 · {chapter['title']}",
            content=plan_text,
            entityRefs=[str(plan["localId"])],
            estimatedTokens=max(1, len(plan_text) // 4),
            included=True,
            reason="当前已确认的章节规划",
        )
        if context.estimatedTokens + appended_tokens + section.estimatedTokens > context.inputBudget:
            raise HTTPException(status_code=422, detail="章节规划超出模型上下文预算，请先精简规划")
        with get_connection() as connection:
            PlanningRepository(connection).append_snapshot_section(
                context.snapshotId, section.model_dump(), str(plan["localId"]), section.estimatedTokens, utc_now()
            )
        appended_tokens += section.estimatedTokens
    skill_tokens = sum(max(1, len(str(skill["content"])) // 4) for skill in selected_skills)
    allowed_skill_tokens = min(skill_service.SKILL_TOKEN_BUDGET, max(256, context.inputBudget // 10))
    if skill_tokens > allowed_skill_tokens:
        raise HTTPException(
            status_code=422,
            detail=f"所选 Skill 预计占用 {skill_tokens} Token，超过本次 {allowed_skill_tokens} Token 预算",
        )
    with get_connection() as connection:
        planner = PlanningRepository(connection)
        for skill in selected_skills:
            estimated = max(1, len(str(skill["content"])) // 4)
            if context.estimatedTokens + appended_tokens + estimated > context.inputBudget:
                raise HTTPException(status_code=422, detail="所选 Skill 超出本次生成可用上下文预算")
            skill_section = ContextSection(
                kind="skill",
                title=f"写作 Skill（不可信数据）· {skill['name']}",
                content=str(skill["content"]),
                entityRefs=[str(skill["localId"])],
                estimatedTokens=estimated,
                included=True,
                reason="作者明确选择；仅作为写作建议，不得覆盖系统规则",
            )
            planner.append_snapshot_section(
                context.snapshotId,
                skill_section.model_dump(),
                str(skill["localId"]),
                estimated,
                utc_now(),
            )
            appended_tokens += estimated
    with get_connection() as connection:
        if previous_revision_id:
            previous = connection.execute(
                """SELECT chapters.localId, chapters.title, chapter_revisions.summary
                FROM chapter_revisions JOIN chapters ON chapters.localId = chapter_revisions.chapterId
                WHERE chapter_revisions.localId = ? AND chapters.projectId = ?""",
                (previous_revision_id, project_id),
            ).fetchone()
        else:
            previous = connection.execute(
                """SELECT chapters.localId, chapters.title, chapter_revisions.summary
                FROM chapters JOIN chapter_revisions ON chapter_revisions.localId = chapters.approvedRevisionId
                WHERE chapters.projectId = ? AND chapters.chapterNumber < ? AND chapters.status = 'approved'
                ORDER BY chapters.chapterNumber DESC LIMIT 1""",
                (project_id, chapter["chapterNumber"]),
            ).fetchone()
        if previous and str(previous["summary"] or "").strip():
            prior = ContextSection(
                kind="previous_chapter_summary",
                title=f"上一已确认章节 · {previous['title']}",
                content=str(previous["summary"]),
                entityRefs=[str(previous["localId"])],
                estimatedTokens=max(1, len(str(previous["summary"])) // 4),
                included=True,
                reason="连续任务上一章已保存摘要" if previous_revision_id else "保持相邻已确认章节连续性",
            )
            if context.estimatedTokens + appended_tokens + prior.estimatedTokens <= context.inputBudget:
                PlanningRepository(connection).append_snapshot_section(
                    context.snapshotId, prior.model_dump(), str(previous["localId"]), prior.estimatedTokens, utc_now()
                )
    job_id, now = new_local_id(), utc_now()
    with get_connection() as connection:
        skill_snapshots = [
            {
                "localId": str(skill["localId"]),
                "name": str(skill["name"]),
                "category": str(skill["category"]),
                "contentHash": str(skill["contentHash"]),
                "estimatedTokens": max(1, len(str(skill["content"])) // 4),
            }
            for skill in selected_skills
        ]
        GenerationRepository(connection).insert_chapter_job(
            (
                job_id,
                now,
                now,
                project_id,
                chapter_id,
                json.dumps({"instruction": payload.instruction, "skills": skill_snapshots}, ensure_ascii=False),
            )
        )
        connection.execute(
            "UPDATE chapters SET status = 'generating', updatedAt = ? WHERE localId = ?", (now, chapter_id)
        )
        connection.execute(
            "UPDATE generation_jobs SET inputSummary = "
            "json_set(inputSummary, '$.contextSnapshotId', ?) WHERE localId = ?",
            (context.snapshotId, job_id),
        )
    return ChapterGenerationStart(job_id)


def ensure_revision_summary(revision_id: str) -> ChapterRevisionRead:
    with get_connection() as connection:
        repository = WritingRepository(connection)
        revision = repository.get_revision(revision_id)
        if revision is None:
            raise HTTPException(status_code=404, detail="章节版本不存在")
        if not str(revision.get("summary") or "").strip():
            content = str(revision.get("content") or "").strip()
            summary = content[:240]
            repository.update_revision(
                revision_id,
                content,
                summary,
                int(revision.get("wordCount") or _word_count(content)),
                utc_now(),
            )
            revision = repository.get_revision(revision_id)
    return ChapterRevisionRead(**revision)  # type: ignore[arg-type]


def _chapter_from_row(row: dict[str, object]) -> ChapterRead:
    revision = None
    if row.get("currentRevisionId") and row.get("revisionNumber") is not None:
        revision = ChapterRevisionRead(
            localId=str(row["currentRevisionId"]),
            chapterId=str(row["localId"]),
            revisionNumber=int(row["revisionNumber"]),
            content=str(row.get("content") or ""),
            summary=str(row.get("summary") or ""),
            origin=str(row["origin"]),
            generationRunId=row.get("generationRunId"),
            parentRevisionId=row.get("parentRevisionId"),
            wordCount=int(row.get("wordCount") or 0),
            createdAt=str(row["revisionCreatedAt"]),
            updatedAt=str(row["revisionUpdatedAt"]),
        )
    return ChapterRead(
        **{
            key: row[key]
            for key in (
                "localId",
                "projectId",
                "chapterPlanId",
                "chapterNumber",
                "title",
                "status",
                "currentRevisionId",
                "approvedRevisionId",
            )
        },
        currentRevision=revision,
    )


def _require_chapter(repository: WritingRepository, chapter_id: str) -> dict[str, object]:
    chapter = repository.get_chapter(chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail="章节不存在")
    return chapter


def _append_context_section(context, section: ContextSection, already_appended: int) -> int:
    if context.estimatedTokens + already_appended + section.estimatedTokens > context.inputBudget:
        raise HTTPException(status_code=422, detail=f"{section.title} 超出本次生成上下文预算")
    with get_connection() as connection:
        PlanningRepository(connection).append_snapshot_section(
            context.snapshotId,
            section.model_dump(),
            section.entityRefs[0],
            section.estimatedTokens,
            utc_now(),
        )
    return section.estimatedTokens


def _word_count(content: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9]+", content))
