from enum import StrEnum

from pydantic import BaseModel, Field

from backend.app.schemas.skill import SkillUsageRead


class ChapterStatus(StrEnum):
    PLANNED = "planned"
    GENERATING = "generating"
    DRAFT = "draft"
    REVIEWING = "reviewing"
    APPROVED = "approved"


class RevisionOrigin(StrEnum):
    GENERATED = "generated"
    MANUAL = "manual"
    RESTORED = "restored"


class ChapterRevisionRead(BaseModel):
    localId: str
    chapterId: str
    revisionNumber: int
    content: str
    summary: str
    origin: RevisionOrigin
    generationRunId: str | None
    parentRevisionId: str | None
    wordCount: int
    createdAt: str
    updatedAt: str
    usedSkills: list[SkillUsageRead] = Field(default_factory=list)


class ChapterRead(BaseModel):
    localId: str
    projectId: str
    chapterPlanId: str | None
    chapterNumber: int
    title: str
    status: ChapterStatus
    currentRevisionId: str | None
    approvedRevisionId: str | None
    currentRevision: ChapterRevisionRead | None = None


class DraftUpdate(BaseModel):
    content: str = Field(max_length=500_000)
    summary: str = Field(default="", max_length=8_000)


class ChapterGenerationRequest(BaseModel):
    instruction: str = Field(default="", max_length=4_000)
    selectedSkillIds: list[str] = Field(default_factory=list, max_length=5)


class MemoryCandidateStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class MemoryCandidateRead(BaseModel):
    localId: str
    projectId: str
    chapterId: str
    sourceRevisionId: str
    kind: str
    title: str
    content: str
    structuredPayload: dict[str, object]
    status: MemoryCandidateStatus
    acceptedTargetId: str | None
    reviewedAt: str | None
    createdAt: str
