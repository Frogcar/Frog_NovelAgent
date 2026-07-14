from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class ExtractionType(StrEnum):
    PROJECT_PLANNING = "project_planning"
    SETTINGS = "settings"
    CHARACTERS = "characters"
    STAGE_BACKGROUND = "stage_background"
    PROJECT_WORKSPACE = "project_workspace"


class ExtractedItemStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class ExtractedTargetType(StrEnum):
    PROJECT_PLAN = "project_plan"
    BACKGROUND_ITEM = "background_item"
    CHARACTER = "character"
    STORY_THREAD = "story_thread"
    STAGE = "stage"


class ExtractionCreate(BaseModel):
    conversationIds: list[str] = Field(min_length=1, max_length=20)
    extractionType: ExtractionType


class ExtractedItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=80)
    summary: str | None = Field(default=None, max_length=1_000)
    content: str | None = Field(default=None, max_length=10_000)


class AcceptExtractedItems(BaseModel):
    extractedItemIds: list[str] = Field(min_length=1, max_length=100)


class ExtractionCandidate(BaseModel):
    targetType: ExtractedTargetType
    title: str = Field(min_length=1, max_length=200)
    category: str = Field(default="", max_length=80)
    summary: str = Field(default="", max_length=1_000)
    content: str = Field(default="", max_length=10_000)
    structuredPayload: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_project_plan_field(self) -> "ExtractionCandidate":
        if self.targetType == ExtractedTargetType.PROJECT_PLAN:
            field = self.structuredPayload.get("field")
            if field not in PROJECT_PLAN_FIELDS:
                raise ValueError("作品企划候选必须指定可写入字段")
        return self


class ExtractionResult(BaseModel):
    candidates: list[ExtractionCandidate] = Field(default_factory=list, max_length=20)


class ExtractedItemRead(BaseModel):
    localId: str
    projectId: str
    stageId: str | None = None
    sourceType: str
    sourceId: str | None
    targetType: ExtractedTargetType
    title: str
    category: str
    summary: str
    content: str
    structuredPayload: dict[str, str]
    status: ExtractedItemStatus
    acceptedTargetId: str | None
    reviewedAt: str | None
    sourceConversationIds: list[str]
    sourceMessageIds: list[str]
    createdAt: str
    updatedAt: str


class ProjectPlanningRead(BaseModel):
    localId: str
    projectId: str
    oneSentenceSummary: str
    sellingPoints: str
    mainConflict: str
    protagonistGoal: str
    antagonistOrObstacle: str
    tone: str
    targetReaders: str
    narrativePerspective: str
    paceNotes: str
    endingDirection: str
    extraNotes: str
    sourceType: str
    sourceId: str | None
    updatedAt: str


PROJECT_PLAN_FIELDS = {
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
    "extraNotes",
}
