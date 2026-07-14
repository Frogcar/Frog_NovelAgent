import json

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.memory_repository import MemoryRepository
from backend.app.schemas.memory import (
    CanonEntryInput,
    CanonEntryRead,
    CharacterInput,
    CharacterRead,
    CharacterRelationshipInput,
    CharacterRelationshipRead,
    ContextPreviewRead,
    ContextPreviewRequest,
    ContextSection,
    ProjectPlanningRead,
    ProjectPlanningUpdate,
    StoryThreadInput,
    StoryThreadRead,
)
from backend.app.services.common import new_local_id, utc_now


def get_project_plan(project_id: str) -> ProjectPlanningRead | None:
    with get_connection() as connection:
        row = MemoryRepository(connection).get_project_plan(project_id)
    return ProjectPlanningRead(**row) if row else None


def update_project_plan(project_id: str, payload: ProjectPlanningUpdate) -> ProjectPlanningRead:
    changes = _changes(payload)
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        repository.upsert_project_plan(project_id, changes, utc_now(), new_local_id())
        row = repository.get_project_plan(project_id)
    if row is None:
        raise RuntimeError("作品企划保存后无法读取")
    return ProjectPlanningRead(**row)


def list_canon(project_id: str, query: str | None, status: str | None) -> list[CanonEntryRead]:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        rows = repository.list_canon(project_id, query, status)
    return [CanonEntryRead(**row) for row in rows]


def create_canon(project_id: str, payload: CanonEntryInput) -> CanonEntryRead:
    now = utc_now()
    local_id = new_local_id()
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        repository.insert_canon(project_id, payload.model_dump(mode="json"), local_id, now)
        row = next(item for item in repository.list_canon(project_id, None, None) if item["localId"] == local_id)
    return CanonEntryRead(**row)


def update_canon(local_id: str, payload: CanonEntryInput) -> CanonEntryRead:
    return _update_entity("background_items", local_id, payload, CanonEntryRead)


def delete_canon(local_id: str) -> None:
    _delete_entity("background_items", local_id)


def list_characters(project_id: str, query: str | None, status: str | None) -> list[CharacterRead]:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        rows = repository.list_characters(project_id, query, status)
    return [_character_from_row(row) for row in rows]


def create_character(project_id: str, payload: CharacterInput) -> CharacterRead:
    now = utc_now()
    local_id = new_local_id()
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        repository.insert_character(project_id, payload.model_dump(mode="json"), local_id, now)
        row = next(item for item in repository.list_characters(project_id, None, None) if item["localId"] == local_id)
    return _character_from_row(row)


def update_character(local_id: str, payload: CharacterInput) -> CharacterRead:
    return _update_entity("characters", local_id, payload, CharacterRead)


def delete_character(local_id: str) -> None:
    _delete_entity("characters", local_id)


def list_relationships(project_id: str) -> list[CharacterRelationshipRead]:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        rows = repository.list_relationships(project_id)
    return [CharacterRelationshipRead(**row) for row in rows]


def create_relationship(project_id: str, payload: CharacterRelationshipInput) -> CharacterRelationshipRead:
    now = utc_now()
    local_id = new_local_id()
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        character_ids = {item["localId"] for item in repository.list_characters(project_id, None, None)}
        if payload.fromCharacterId not in character_ids or payload.toCharacterId not in character_ids:
            raise HTTPException(status_code=422, detail="人物关系必须引用当前项目的正式人物")
        repository.insert_relationship(project_id, payload.model_dump(mode="json"), local_id, now)
        row = next(item for item in repository.list_relationships(project_id) if item["localId"] == local_id)
    return CharacterRelationshipRead(**row)


def update_relationship(local_id: str, payload: CharacterRelationshipInput) -> CharacterRelationshipRead:
    return _update_entity("character_relationships", local_id, payload, CharacterRelationshipRead)


def delete_relationship(local_id: str) -> None:
    _delete_entity("character_relationships", local_id)


def list_threads(project_id: str) -> list[StoryThreadRead]:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        rows = repository.list_threads(project_id)
    return [StoryThreadRead(**row) for row in rows]


def create_thread(project_id: str, payload: StoryThreadInput) -> StoryThreadRead:
    now = utc_now()
    local_id = new_local_id()
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        repository.insert_thread(project_id, payload.model_dump(mode="json"), local_id, now)
        row = next(item for item in repository.list_threads(project_id) if item["localId"] == local_id)
    return StoryThreadRead(**row)


def update_thread(local_id: str, payload: StoryThreadInput) -> StoryThreadRead:
    return _update_entity("story_threads", local_id, payload, StoryThreadRead)


def delete_thread(local_id: str) -> None:
    _delete_entity("story_threads", local_id)


def preview_context(project_id: str, payload: ContextPreviewRequest) -> ContextPreviewRead:
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        _require_project(repository, project_id)
        plan = repository.get_project_plan(project_id)
        canon = repository.list_canon(project_id, None, "approved")
        characters = repository.list_characters(project_id, None, "approved")
        character_ids = {str(item["localId"]): str(item["name"]) for item in characters}
        relationships = [item for item in repository.list_relationships(project_id) if item["status"] == "approved"]
        threads = [item for item in repository.list_threads(project_id) if item["status"] in {"planned", "active"}]
        sections, omitted, budget = _compile_sections(
            plan,
            canon,
            characters,
            relationships,
            character_ids,
            threads,
            payload,
        )
        now = utc_now()
        snapshot_id = new_local_id()
        repository.save_snapshot(
            project_id,
            payload.taskType,
            [section.model_dump() for section in sections],
            [ref for section in sections for ref in section.entityRefs],
            sum(section.estimatedTokens for section in sections),
            bool(omitted),
            snapshot_id,
            now,
        )
    return ContextPreviewRead(
        snapshotId=snapshot_id,
        taskType=payload.taskType,
        inputBudget=budget,
        estimatedTokens=sum(section.estimatedTokens for section in sections),
        wasTruncated=bool(omitted),
        sections=sections,
        omitted=omitted,
    )


def _compile_sections(
    plan: dict[str, object] | None,
    canon: list[dict[str, object]],
    characters: list[dict[str, object]],
    relationships: list[dict[str, object]],
    character_ids: dict[str, str],
    threads: list[dict[str, object]],
    payload: ContextPreviewRequest,
) -> tuple[list[ContextSection], list[ContextSection], int]:
    budget = payload.contextWindowTokens - payload.reservedOutputTokens
    if budget < 256:
        raise HTTPException(status_code=422, detail="可用上下文预算不足，无法保留最小项目规则")
    candidates: list[ContextSection] = []
    if plan:
        candidates.append(
            _section("project_plan", "作品企划", _plan_text(plan), [str(plan["localId"])], "固定保留的作品企划")
        )
    for item in canon:
        candidates.append(
            _section("canon", str(item["name"]), _entry_text(item), [str(item["localId"])], "已确认正式设定")
        )
    for item in characters:
        candidates.append(
            _section("character", str(item["name"]), _character_text(item), [str(item["localId"])], "已确认正式人物")
        )
    for item in relationships:
        from_name = character_ids.get(str(item["fromCharacterId"]), "未知人物")
        to_name = character_ids.get(str(item["toCharacterId"]), "未知人物")
        candidates.append(
            _section(
                "character_relationship",
                f"{from_name} · {item['relationshipType']} · {to_name}",
                _relationship_text(item, from_name, to_name),
                [str(item["localId"]), str(item["fromCharacterId"]), str(item["toCharacterId"])],
                "已确认人物关系",
            )
        )
    for item in threads:
        candidates.append(
            _section(
                "story_thread",
                str(item["title"]),
                _thread_text(item),
                [str(item["localId"])],
                "可用故事线",
            )
        )
    if payload.userInstruction:
        candidates.insert(0, _section("instruction", "本次指令", payload.userInstruction, [], "用户本次要求"))
    included: list[ContextSection] = []
    omitted: list[ContextSection] = []
    used = 0
    for section in candidates:
        if used + section.estimatedTokens <= budget:
            included.append(section)
            used += section.estimatedTokens
        else:
            omitted.append(section.model_copy(update={"included": False, "reason": "超过可用输入预算"}))
    return included, omitted, budget


def _section(kind: str, title: str, content: str, refs: list[str], reason: str) -> ContextSection:
    return ContextSection(
        kind=kind,
        title=title,
        content=content,
        entityRefs=refs,
        estimatedTokens=max(1, len(content) // 4),
        included=True,
        reason=reason,
    )


def _plan_text(plan: dict[str, object]) -> str:
    fields = (
        "oneSentenceSummary",
        "sellingPoints",
        "mainConflict",
        "protagonistGoal",
        "antagonistOrObstacle",
        "tone",
        "targetReaders",
        "narrativePerspective",
        "paceNotes",
        "endingDirection",
        "contentProhibitions",
        "extraNotes",
    )
    return "\n".join(f"{field}: {plan.get(field) or ''}" for field in fields if plan.get(field))


def _entry_text(item: dict[str, object]) -> str:
    return "\n".join(
        part
        for part in (
            f"category: {item.get('category') or ''}",
            str(item.get("summary") or ""),
            str(item.get("content") or ""),
        )
        if part.strip()
    )


def _character_text(item: dict[str, object]) -> str:
    aliases = item.get("aliases") or "[]"
    try:
        alias_text = "、".join(json.loads(str(aliases)))
    except (json.JSONDecodeError, TypeError):
        alias_text = str(aliases)
    values = {
        "角色类型": item.get("roleType"),
        "别名": alias_text,
        "概述": item.get("summary"),
        "核心目标": item.get("coreGoal"),
        "内外冲突": item.get("conflict"),
        "成长弧线": item.get("growthArc"),
        "秘密或反转": item.get("secretOrTwist"),
        "补充": item.get("extraNotes"),
    }
    return "\n".join(f"{label}: {value}" for label, value in values.items() if value)


def _relationship_text(item: dict[str, object], from_name: str, to_name: str) -> str:
    description = str(item.get("description") or "").strip()
    text = f"{from_name} 对 {to_name} 的关系：{item.get('relationshipType') or ''}"
    return f"{text}\n{description}" if description else text


def _thread_text(item: dict[str, object]) -> str:
    return "\n".join(
        (
            f"类型: {item.get('type') or ''}",
            f"状态: {item.get('status') or ''}",
            str(item.get("description") or ""),
        )
    ).strip()


def _update_entity(
    table: str,
    local_id: str,
    payload: object,
    model: type[CanonEntryRead] | type[CharacterRead] | type[CharacterRelationshipRead] | type[StoryThreadRead],
):
    with get_connection() as connection:
        repository = MemoryRepository(connection)
        if not repository.update_entity(table, local_id, payload.model_dump(mode="json"), utc_now()):
            raise HTTPException(status_code=404, detail="正式条目不存在或已归档")
        row = connection.execute(f"SELECT * FROM {table} WHERE localId = ?", (local_id,)).fetchone()
    if row is None:
        raise RuntimeError("正式条目更新后无法读取")
    value = dict(row)
    if model is CharacterRead:
        return _character_from_row(value)
    return model(**value)


def _delete_entity(table: str, local_id: str) -> None:
    with get_connection() as connection:
        if not MemoryRepository(connection).delete_entity(table, local_id):
            raise HTTPException(status_code=404, detail="正式条目不存在")


def _character_from_row(row: dict[str, object]) -> CharacterRead:
    aliases = row.get("aliases") or "[]"
    return CharacterRead(**{**row, "aliases": json.loads(str(aliases))})


def _changes(payload: ProjectPlanningUpdate) -> dict[str, object]:
    return {
        key: value.strip() if isinstance(value, str) else value
        for key, value in payload.model_dump(exclude_unset=True).items()
    }


def _require_project(repository: MemoryRepository, project_id: str) -> None:
    if not repository.project_exists(project_id):
        raise HTTPException(status_code=404, detail="项目不存在或已归档")
