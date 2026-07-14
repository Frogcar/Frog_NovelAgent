from enum import StrEnum

from pydantic import BaseModel, Field


class FormalStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    ARCHIVED = "archived"


class StageBackgroundCategory(StrEnum):
    WORLDVIEW = "worldview"
    RULE = "rule"
    FORESHADOWING = "foreshadowing"
    CHARACTER = "character"
    STYLE = "style"
    NOTE = "note"


class StoryThreadType(StrEnum):
    MAIN = "main"
    SUBPLOT = "subplot"
    FORESHADOWING = "foreshadowing"
    PROMISE = "promise"


class StoryThreadStatus(StrEnum):
    PLANNED = "planned"
    ACTIVE = "active"
    RESOLVED = "resolved"
    ABANDONED = "abandoned"


class ProjectPlanningUpdate(BaseModel):
    oneSentenceSummary: str | None = Field(default=None, max_length=1_000)
    sellingPoints: str | None = Field(default=None, max_length=4_000)
    mainConflict: str | None = Field(default=None, max_length=4_000)
    protagonistGoal: str | None = Field(default=None, max_length=4_000)
    antagonistOrObstacle: str | None = Field(default=None, max_length=4_000)
    tone: str | None = Field(default=None, max_length=500)
    targetReaders: str | None = Field(default=None, max_length=1_000)
    narrativePerspective: str | None = Field(default=None, max_length=1_000)
    paceNotes: str | None = Field(default=None, max_length=2_000)
    endingDirection: str | None = Field(default=None, max_length=2_000)
    contentProhibitions: str | None = Field(default=None, max_length=4_000)
    extraNotes: str | None = Field(default=None, max_length=4_000)


class ProjectPlanningRead(ProjectPlanningUpdate):
    localId: str
    projectId: str
    sourceType: str
    sourceId: str | None
    updatedAt: str


class CanonEntryInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=80)
    summary: str = Field(default="", max_length=1_000)
    content: str = Field(default="", max_length=10_000)
    status: FormalStatus = FormalStatus.APPROVED
    importance: int = Field(default=50, ge=0, le=100)


class CanonEntryRead(CanonEntryInput):
    localId: str
    projectId: str
    stageId: str | None = None
    sourceType: str
    sourceId: str | None
    createdAt: str
    updatedAt: str


class StageBackgroundInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: StageBackgroundCategory
    summary: str = Field(default="", max_length=1_000)
    content: str = Field(default="", max_length=10_000)
    status: FormalStatus = FormalStatus.APPROVED
    importance: int = Field(default=50, ge=0, le=100)


class StageBackgroundRead(StageBackgroundInput):
    localId: str
    projectId: str
    stageId: str
    sourceType: str
    sourceId: str | None
    createdAt: str
    updatedAt: str


class CharacterInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    aliases: list[str] = Field(default_factory=list, max_length=20)
    roleType: str = Field(default="", max_length=100)
    summary: str = Field(default="", max_length=1_000)
    coreGoal: str = Field(default="", max_length=2_000)
    conflict: str = Field(default="", max_length=2_000)
    growthArc: str = Field(default="", max_length=2_000)
    secretOrTwist: str = Field(default="", max_length=2_000)
    extraNotes: str = Field(default="", max_length=4_000)
    status: FormalStatus = FormalStatus.APPROVED
    importance: int = Field(default=50, ge=0, le=100)


class CharacterRead(CharacterInput):
    localId: str
    projectId: str
    sourceType: str
    sourceId: str | None
    createdAt: str
    updatedAt: str


class CharacterRelationshipInput(BaseModel):
    fromCharacterId: str
    toCharacterId: str
    relationshipType: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2_000)
    status: FormalStatus = FormalStatus.APPROVED


class CharacterRelationshipRead(CharacterRelationshipInput):
    localId: str
    projectId: str
    sourceType: str
    sourceId: str | None
    createdAt: str
    updatedAt: str


class StoryThreadInput(BaseModel):
    type: StoryThreadType
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4_000)
    status: StoryThreadStatus = StoryThreadStatus.PLANNED
    importance: int = Field(default=50, ge=0, le=100)


class StoryThreadRead(StoryThreadInput):
    localId: str
    projectId: str
    introducedChapterId: str | None
    resolvedChapterId: str | None
    createdAt: str
    updatedAt: str


class TimelineEventInput(BaseModel):
    sequence: int = Field(default=0, ge=0)
    storyTime: str = Field(default="", max_length=200)
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=2_000)
    status: str = Field(default="candidate", pattern="^(candidate|confirmed)$")


class TimelineEventRead(TimelineEventInput):
    localId: str
    projectId: str
    chapterId: str | None
    sourceRevisionId: str | None
    createdAt: str
    updatedAt: str


class CharacterStateInput(BaseModel):
    characterId: str
    location: str = Field(default="", max_length=300)
    physicalState: str = Field(default="", max_length=1_000)
    emotionalState: str = Field(default="", max_length=1_000)
    knowledgeState: str = Field(default="", max_length=2_000)
    inventoryState: str = Field(default="", max_length=2_000)
    relationshipNotes: str = Field(default="", max_length=2_000)


class CharacterStateRead(CharacterStateInput):
    localId: str
    projectId: str
    chapterId: str | None
    sourceRevisionId: str | None
    createdAt: str
    updatedAt: str


class ContextPreviewRequest(BaseModel):
    taskType: str = Field(default="planning", max_length=80)
    contextWindowTokens: int = Field(default=8_000, ge=512, le=200_000)
    reservedOutputTokens: int = Field(default=2_000, ge=128, le=100_000)
    userInstruction: str = Field(default="", max_length=4_000)


class ContextSection(BaseModel):
    kind: str
    title: str
    content: str
    entityRefs: list[str]
    estimatedTokens: int
    included: bool
    reason: str


class ContextPreviewRead(BaseModel):
    snapshotId: str
    taskType: str
    inputBudget: int
    estimatedTokens: int
    wasTruncated: bool
    sections: list[ContextSection]
    omitted: list[ContextSection]
