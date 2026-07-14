from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from backend.app.schemas.generation import GenerationEvent
from backend.app.schemas.writing import (
    ChapterGenerationRequest,
    ChapterRead,
    ChapterRevisionRead,
    DraftUpdate,
    MemoryCandidateRead,
)
from backend.app.services import generation_service, writing_service
from backend.app.workflows.chapter_draft import ChapterDraftWorkflow

router = APIRouter(prefix="/api/v1", tags=["writing"])


@router.get("/projects/{project_id}/chapters", response_model=list[ChapterRead])
def list_chapters(project_id: str, stageId: str | None = None) -> list[ChapterRead]:
    return writing_service.list_chapters(project_id, stageId)


@router.get("/chapters/{chapter_id}/revisions", response_model=list[ChapterRevisionRead])
def list_revisions(chapter_id: str) -> list[ChapterRevisionRead]:
    return writing_service.list_revisions(chapter_id)


@router.put("/chapters/{chapter_id}/draft", response_model=ChapterRevisionRead)
def save_draft(chapter_id: str, payload: DraftUpdate) -> ChapterRevisionRead:
    return writing_service.save_draft(chapter_id, payload)


@router.post("/chapters/{chapter_id}/revisions/{revision_id}/restore", response_model=ChapterRevisionRead)
def restore_revision(chapter_id: str, revision_id: str) -> ChapterRevisionRead:
    return writing_service.restore_revision(chapter_id, revision_id)


@router.post("/chapters/{chapter_id}/approve", response_model=ChapterRead)
def approve_chapter(chapter_id: str) -> ChapterRead:
    return writing_service.approve_chapter(chapter_id)


@router.get("/chapters/{chapter_id}/memory-candidates", response_model=list[MemoryCandidateRead])
def list_candidates(chapter_id: str) -> list[MemoryCandidateRead]:
    return writing_service.list_candidates(chapter_id)


@router.post("/chapter-memory-candidates/{candidate_id}/accept", response_model=MemoryCandidateRead)
def accept_candidate(candidate_id: str) -> MemoryCandidateRead:
    return writing_service.review_candidate(candidate_id, True)


@router.post("/chapter-memory-candidates/{candidate_id}/reject", response_model=MemoryCandidateRead)
def reject_candidate(candidate_id: str) -> MemoryCandidateRead:
    return writing_service.review_candidate(candidate_id, False)


@router.post("/chapters/{chapter_id}/generate")
def generate_chapter(chapter_id: str, payload: ChapterGenerationRequest) -> StreamingResponse:
    started = writing_service.start_generation(chapter_id, payload)
    return _stream_response(ChapterDraftWorkflow().stream(started.job_id))


@router.post("/chapter-generation-jobs/{job_id}/cancel")
def cancel_generation(job_id: str):
    return generation_service.request_cancel(job_id)


def _stream_response(events: AsyncIterator[GenerationEvent]) -> StreamingResponse:
    async def encode_events():
        async for event in events:
            yield event.to_sse()

    return StreamingResponse(encode_events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
