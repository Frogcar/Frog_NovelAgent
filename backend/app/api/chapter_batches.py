from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from backend.app.schemas.chapter_batch import ChapterBatchCreate, ChapterBatchRead
from backend.app.schemas.generation import GenerationEvent
from backend.app.services import chapter_batch_service
from backend.app.workflows.chapter_batch import ChapterBatchWorkflow

router = APIRouter(prefix="/api/v1", tags=["chapter-batches"])


@router.get("/projects/{project_id}/chapter-batches", response_model=list[ChapterBatchRead])
def list_batches(project_id: str) -> list[ChapterBatchRead]:
    return chapter_batch_service.list_batches(project_id)


@router.post("/projects/{project_id}/chapter-batches", response_model=ChapterBatchRead, status_code=201)
def create_batch(project_id: str, payload: ChapterBatchCreate) -> ChapterBatchRead:
    return chapter_batch_service.create_batch(project_id, payload)


@router.get("/chapter-batches/{batch_id}", response_model=ChapterBatchRead)
def get_batch(batch_id: str) -> ChapterBatchRead:
    return chapter_batch_service.get_batch(batch_id)


@router.post("/chapter-batches/{batch_id}/run")
def run_batch(batch_id: str) -> StreamingResponse:
    chapter_batch_service.get_batch(batch_id)
    return _stream_response(ChapterBatchWorkflow().stream(batch_id))


@router.post("/chapter-batches/{batch_id}/retry")
def retry_batch(batch_id: str) -> StreamingResponse:
    chapter_batch_service.prepare_retry(batch_id)
    return _stream_response(ChapterBatchWorkflow().stream(batch_id))


@router.post("/chapter-batches/{batch_id}/skip")
def skip_failed_chapter(batch_id: str) -> StreamingResponse:
    chapter_batch_service.prepare_skip(batch_id)
    return _stream_response(ChapterBatchWorkflow().stream(batch_id))


@router.post("/chapter-batches/{batch_id}/cancel", response_model=ChapterBatchRead)
def cancel_batch(batch_id: str) -> ChapterBatchRead:
    return chapter_batch_service.request_cancel(batch_id)


def _stream_response(events: AsyncIterator[GenerationEvent]) -> StreamingResponse:
    async def encode_events():
        async for event in events:
            yield event.to_sse()

    return StreamingResponse(
        encode_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
