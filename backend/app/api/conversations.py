from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Query, Response
from fastapi.responses import StreamingResponse

from backend.app.schemas.conversation import (
    CancelJobRead,
    ConversationCreate,
    ConversationRead,
    ConversationUpdate,
    GenerationJobRead,
    MessageRead,
    MessageUpdate,
    SendMessageRequest,
)
from backend.app.schemas.generation import GenerationEvent
from backend.app.services import conversation_service, generation_service
from backend.app.workflows.conversation_reply import ConversationReplyWorkflow

router = APIRouter(prefix="/api/v1", tags=["conversations"])


@router.get("/projects/{project_id}/conversations", response_model=list[ConversationRead])
def list_conversations(project_id: str) -> list[ConversationRead]:
    return conversation_service.list_conversations(project_id)


@router.post("/projects/{project_id}/conversations", response_model=ConversationRead, status_code=201)
def create_conversation(project_id: str, payload: ConversationCreate) -> ConversationRead:
    return conversation_service.create_conversation(project_id, payload)


@router.get("/stages/{stage_id}/conversations", response_model=list[ConversationRead])
def list_stage_conversations(stage_id: str) -> list[ConversationRead]:
    return conversation_service.list_stage_conversations(stage_id)


@router.post("/stages/{stage_id}/conversations", response_model=ConversationRead, status_code=201)
def create_stage_conversation(stage_id: str, payload: ConversationCreate) -> ConversationRead:
    return conversation_service.create_stage_conversation(stage_id, payload)


@router.get("/conversations/{conversation_id}", response_model=ConversationRead)
def get_conversation(conversation_id: str) -> ConversationRead:
    return conversation_service.get_conversation(conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationRead)
def update_conversation(conversation_id: str, payload: ConversationUpdate) -> ConversationRead:
    return conversation_service.update_conversation(conversation_id, payload)


@router.delete("/conversations/{conversation_id}", status_code=204)
def archive_conversation(conversation_id: str) -> Response:
    conversation_service.archive_conversation(conversation_id)
    return Response(status_code=204)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageRead])
def list_messages(
    conversation_id: str,
    limit: Annotated[int, Query(ge=1, le=200)] = 200,
    before: str | None = None,
) -> list[MessageRead]:
    return conversation_service.list_messages(conversation_id, limit, before)


@router.patch("/conversations/{conversation_id}/messages/{message_id}", response_model=MessageRead)
def update_message(conversation_id: str, message_id: str, payload: MessageUpdate) -> MessageRead:
    return conversation_service.update_message(conversation_id, message_id, payload)


@router.delete("/conversations/{conversation_id}/messages/{message_id}", status_code=204)
def archive_message(conversation_id: str, message_id: str) -> Response:
    conversation_service.archive_message(conversation_id, message_id)
    return Response(status_code=204)


@router.post("/conversations/{conversation_id}/reply")
def stream_reply(conversation_id: str, payload: SendMessageRequest) -> StreamingResponse:
    started = generation_service.start_conversation_reply(conversation_id, payload)
    workflow = ConversationReplyWorkflow()
    return _stream_response(workflow.stream(started.job_id, source_message=started.source_message))


@router.get("/conversations/{conversation_id}/generation-jobs", response_model=list[GenerationJobRead])
def list_generation_jobs(
    conversation_id: str,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[GenerationJobRead]:
    return generation_service.list_generation_jobs(conversation_id, limit)


@router.get("/generation-jobs/{job_id}", response_model=GenerationJobRead)
def get_generation_job(job_id: str) -> GenerationJobRead:
    return generation_service.get_generation_job(job_id)


@router.post("/generation-jobs/{job_id}/cancel", response_model=CancelJobRead)
def cancel_generation_job(job_id: str) -> CancelJobRead:
    return generation_service.request_cancel(job_id)


@router.post("/generation-jobs/{job_id}/retry")
def retry_generation_job(job_id: str) -> StreamingResponse:
    generation_service.prepare_retry(job_id)
    return _stream_response(ConversationReplyWorkflow().stream(job_id, is_retry=True))


def _stream_response(events: AsyncIterator[GenerationEvent]) -> StreamingResponse:
    async def encode_events():
        async for event in events:
            yield event.to_sse()

    return StreamingResponse(
        encode_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
