import json

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.prompts.conversation_extraction import build_extraction_request
from backend.app.providers import ProviderConfig, ProviderError, create_provider
from backend.app.providers.types import TextGenerationRequest
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.extraction_repository import ExtractionRepository
from backend.app.schemas.extraction import (
    PROJECT_PLAN_FIELDS,
    AcceptExtractedItems,
    ExtractedItemRead,
    ExtractedItemStatus,
    ExtractedItemUpdate,
    ExtractedTargetType,
    ExtractionCreate,
    ExtractionResult,
    ProjectPlanningRead,
)
from backend.app.security.secrets import get_secret_store
from backend.app.services.common import new_local_id, utc_now
from backend.app.services.extraction_response_parser import parse_extraction_response, resolve_project_plan_field


async def create_extraction(project_id: str, payload: ExtractionCreate) -> list[ExtractedItemRead]:
    source_messages = _load_source_messages(project_id, payload.conversationIds)
    model = _load_ready_model(project_id)
    schema = ExtractionResult.model_json_schema()
    messages, temperature = build_extraction_request(
        payload.extractionType,
        source_messages,
        schema,
        temperature=float(model.get("temperature") or 0.3),
    )
    provider = _create_provider(model)
    request = TextGenerationRequest(messages=messages, temperature=temperature)
    try:
        response = await provider.generate_text(request)
        result = parse_extraction_response(response.text)
    except ProviderError:
        raise
    except (ValueError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=422, detail="模型返回的提炼结果无法通过结构校验，请重试。") from error

    now = utc_now()
    source_pairs = [(str(message["conversationId"]), str(message["localId"])) for message in source_messages]
    with get_connection() as connection:
        conversations = ConversationRepository(connection)
        if not conversations.project_exists(project_id):
            raise HTTPException(status_code=404, detail="项目不存在或已归档")
        repository = ExtractionRepository(connection)
        ids: list[str] = []
        for candidate in result.candidates:
            item_id = new_local_id()
            ids.append(item_id)
            repository.insert_item(
                (
                    item_id,
                    now,
                    now,
                    project_id,
                    None,
                    candidate.targetType.value,
                    candidate.title,
                    candidate.category,
                    candidate.summary,
                    candidate.content,
                    json.dumps(candidate.structuredPayload, ensure_ascii=False),
                )
            )
            repository.insert_sources(item_id, source_pairs, now)
        rows = repository.list_items_for_ids(ids)
    return [_item_from_row(row) for row in rows]


async def create_stage_extraction(stage_id: str, payload: ExtractionCreate) -> list[ExtractedItemRead]:
    if payload.extractionType != "stage_background":
        raise HTTPException(status_code=422, detail="阶段对话只能提炼阶段背景")
    project_id = _stage_project_id(stage_id)
    source_messages = _load_stage_source_messages(project_id, stage_id, payload.conversationIds)
    model = _load_ready_model(project_id)
    messages, temperature = build_extraction_request(
        payload.extractionType,
        source_messages,
        ExtractionResult.model_json_schema(),
        temperature=float(model.get("temperature") or 0.3),
    )
    try:
        response = await _create_provider(model).generate_text(
            TextGenerationRequest(messages=messages, temperature=temperature)
        )
        result = parse_extraction_response(response.text)
    except ProviderError:
        raise
    except (ValueError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=422, detail="模型返回的阶段背景无法通过结构校验，请重试") from error
    allowed_categories = {"worldview", "rule", "foreshadowing", "character", "style", "note"}
    if any(
        candidate.targetType != ExtractedTargetType.BACKGROUND_ITEM or candidate.category not in allowed_categories
        for candidate in result.candidates
    ):
        raise HTTPException(status_code=422, detail="模型返回了阶段背景以外的内容，未写入任何数据")

    now = utc_now()
    source_pairs = [(str(message["conversationId"]), str(message["localId"])) for message in source_messages]
    with get_connection() as connection:
        repository = ExtractionRepository(connection)
        ids: list[str] = []
        for candidate in result.candidates:
            item_id = new_local_id()
            ids.append(item_id)
            repository.insert_item(
                (
                    item_id,
                    now,
                    now,
                    project_id,
                    stage_id,
                    candidate.targetType.value,
                    candidate.title,
                    candidate.category,
                    candidate.summary,
                    candidate.content,
                    json.dumps(candidate.structuredPayload, ensure_ascii=False),
                )
            )
            repository.insert_sources(item_id, source_pairs, now)
        rows = repository.list_items_for_ids(ids)
    return [_item_from_row(row) for row in rows]


def list_extracted_items(project_id: str, status: ExtractedItemStatus | None = None) -> list[ExtractedItemRead]:
    with get_connection() as connection:
        repository = ExtractionRepository(connection)
        rows = repository.list_items(project_id, status.value if status else None)
    return [_item_from_row(row) for row in rows]


def list_stage_extracted_items(stage_id: str, status: ExtractedItemStatus | None = None) -> list[ExtractedItemRead]:
    _stage_project_id(stage_id)
    with get_connection() as connection:
        rows = ExtractionRepository(connection).list_stage_items(stage_id, status.value if status else None)
    return [_item_from_row(row) for row in rows]


def update_extracted_item(item_id: str, payload: ExtractedItemUpdate) -> ExtractedItemRead:
    changes = {
        key: value.strip() if isinstance(value, str) else value
        for key, value in payload.model_dump(exclude_unset=True).items()
    }
    with get_connection() as connection:
        repository = ExtractionRepository(connection)
        if not repository.update_pending(item_id, changes, utc_now()):
            raise HTTPException(status_code=409, detail="只有待确认候选可以编辑")
        row = repository.get_item(item_id)
    if row is None:
        raise RuntimeError("候选编辑后无法读取")
    return _item_from_row(row)


def reject_extracted_item(item_id: str) -> ExtractedItemRead:
    with get_connection() as connection:
        repository = ExtractionRepository(connection)
        row = repository.get_item(item_id)
        if row is None:
            raise HTTPException(status_code=404, detail="提炼候选不存在")
        if row["status"] == ExtractedItemStatus.ACCEPTED.value:
            raise HTTPException(status_code=409, detail="已接受候选不能拒绝")
        if row["status"] == ExtractedItemStatus.PENDING.value:
            repository.mark_reviewed(item_id, ExtractedItemStatus.REJECTED.value, None, utc_now())
        updated = repository.get_item(item_id)
    if updated is None:
        raise RuntimeError("候选拒绝后无法读取")
    return _item_from_row(updated)


def accept_extracted_items(project_id: str, payload: AcceptExtractedItems) -> list[ExtractedItemRead]:
    now = utc_now()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        repository = ExtractionRepository(connection)
        rows = {str(row["localId"]): row for row in repository.list_items_for_ids(payload.extractedItemIds)}
        if set(payload.extractedItemIds) != set(rows):
            raise HTTPException(status_code=404, detail="存在已删除的提炼候选")
        accepted: list[str] = []
        for item_id in payload.extractedItemIds:
            item = rows[item_id]
            if str(item["projectId"]) != project_id:
                raise HTTPException(status_code=404, detail="候选不属于当前项目")
            if item["status"] == ExtractedItemStatus.REJECTED.value:
                raise HTTPException(status_code=409, detail="已拒绝候选不能接受")
            if item["status"] == ExtractedItemStatus.ACCEPTED.value:
                accepted.append(item_id)
                continue
            target_id = _write_formal_target(repository, project_id, item, now)
            repository.mark_reviewed(item_id, ExtractedItemStatus.ACCEPTED.value, target_id, now)
            accepted.append(item_id)
        updated = repository.list_items_for_ids(accepted)
    return [_item_from_row(row) for row in updated]


def accept_stage_extracted_items(stage_id: str, payload: AcceptExtractedItems) -> list[ExtractedItemRead]:
    project_id = _stage_project_id(stage_id)
    now = utc_now()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        repository = ExtractionRepository(connection)
        rows = {str(row["localId"]): row for row in repository.list_items_for_ids(payload.extractedItemIds)}
        if set(payload.extractedItemIds) != set(rows):
            raise HTTPException(status_code=404, detail="存在已删除的阶段背景候选")
        for item_id in payload.extractedItemIds:
            item = rows[item_id]
            if str(item.get("stageId") or "") != stage_id:
                raise HTTPException(status_code=404, detail="候选不属于当前阶段")
            if item["status"] == ExtractedItemStatus.REJECTED.value:
                raise HTTPException(status_code=409, detail="已拒绝候选不能接受")
            if item["status"] == ExtractedItemStatus.ACCEPTED.value:
                continue
            if item["targetType"] != ExtractedTargetType.BACKGROUND_ITEM.value:
                raise HTTPException(status_code=422, detail="阶段候选只能写入背景")
            target_id = repository.insert_background_item(project_id, item, item_id, now, stage_id=stage_id)
            repository.mark_reviewed(item_id, ExtractedItemStatus.ACCEPTED.value, target_id, now)
        updated = repository.list_items_for_ids(payload.extractedItemIds)
    return [_item_from_row(row) for row in updated]


def get_project_planning(project_id: str) -> ProjectPlanningRead | None:
    with get_connection() as connection:
        row = ExtractionRepository(connection).get_project_plan(project_id)
    return ProjectPlanningRead(**row) if row else None


def _load_source_messages(project_id: str, conversation_ids: list[str]) -> list[dict[str, object]]:
    with get_connection() as connection:
        conversations = ConversationRepository(connection)
        messages: list[dict[str, object]] = []
        for conversation_id in dict.fromkeys(conversation_ids):
            conversation = conversations.get_active(conversation_id, project_id)
            if conversation is None or conversation.get("stageId") is not None:
                raise HTTPException(status_code=404, detail="选择的会话不存在或不属于当前项目")
            messages.extend(conversations.list_messages(conversation_id, limit=200))
    completed = [message for message in messages if message.get("status") == "completed"]
    if not completed:
        raise HTTPException(status_code=422, detail="选择的会话没有可提炼的完整消息")
    return completed[-100:]


def _load_stage_source_messages(project_id: str, stage_id: str, conversation_ids: list[str]) -> list[dict[str, object]]:
    with get_connection() as connection:
        conversations = ConversationRepository(connection)
        messages: list[dict[str, object]] = []
        for conversation_id in dict.fromkeys(conversation_ids):
            conversation = conversations.get_active(conversation_id, project_id)
            if conversation is None or str(conversation.get("stageId") or "") != stage_id:
                raise HTTPException(status_code=404, detail="选择的对话不属于当前阶段")
            messages.extend(conversations.list_messages(conversation_id, limit=200))
    completed = [message for message in messages if message.get("status") == "completed"]
    if not completed:
        raise HTTPException(status_code=422, detail="选择的阶段对话没有可提炼的完整消息")
    return completed[-100:]


def _stage_project_id(stage_id: str) -> str:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT projectId FROM stages WHERE localId = ? AND deletedAt IS NULL AND status <> 'archived'",
            (stage_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="阶段不存在或已归档")
    return str(row[0])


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


def _extract_json(text: str) -> dict[str, object]:
    value = text.strip()
    if value.startswith("```"):
        value = value.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise ValueError("提炼结果不是对象")
    return parsed


def _write_formal_target(repository: ExtractionRepository, project_id: str, item: dict[str, object], now: str) -> str:
    target_type = ExtractedTargetType(str(item["targetType"]))
    if target_type == ExtractedTargetType.PROJECT_PLAN:
        payload = _payload(item)
        field = resolve_project_plan_field(payload)
        if field not in PROJECT_PLAN_FIELDS:
            raise HTTPException(status_code=422, detail="作品企划候选字段无效")
        return repository.upsert_project_plan(
            project_id,
            field,
            item["content"] or item["summary"] or payload.get(field, ""),
            str(item["localId"]),
            now,
        )
    if target_type == ExtractedTargetType.BACKGROUND_ITEM:
        return repository.insert_background_item(project_id, item, str(item["localId"]), now)
    if target_type == ExtractedTargetType.CHARACTER:
        return repository.insert_character(project_id, item, str(item["localId"]), now)
    if target_type == ExtractedTargetType.STORY_THREAD:
        return repository.insert_story_thread(project_id, item, str(item["localId"]), now)
    if target_type == ExtractedTargetType.STAGE:
        try:
            return repository.insert_stage(project_id, item, str(item["localId"]), now)
        except (ValueError, TypeError) as error:
            raise HTTPException(status_code=422, detail="阶段候选字段无效") from error
    raise HTTPException(status_code=422, detail="无法识别的提炼目标")


def _item_from_row(row: dict[str, object]) -> ExtractedItemRead:
    return ExtractedItemRead(
        **{
            **row,
            "structuredPayload": _payload(row),
            "sourceConversationIds": _split_ids(row.get("sourceConversationIds")),
            "sourceMessageIds": _split_ids(row.get("sourceMessageIds")),
        }
    )


def _payload(row: dict[str, object]) -> dict[str, str]:
    try:
        value = json.loads(str(row.get("structuredPayload") or "{}"))
    except json.JSONDecodeError:
        return {}
    return {str(key): str(item) for key, item in value.items()} if isinstance(value, dict) else {}


def _split_ids(value: object) -> list[str]:
    return [item for item in str(value or "").split(",") if item]
