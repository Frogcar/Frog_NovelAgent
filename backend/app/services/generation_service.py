import json
from dataclasses import dataclass

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.generation_repository import GenerationRepository
from backend.app.schemas.conversation import CancelJobRead, GenerationJobRead, MessageRead, SendMessageRequest
from backend.app.services.common import new_local_id, utc_now
from backend.app.services.conversation_service import message_from_row


@dataclass(frozen=True)
class ConversationReplyStart:
    job_id: str
    source_message: MessageRead


def start_conversation_reply(conversation_id: str, payload: SendMessageRequest) -> ConversationReplyStart:
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="消息内容不能为空")
    now = utc_now()
    message_id = new_local_id()
    job_id = new_local_id()
    with get_connection() as connection:
        conversations = ConversationRepository(connection)
        conversation = conversations.get_active(conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="创作会话不存在或已归档")
        project_id = str(conversation["projectId"])
        if conversations.get_ready_model(project_id) is None:
            raise HTTPException(status_code=422, detail="项目默认模型尚未通过连接测试")
        conversations.insert_message(
            (
                message_id,
                now,
                now,
                project_id,
                conversation_id,
                "user",
                content,
                "completed",
                None,
                None,
                None,
            )
        )
        input_summary = json.dumps(
            {"conversationId": conversation_id, "sourceMessageId": message_id},
            ensure_ascii=False,
        )
        GenerationRepository(connection).insert_job(
            (job_id, now, now, project_id, input_summary, conversation_id, message_id)
        )
        conversations.touch(conversation_id, now)
        source_row = conversations.get_message(message_id, conversation_id)
    if source_row is None:
        raise RuntimeError("作者消息创建后无法读取")
    return ConversationReplyStart(job_id=job_id, source_message=message_from_row(source_row))


def list_generation_jobs(conversation_id: str, limit: int = 50) -> list[GenerationJobRead]:
    with get_connection() as connection:
        conversations = ConversationRepository(connection)
        if conversations.get_active(conversation_id) is None:
            raise HTTPException(status_code=404, detail="创作会话不存在或已归档")
        rows = GenerationRepository(connection).list_for_conversation(conversation_id, limit)
    return [_job_from_row(row) for row in rows]


def get_generation_job(job_id: str) -> GenerationJobRead:
    with get_connection() as connection:
        row = GenerationRepository(connection).get(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="生成任务不存在")
    return _job_from_row(row)


def request_cancel(job_id: str) -> CancelJobRead:
    with get_connection() as connection:
        repository = GenerationRepository(connection)
        row = repository.get(job_id)
        if row is None:
            raise HTTPException(status_code=404, detail="生成任务不存在")
        requested = repository.request_cancel(job_id, utc_now())
    if not requested:
        raise HTTPException(status_code=409, detail="生成任务已结束，无法取消")
    return CancelJobRead(jobId=job_id, cancelRequested=True)


def prepare_retry(job_id: str) -> None:
    with get_connection() as connection:
        generations = GenerationRepository(connection)
        row = generations.get(job_id)
        if row is None:
            raise HTTPException(status_code=404, detail="生成任务不存在")
        source_id = str(row.get("sourceMessageId") or "")
        conversation_id = str(row.get("conversationId") or "")
        if not source_id or ConversationRepository(connection).get_message(source_id, conversation_id) is None:
            raise HTTPException(status_code=422, detail="原作者消息不存在，无法重试")
        if not generations.reset_for_retry(job_id, utc_now()):
            raise HTTPException(status_code=409, detail="只有失败、取消或中断的任务可以重试")


def recover_interrupted_jobs() -> tuple[int, int]:
    with get_connection() as connection:
        return GenerationRepository(connection).interrupt_active(utc_now())


def _job_from_row(row: dict[str, object]) -> GenerationJobRead:
    return GenerationJobRead(**{**row, "cancelRequested": bool(row.get("cancelRequested"))})
