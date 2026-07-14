from enum import StrEnum

from pydantic import BaseModel, Field


class StagePlanStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class ChapterPlanStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    WRITING = "writing"
    COMPLETED = "completed"


class ChapterPlanInput(BaseModel):
    stagePlanId: str | None = None
    chapterNumber: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    chapterGoal: str = Field(default="", max_length=2_000)
    conflict: str = Field(default="", max_length=2_000)
    characters: str = Field(default="", max_length=2_000)
    keyEvents: str = Field(default="", max_length=4_000)
    revealedInfo: str = Field(default="", max_length=2_000)
    foreshadowingPlan: str = Field(default="", max_length=2_000)
    endingHook: str = Field(default="", max_length=2_000)
    notes: str = Field(default="", max_length=4_000)
    status: ChapterPlanStatus = ChapterPlanStatus.DRAFT


class ChapterPlanRead(ChapterPlanInput):
    localId: str
    projectId: str
    sourceType: str
    sourceId: str | None
    contextSnapshotId: str | None
    generationRunId: str | None
    createdAt: str
    updatedAt: str


class ChapterPlanGenerationRequest(BaseModel):
    stagePlanId: str
    chapterCount: int = Field(ge=1, le=100)
    startChapterNumber: int = Field(ge=1)
    instruction: str = Field(default="", max_length=4_000)


class ChapterPlanReorderRequest(BaseModel):
    orderedChapterPlanIds: list[str] = Field(min_length=1, max_length=500)
    startChapterNumber: int = Field(default=1, ge=1)


class GeneratedChapterPlan(BaseModel):
    title: str
    chapterGoal: str = ""
    conflict: str = ""
    characters: str = ""
    keyEvents: str = ""
    revealedInfo: str = ""
    foreshadowingPlan: str = ""
    endingHook: str = ""
    notes: str = ""


class GeneratedChapterPlanResult(BaseModel):
    chapters: list[GeneratedChapterPlan]


class StageWorkspacePlanInput(BaseModel):
    stageGoal: str = Field(default="", max_length=4_000)
    startState: str = Field(default="", max_length=4_000)
    endState: str = Field(default="", max_length=4_000)
    coreConflict: str = Field(default="", max_length=4_000)
    mainLine: str = Field(default="", max_length=8_000)
    mainCharacters: str = Field(default="", max_length=4_000)
    keyEvents: str = Field(default="", max_length=8_000)
    worldProgression: str = Field(default="", max_length=4_000)
    foreshadowingPlan: str = Field(default="", max_length=4_000)
    emotionCurve: str = Field(default="", max_length=4_000)
    styleGuide: str = Field(default="", max_length=4_000)
    endingHook: str = Field(default="", max_length=4_000)
    chapterCount: int = Field(default=0, ge=0, le=1_000)
    notes: str = Field(default="", max_length=8_000)
    userInstruction: str = Field(default="", max_length=4_000)
    status: StagePlanStatus = StagePlanStatus.DRAFT


class StageWorkspacePlanRead(StageWorkspacePlanInput):
    localId: str
    projectId: str
    stageId: str
    sourceType: str
    sourceId: str | None
    contextSnapshotId: str | None
    generationRunId: str | None
    createdAt: str
    updatedAt: str


class StageWorkspacePlanGenerationRequest(BaseModel):
    instruction: str = Field(default="", max_length=4_000)


class GeneratedStageWorkspacePlan(BaseModel):
    stageGoal: str = ""
    startState: str = ""
    endState: str = ""
    coreConflict: str = ""
    mainLine: str = ""
    mainCharacters: str = ""
    keyEvents: str = ""
    worldProgression: str = ""
    foreshadowingPlan: str = ""
    emotionCurve: str = ""
    styleGuide: str = ""
    endingHook: str = ""
    chapterCount: int = Field(default=0, ge=0, le=1_000)
    notes: str = ""


class GeneratedStageWorkspacePlanResult(BaseModel):
    planning: GeneratedStageWorkspacePlan
