import json

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    ConversationUpdate,
    MessageRead,
    MessageUpdate,
)
from backend.app.services.common import new_local_id, utc_now


def list_conversations(project_id: str) -> list[ConversationRead]:
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        _require_project(repository, project_id)
        rows = repository.list(project_id)
    return [_conversation_from_row(row) for row in rows]


def list_stage_conversations(stage_id: str) -> list[ConversationRead]:
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        project_id = _stage_project_id(connection, stage_id)
        rows = repository.list(project_id, stage_id)
    return [_conversation_from_row(row) for row in rows]


def create_conversation(project_id: str, payload: ConversationCreate) -> ConversationRead:
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="会话标题不能为空")
    now = utc_now()
    conversation_id = new_local_id()
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        _require_project(repository, project_id)
        repository.insert((conversation_id, now, now, project_id, None, payload.category.value, title))
        row = repository.get_active(conversation_id, project_id)
    if row is None:
        raise RuntimeError("会话创建后无法读取")
    return _conversation_from_row(row)


def create_stage_conversation(stage_id: str, payload: ConversationCreate) -> ConversationRead:
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="会话标题不能为空")
    now = utc_now()
    conversation_id = new_local_id()
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        project_id = _stage_project_id(connection, stage_id)
        repository.insert((conversation_id, now, now, project_id, stage_id, payload.category.value, title))
        row = repository.get_active(conversation_id, project_id)
    if row is None:
        raise RuntimeError("阶段会话创建后无法读取")
    return _conversation_from_row(row)


def get_conversation(conversation_id: str) -> ConversationRead:
    with get_connection() as connection:
        row = ConversationRepository(connection).get_active(conversation_id)
    if row is None:
        raise HTTPException(status_code=404, detail="创作会话不存在或已归档")
    return _conversation_from_row(row)


def update_conversation(conversation_id: str, payload: ConversationUpdate) -> ConversationRead:
    changes = payload.model_dump(exclude_unset=True)
    if isinstance(changes.get("title"), str):
        changes["title"] = str(changes["title"]).strip()
        if not changes["title"]:
            raise HTTPException(status_code=422, detail="会话标题不能为空")
    category = changes.get("category")
    if category is not None:
        changes["category"] = category.value
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        if repository.get_active(conversation_id) is None:
            raise HTTPException(status_code=404, detail="创作会话不存在或已归档")
        if changes:
            repository.update(conversation_id, changes, utc_now())
        row = repository.get_active(conversation_id)
    if row is None:
        raise RuntimeError("会话更新后无法读取")
    return _conversation_from_row(row)


def archive_conversation(conversation_id: str) -> None:
    with get_connection() as connection:
        if not ConversationRepository(connection).archive(conversation_id, utc_now()):
            raise HTTPException(status_code=404, detail="创作会话不存在或已归档")


def list_messages(conversation_id: str, limit: int = 200, before: str | None = None) -> list[MessageRead]:
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        if repository.get_active(conversation_id) is None:
            raise HTTPException(status_code=404, detail="创作会话不存在或已归档")
        rows = repository.list_messages(conversation_id, limit=limit, before=before)
    return [_message_from_row(row) for row in rows]


def update_message(conversation_id: str, message_id: str, payload: MessageUpdate) -> MessageRead:
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="消息内容不能为空")
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        row = repository.get_message(message_id, conversation_id)
        if row is None:
            raise HTTPException(status_code=404, detail="消息不存在或已删除")
        if row.get("role") != "user":
            raise HTTPException(status_code=422, detail="只能编辑作者消息")
        updated_at = utc_now()
        repository.update_user_message(message_id, content, updated_at)
        repository.touch(conversation_id, updated_at)
        updated = repository.get_message(message_id, conversation_id)
    if updated is None:
        raise RuntimeError("消息更新后无法读取")
    return _message_from_row(updated)


def archive_message(conversation_id: str, message_id: str) -> None:
    with get_connection() as connection:
        repository = ConversationRepository(connection)
        if repository.get_message(message_id, conversation_id) is None:
            raise HTTPException(status_code=404, detail="消息不存在或已删除")
        archived_at = utc_now()
        if not repository.archive_message(message_id, archived_at):
            raise HTTPException(status_code=404, detail="消息不存在或已删除")
        repository.touch(conversation_id, archived_at)


def message_from_row(row: dict[str, object]) -> MessageRead:
    return _message_from_row(row)


def _conversation_from_row(row: dict[str, object]) -> ConversationRead:
    return ConversationRead(
        **{
            **row,
            "messageCount": int(row.get("messageCount") or 0),
        }
    )


def _message_from_row(row: dict[str, object]) -> MessageRead:
    raw_usage = row.get("tokenUsage")
    try:
        usage = json.loads(str(raw_usage)) if raw_usage else None
    except json.JSONDecodeError:
        usage = None
    if not isinstance(usage, dict):
        usage = None
    return MessageRead(**{**row, "tokenUsage": usage})


def _require_project(repository: ConversationRepository, project_id: str) -> None:
    if not repository.project_exists(project_id):
        raise HTTPException(status_code=404, detail="项目不存在或已归档")


def _stage_project_id(connection, stage_id: str) -> str:
    row = connection.execute(
        "SELECT projectId FROM stages WHERE localId = ? AND deletedAt IS NULL AND status <> 'archived'",
        (stage_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="阶段不存在或已归档")
    return str(row["projectId"])
