from enum import StrEnum

from pydantic import BaseModel, Field


class StageStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class StageCreate(BaseModel):
    stageNumber: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=4_000)
    coreTask: str = Field(default="", max_length=2_000)
    expectedChapterCount: int = Field(default=0, ge=0, le=1_000)
    transitionFrom: str = Field(default="", max_length=2_000)
    transitionTo: str = Field(default="", max_length=2_000)
    status: StageStatus = StageStatus.DRAFT


class StageUpdate(BaseModel):
    stageNumber: int | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = Field(default=None, max_length=4_000)
    coreTask: str | None = Field(default=None, max_length=2_000)
    expectedChapterCount: int | None = Field(default=None, ge=0, le=1_000)
    transitionFrom: str | None = Field(default=None, max_length=2_000)
    transitionTo: str | None = Field(default=None, max_length=2_000)
    status: StageStatus | None = None


class StageRead(BaseModel):
    localId: str
    projectId: str
    stageNumber: int
    name: str
    summary: str
    coreTask: str
    expectedChapterCount: int
    transitionFrom: str
    transitionTo: str
    status: StageStatus
    sourceType: str
    sourceId: str | None
    contextSnapshotId: str | None
    generationRunId: str | None
    conversationCount: int
    backgroundCount: int
    planningReady: bool
    plannedChapterCount: int
    draftedChapterCount: int
    createdAt: str
    updatedAt: str
    deletedAt: str | None
