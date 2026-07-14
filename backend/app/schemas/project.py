from enum import StrEnum

from pydantic import BaseModel, Field


class ProjectArchiveFilter(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    ALL = "all"


class ProjectSortBy(StrEnum):
    UPDATED_AT = "updatedAt"
    CREATED_AT = "createdAt"
    TITLE = "title"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1)
    genre: str = ""
    tags: list[str] = Field(default_factory=list)
    narrativePerspective: str = ""
    pace: str = ""
    targetLength: str = ""
    summary: str = ""
    defaultModelConfigId: str | None = None


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    genre: str | None = None
    tags: list[str] | None = None
    narrativePerspective: str | None = None
    pace: str | None = None
    targetLength: str | None = None
    summary: str | None = None
    defaultModelConfigId: str | None = None


class ProjectProgress(BaseModel):
    projectCreated: bool
    modelConfigured: bool
    modelReady: bool
    conversationStarted: bool
    projectPlanEstablished: bool
    stageCreated: bool = False
    stagePlanningReady: bool = False
    chapterPlanned: bool
    draftGenerated: bool
    chapterApproved: bool
    completedSteps: int
    totalSteps: int


class ProjectRead(BaseModel):
    localId: str
    cloudId: str | None
    userId: str | None
    title: str
    genre: str
    tags: list[str]
    narrativePerspective: str
    pace: str
    targetLength: str
    summary: str
    defaultModelConfigId: str | None
    currentStage: str
    backgroundItemCount: int
    characterCount: int
    worldBuildingItemCount: int
    foreshadowingCount: int
    plannedChapterCount: int
    draftedChapterCount: int
    completedChapterCount: int
    stageCount: int = 0
    progress: ProjectProgress
    syncStatus: str
    version: int
    createdAt: str
    updatedAt: str
    deletedAt: str | None
