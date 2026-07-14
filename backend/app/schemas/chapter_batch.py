from enum import StrEnum

from pydantic import BaseModel, Field


class ChapterBatchStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ChapterBatchItemStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class ChapterBatchCreate(BaseModel):
    chapterIds: list[str] = Field(min_length=1, max_length=50)
    instruction: str = Field(default="", max_length=4_000)
    selectedSkillIds: list[str] = Field(default_factory=list, max_length=5)


class ChapterBatchItemRead(BaseModel):
    localId: str
    chapterId: str
    chapterNumber: int
    chapterTitle: str
    position: int
    status: ChapterBatchItemStatus
    generationJobId: str | None
    revisionId: str | None
    errorSummary: str | None
    startedAt: str | None
    finishedAt: str | None


class ChapterBatchRead(BaseModel):
    localId: str
    projectId: str
    status: ChapterBatchStatus
    instruction: str
    selectedSkillIds: list[str]
    currentItemId: str | None
    currentChildJobId: str | None
    cancelRequested: bool
    completedCount: int
    skippedCount: int
    totalCount: int
    errorSummary: str | None
    startedAt: str | None
    finishedAt: str | None
    createdAt: str
    updatedAt: str
    items: list[ChapterBatchItemRead]
